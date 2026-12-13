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


class _FakeResp:
    def __init__(self, chunks, fail_after=None):
        self._chunks = list(chunks)
        self._fail_after = fail_after
        self._reads = 0

    def read(self, _size=-1):
        if self._fail_after is not None and self._reads >= self._fail_after:
            raise ConnectionResetError("connection reset mid-stream")
        self._reads += 1
        return self._chunks.pop(0) if self._chunks else b""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_download_preserves_existing_file_on_html_error(tmp_path, monkeypatch):
    target = tmp_path / "existing.mp4"
    original = b"\x00\x00\x00\x18ftypisom" + b"ORIGINAL"
    target.write_bytes(original)

    monkeypatch.setattr(dd.urllib.request, "urlopen", lambda req, timeout=120: _FakeResp([b"<html>ACCESS DENIED</html>"]))
    try:
        dd.download_direct("https://example.invalid/v.mp4", target)
    except ValueError as err:
        assert "HTML error page" in str(err)
    else:
        raise AssertionError("expected ValueError on HTML response")

    assert target.read_bytes() == original
    assert list(tmp_path.glob("*.tmp")) == []


def test_download_preserves_existing_file_on_stream_interrupt_and_probe_failure(tmp_path, monkeypatch):
    target = tmp_path / "existing.mp4"
    original = b"\x00\x00\x00\x18ftypisom" + b"ORIGINAL"
    target.write_bytes(original)

    # 1. Mid-stream connection reset
    monkeypatch.setattr(
        dd.urllib.request,
        "urlopen",
        lambda req, timeout=120: _FakeResp([b"\x00\x00\x00\x18ftypisom"], fail_after=1),
    )
    try:
        dd.download_direct("https://example.invalid/v.mp4", target)
    except ConnectionResetError:
        pass
    else:
        raise AssertionError("expected ConnectionResetError")
    assert target.read_bytes() == original
    assert list(tmp_path.glob("*.tmp")) == []

    # 2. ffprobe rejects file
    new_mp4 = b"\x00\x00\x00\x18ftypisom" + b"NEWDATA"
    monkeypatch.setattr(dd.urllib.request, "urlopen", lambda req, timeout=120: _FakeResp([new_mp4]))
    monkeypatch.setattr(dd, "probe_file", lambda _p: (_ for _ in ()).throw(ValueError("ffprobe rejected")))
    try:
        dd.download_direct("https://example.invalid/v.mp4", target)
    except ValueError as err:
        assert "ffprobe rejected" in str(err)
    else:
        raise AssertionError("expected ValueError from probe_file")
    assert target.read_bytes() == original
    assert list(tmp_path.glob("*.tmp")) == []

    # 3. Valid download atomically replaces target
    monkeypatch.setattr(dd, "probe_file", lambda _p: {"ok": True})
    res = dd.download_direct("https://example.invalid/v.mp4", target)
    assert res["bytes"] == len(new_mp4)
    assert target.read_bytes() == new_mp4
    assert list(tmp_path.glob("*.tmp")) == []

