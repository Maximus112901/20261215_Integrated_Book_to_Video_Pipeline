"""Reads the two fields `generate` needs before it can pick a parser. The spec is untrusted."""

from kdp_longform.application.strict_json import ObjectReader, loads_strict
from kdp_longform.domain.errors import PackError


def read_spec_header(raw: bytes) -> tuple[str, str, str]:
    """The spec text, its mode and its book slug. The mode's parser validates everything else."""
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PackError("$", "the spec file is not valid UTF-8") from error
    reader = ObjectReader(loads_strict(text), "$")
    return text, reader.text("mode"), reader.text("book_slug")
