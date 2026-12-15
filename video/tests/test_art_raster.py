"""The raster cache: its key, a hit that never opens PyMuPDF, and a miss that writes the PNG."""

import pytest
from art_data import ART, sha256_of
from PIL import Image

from kdp_longform.application.art_raster import parse_raster_name, raster_name
from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser

SCENE = ART / "assets" / "case-1.svg"
COVER = ART / "book" / "out" / "synthetic-case" / "cover.pdf"


def _must_not_open(path):
    raise AssertionError(f"PyMuPDF opened {path} on a cache hit")


def test_the_cache_name_is_the_file_hash_and_the_size():
    digest = "ab" * 32
    assert raster_name(digest, 2400, 1800) == f"{digest}_2400x1800.png"
    assert parse_raster_name(f"{digest}_2400x1800.png") == (digest, 2400, 1800)


@pytest.mark.parametrize(
    "name", ["x_2400x1800.png", f"{'ab' * 32}_2400.png", f"{'AB' * 32}_1x1.png", "a.tmp"]
)
def test_other_names_are_not_cache_entries(name):
    assert parse_raster_name(name) is None


def test_a_miss_writes_a_png_named_by_hash_and_size(tmp_path):
    rasteriser = PyMuPdfRasteriser(tmp_path / "raster")
    result = rasteriser.raster(SCENE, sha256_of(SCENE), 800)
    assert (result.width, result.height) == (800, 600)  # the scene is 4:3
    assert result.path.name == raster_name(sha256_of(SCENE), 800, 600)
    with Image.open(result.path) as image:
        assert image.size == (800, 600)
        assert image.mode == "RGB"
        assert image.getpixel((100, 100)) == (224, 224, 224)  # the grey sky of the fixture
    assert not list((tmp_path / "raster").glob("*.tmp"))  # no half-written file is left


def test_a_hit_does_not_open_the_file(tmp_path):
    cache = tmp_path / "raster"
    first = PyMuPdfRasteriser(cache).raster(SCENE, sha256_of(SCENE), 800)
    again = PyMuPdfRasteriser(cache, open_document=_must_not_open).raster(
        SCENE, sha256_of(SCENE), 800
    )
    assert again == first


def test_another_width_or_another_hash_is_a_miss(tmp_path):
    cache = tmp_path / "raster"
    PyMuPdfRasteriser(cache).raster(SCENE, sha256_of(SCENE), 800)
    with pytest.raises(AssertionError, match="opened"):
        PyMuPdfRasteriser(cache, open_document=_must_not_open).raster(SCENE, sha256_of(SCENE), 400)
    with pytest.raises(AssertionError, match="opened"):
        PyMuPdfRasteriser(cache, open_document=_must_not_open).raster(SCENE, "cd" * 32, 800)


def test_a_pdf_page_keeps_its_shape(tmp_path):
    result = PyMuPdfRasteriser(tmp_path / "raster").raster(COVER, sha256_of(COVER), 900)
    assert (result.width, result.height) == (900, 666)


def test_a_width_below_one_is_refused(tmp_path):
    with pytest.raises(ValueError, match="width"):
        PyMuPdfRasteriser(tmp_path).raster(SCENE, sha256_of(SCENE), 0)
