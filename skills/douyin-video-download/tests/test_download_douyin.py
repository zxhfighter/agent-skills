"""Unit tests for download_douyin helpers (no network)."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import download_douyin as dd  # noqa: E402


def test_extract_share_url_from_share_text():
    text = "7.61 copy open douyin https://v.douyin.com/RTzv4wREjaQ/ F@U.lP :4pm"
    assert dd.extract_share_url(text) == "https://v.douyin.com/RTzv4wREjaQ"


def test_extract_share_url_none():
    assert dd.extract_share_url("no link here") is None


def test_parse_video_id_from_iesdouyin_url():
    url = "https://www.iesdouyin.com/share/video/7702016083351457043/?region=CN"
    assert dd.parse_video_id(url) == "7702016083351457043"


def test_parse_video_id_from_douyin_url():
    assert dd.parse_video_id("https://www.douyin.com/video/7702016083351457043") == "7702016083351457043"


def test_looks_like_html():
    assert dd.looks_like_html(b"<html>ACCESS DENIED</html>")
    assert dd.looks_like_html(b"  <!DOCTYPE html>")
    assert not dd.looks_like_html(b"\x00\x00\x00\x18ftypisom")


def test_has_ftyp_header(tmp_path):
    good = tmp_path / "good.mp4"
    good.write_bytes(b"\x00\x00\x00\x18ftypisom" + b"\x00" * 32)
    assert dd.has_ftyp_header(good)

    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"<html>nope</html>")
    assert not dd.has_ftyp_header(bad)


def test_download_rejects_snapany_referer(tmp_path):
    try:
        dd.download_direct("https://example.invalid/x.mp4", tmp_path / "x.mp4", referer="snapany")
    except ValueError as err:
        assert "ACCESS DENIED" in str(err)
    else:
        raise AssertionError("snapany referer must be rejected before any request")
