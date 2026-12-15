import pytest

from puzzlebook.web.guard import rejection_reason

HOST = "127.0.0.1:8000"
OWN = f"http://{HOST}"


@pytest.mark.parametrize(
    "headers",
    [
        {"origin": OWN},
        {"origin": OWN, "sec-fetch-site": "same-origin"},
        {"referer": f"{OWN}/books/garden"},  # no Origin: the Referer is the fallback
    ],
)
def test_own_pages_may_post(headers):
    assert rejection_reason("POST", headers, HOST) is None


@pytest.mark.parametrize(
    "headers",
    [
        {},  # a missing header proves nothing
        {"origin": "null"},
        {"origin": "http://evil.example"},
        {"origin": "http://127.0.0.1.evil.example:8000"},
        {"origin": "http://127.0.0.1:9999"},  # another local app is another origin
        {"origin": OWN, "sec-fetch-site": "cross-site"},
        {"origin": OWN, "sec-fetch-site": "same-site"},
        {"origin": OWN, "sec-fetch-site": "none"},
        {"referer": "http://evil.example/page"},
        {"referer": "not a url"},
    ],
)
def test_foreign_or_unproven_posts_are_refused(headers):
    assert rejection_reason("POST", headers, HOST)


def test_origin_wins_over_a_good_referer():
    headers = {"origin": "http://evil.example", "referer": f"{OWN}/"}
    assert rejection_reason("POST", headers, HOST)


def test_reads_pass_without_headers():
    assert rejection_reason("GET", {}, HOST) is None
