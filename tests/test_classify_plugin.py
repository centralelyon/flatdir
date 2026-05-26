from __future__ import annotations

import json
from pathlib import Path

from flatdir.__main__ import main


def test_classify_plugin_common_file_types(tmp_path: Path, capsys):
    (tmp_path / "image.JPG").write_bytes(b"fake")
    (tmp_path / "movie.mp4").write_bytes(b"fake")
    (tmp_path / "table.csv").write_text("a,b\n1,2\n")
    (tmp_path / "script.py").write_text("print('hello')\n")
    (tmp_path / "folder").mkdir()

    code = main([
        str(tmp_path),
        "--fields",
        "src/flatdir/plugins/classify.py",
        "--sort",
        "name",
    ])

    assert code == 0
    out, _ = capsys.readouterr()
    data = json.loads(out)

    folder = next(entry for entry in data if entry["name"] == "folder")
    image = next(entry for entry in data if entry["name"] == "image.JPG")
    movie = next(entry for entry in data if entry["name"] == "movie.mp4")
    table = next(entry for entry in data if entry["name"] == "table.csv")
    script = next(entry for entry in data if entry["name"] == "script.py")

    assert "file_kind" not in folder

    assert image["extension"] == "jpg"
    assert image["mime_type"] == "image/jpeg"
    assert image["media_type"] == "image"
    assert image["file_kind"] == "image"
    assert image["file_family"] == "media"
    assert image["classification_source"] == "extension"
    assert image["classification_confidence"] == "high"

    assert movie["file_kind"] == "video"
    assert movie["file_family"] == "media"
    assert movie["mime_type"] == "video/mp4"

    assert table["file_kind"] == "data"
    assert table["file_family"] == "data"
    assert table["mime_type"] == "text/csv"

    assert script["file_kind"] == "code"
    assert script["file_family"] == "text"


def test_classify_plugin_compound_and_unknown_extensions(tmp_path: Path, capsys):
    (tmp_path / "backup.tar.gz").write_bytes(b"fake")
    (tmp_path / "mystery.zzzunknown").write_bytes(b"fake")

    code = main([
        str(tmp_path),
        "--fields",
        "src/flatdir/plugins/classify.py",
        "--sort",
        "name",
    ])

    assert code == 0
    out, _ = capsys.readouterr()
    data = json.loads(out)

    archive = next(entry for entry in data if entry["name"] == "backup.tar.gz")
    unknown = next(entry for entry in data if entry["name"] == "mystery.zzzunknown")

    assert archive["extension"] == "gz"
    assert archive["compound_extension"] == "tar.gz"
    assert archive["file_kind"] == "archive"
    assert archive["file_family"] == "archive"
    assert archive["classification_source"] == "compound_extension"
    assert archive["classification_confidence"] == "high"

    assert unknown["extension"] == "zzzunknown"
    assert unknown["mime_type"] == "application/octet-stream"
    assert unknown["media_type"] == "unknown"
    assert unknown["file_kind"] == "unknown"
    assert unknown["file_family"] == "unknown"
    assert unknown["classification_source"] == "unknown"
    assert unknown["classification_confidence"] == "low"


def test_classify_plugin_filters_by_file_kind(tmp_path: Path, capsys):
    (tmp_path / "photo.png").write_bytes(b"fake")
    (tmp_path / "clip.mov").write_bytes(b"fake")
    (tmp_path / "notes.txt").write_text("hello\n")

    code = main([
        str(tmp_path),
        "--fields",
        "src/flatdir/plugins/classify.py",
        "--only",
        "file_kind=video",
    ])

    assert code == 0
    out, _ = capsys.readouterr()
    data = json.loads(out)

    assert [entry["name"] for entry in data] == ["clip.mov"]
    assert data[0]["file_kind"] == "video"


def test_classify_plugin_classifies_known_filenames_without_extensions(tmp_path: Path, capsys):
    (tmp_path / ".env").write_text("TOKEN=value\n")
    (tmp_path / "Dockerfile").write_text("FROM python:3.14\n")
    (tmp_path / "README").write_text("Project notes\n")

    code = main([
        str(tmp_path),
        "--fields",
        "src/flatdir/plugins/classify.py",
        "--sort",
        "name",
    ])

    assert code == 0
    out, _ = capsys.readouterr()
    data = json.loads(out)

    env_file = next(entry for entry in data if entry["name"] == ".env")
    dockerfile = next(entry for entry in data if entry["name"] == "Dockerfile")
    readme = next(entry for entry in data if entry["name"] == "README")

    assert env_file["extension"] == ""
    assert env_file["file_kind"] == "config"
    assert env_file["classification_source"] == "filename"

    assert dockerfile["extension"] == ""
    assert dockerfile["file_kind"] == "code"
    assert dockerfile["classification_source"] == "filename"

    assert readme["extension"] == ""
    assert readme["file_kind"] == "text"
    assert readme["classification_source"] == "filename"
