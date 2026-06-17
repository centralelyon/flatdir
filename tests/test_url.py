"""Tests for remote URL listings."""

import json
import urllib.error
from pathlib import Path

from flatdir.__main__ import main
from flatdir.url_listing import list_url_entries


class FakeHeaders(dict):
    def get_content_charset(self) -> str | None:
        return None


class FakeResponse:
    def __init__(self, body: str = "", headers: dict[str, str] | None = None) -> None:
        self._body = body.encode("utf-8")
        self.headers = FakeHeaders(headers or {})

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def install_fake_urlopen(monkeypatch):
    pages = {
        "http://example.test/root/": """
            <html><body>
              <a href="../outside.txt">outside</a>
              <a href="docs/">docs</a>
              <a href="file.txt">file.txt</a>
            </body></html>
        """,
        "http://example.test/root/docs/": """
            <html><body>
              <a href="../">parent</a>
              <a href="guide.md">guide.md</a>
            </body></html>
        """,
    }
    heads = {
        "http://example.test/root/file.txt": {
            "Content-Length": "12",
            "Last-Modified": "Wed, 17 Jun 2026 10:00:00 GMT",
        },
        "http://example.test/root/docs/guide.md": {
            "Content-Length": "34",
        },
    }

    def fake_urlopen(request, timeout=10):
        url = request.full_url
        if request.get_method() == "HEAD":
            return FakeResponse(headers=heads.get(url, {}))
        if url in pages:
            return FakeResponse(pages[url], {"Content-Type": "text/html; charset=utf-8"})
        raise urllib.error.URLError(f"missing fake URL: {url}")

    monkeypatch.setattr("flatdir.url_listing.urllib.request.urlopen", fake_urlopen)


def test_list_url_entries_recurses_html_directory_listing(monkeypatch):
    install_fake_urlopen(monkeypatch)

    entries = list_url_entries("http://example.test/root")
    by_name = {entry["name"]: entry for entry in entries}

    assert set(by_name) == {"docs", "file.txt", "guide.md"}
    assert by_name["docs"]["type"] == "directory"
    assert by_name["docs"]["path"] == "."
    assert by_name["file.txt"]["size"] == 12
    assert by_name["file.txt"]["mtime"] == "Wed, 17 Jun 2026 10:00:00 GMT"
    assert by_name["guide.md"]["path"] == "docs"


def test_list_url_entries_respects_depth(monkeypatch):
    install_fake_urlopen(monkeypatch)

    entries = list_url_entries("http://example.test/root/", depth=0)
    names = {entry["name"] for entry in entries}

    assert names == {"docs", "file.txt"}


def test_cli_url_flag_outputs_json(monkeypatch, capsys):
    install_fake_urlopen(monkeypatch)

    rc = main(["--url", "http://example.test/root/", "--only", "type=file"])

    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert [entry["name"] for entry in data] == ["file.txt", "guide.md"]


def test_cli_short_url_flag(monkeypatch, capsys):
    install_fake_urlopen(monkeypatch)

    rc = main(["-u", "http://example.test/root/", "--limit", "1"])

    assert rc == 0
    data = json.loads(capsys.readouterr().out)
    assert len(data) == 1


def test_cli_url_rejects_local_path_options(tmp_path: Path, capsys):
    fields_file = tmp_path / "fields.py"
    fields_file.write_text("def custom(path, root):\n    return 'x'\n", encoding="utf-8")

    rc = main(["--url", "http://example.test/root/", "--fields", str(fields_file)])

    assert rc == 1
    assert "--url cannot be combined" in capsys.readouterr().err


def test_cli_url_rejects_missing_value(capsys):
    rc = main(["--url"])

    assert rc == 1
    assert "requires a URL argument" in capsys.readouterr().err
