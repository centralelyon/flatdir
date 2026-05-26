"""Filename-based file type classification helpers."""

from __future__ import annotations

import mimetypes
from dataclasses import dataclass
from pathlib import Path

mimetypes.init()


@dataclass(frozen=True)
class FileTypeClassification:
    extension: str
    compound_extension: str | None
    mime_type: str
    media_type: str
    file_kind: str
    file_family: str
    classification_source: str
    classification_confidence: str


COMPOUND_EXTENSION_MIME_TYPES = {
    ".tar.gz": "application/gzip",
    ".tar.bz2": "application/x-bzip2",
    ".tar.xz": "application/x-xz",
    ".tar.zst": "application/zstd",
}

FILENAME_CLASSIFICATIONS = {
    ".dockerignore": ("text/plain", "config"),
    ".env": ("text/plain", "config"),
    ".gitattributes": ("text/plain", "config"),
    ".gitignore": ("text/plain", "config"),
    "changelog": ("text/plain", "text"),
    "dockerfile": ("text/x-dockerfile", "code"),
    "license": ("text/plain", "text"),
    "makefile": ("text/x-makefile", "code"),
    "readme": ("text/plain", "text"),
}

EXTENSION_MIME_TYPES = {
    ".3g2": "video/3gpp2",
    ".3gp": "video/3gpp",
    ".7z": "application/x-7z-compressed",
    ".aac": "audio/aac",
    ".ai": "application/postscript",
    ".aif": "audio/aiff",
    ".aiff": "audio/aiff",
    ".appimage": "application/x-iso9660-appimage",
    ".avif": "image/avif",
    ".avi": "video/x-msvideo",
    ".avro": "application/avro",
    ".bat": "application/x-msdos-program",
    ".bmp": "image/bmp",
    ".bz2": "application/x-bzip2",
    ".c": "text/x-c",
    ".cpp": "text/x-c++",
    ".cr2": "image/x-canon-cr2",
    ".crt": "application/x-x509-ca-cert",
    ".cs": "text/x-csharp",
    ".css": "text/css",
    ".csv": "text/csv",
    ".db": "application/vnd.sqlite3",
    ".deb": "application/vnd.debian.binary-package",
    ".dmg": "application/x-apple-diskimage",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".eml": "message/rfc822",
    ".env": "text/plain",
    ".eot": "application/vnd.ms-fontobject",
    ".epub": "application/epub+zip",
    ".exe": "application/vnd.microsoft.portable-executable",
    ".flac": "audio/flac",
    ".flv": "video/x-flv",
    ".gif": "image/gif",
    ".geojson": "application/geo+json",
    ".gpkg": "application/geopackage+sqlite3",
    ".gz": "application/gzip",
    ".go": "text/x-go",
    ".h": "text/x-c",
    ".h5": "application/x-hdf5",
    ".heic": "image/heic",
    ".heif": "image/heif",
    ".html": "text/html",
    ".ics": "text/calendar",
    ".ini": "text/plain",
    ".ipynb": "application/x-ipynb+json",
    ".java": "text/x-java-source",
    ".jpeg": "image/jpeg",
    ".jpg": "image/jpeg",
    ".js": "text/javascript",
    ".json": "application/json",
    ".jsonl": "application/x-ndjson",
    ".kml": "application/vnd.google-earth.kml+xml",
    ".kmz": "application/vnd.google-earth.kmz",
    ".kt": "text/x-kotlin",
    ".log": "text/plain",
    ".lua": "text/x-lua",
    ".m4a": "audio/mp4",
    ".m4v": "video/x-m4v",
    ".md": "text/markdown",
    ".mdx": "text/markdown",
    ".mjs": "text/javascript",
    ".mkv": "video/x-matroska",
    ".mobi": "application/x-mobipocket-ebook",
    ".mov": "video/quicktime",
    ".mp3": "audio/mpeg",
    ".mp4": "video/mp4",
    ".mpeg": "video/mpeg",
    ".mpg": "video/mpeg",
    ".msi": "application/x-msi",
    ".nef": "image/x-nikon-nef",
    ".ndjson": "application/x-ndjson",
    ".odp": "application/vnd.oasis.opendocument.presentation",
    ".ods": "application/vnd.oasis.opendocument.spreadsheet",
    ".odt": "application/vnd.oasis.opendocument.text",
    ".oga": "audio/ogg",
    ".ogg": "audio/ogg",
    ".ogv": "video/ogg",
    ".otf": "font/otf",
    ".parquet": "application/vnd.apache.parquet",
    ".pem": "application/x-pem-file",
    ".php": "text/x-php",
    ".pdf": "application/pdf",
    ".pkg": "application/octet-stream",
    ".png": "image/png",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ps": "application/postscript",
    ".psd": "image/vnd.adobe.photoshop",
    ".py": "text/x-python",
    ".rar": "application/vnd.rar",
    ".rpm": "application/x-rpm",
    ".rtf": "application/rtf",
    ".rb": "text/x-ruby",
    ".rs": "text/rust",
    ".sh": "application/x-sh",
    ".shp": "application/vnd.shp",
    ".sqlite": "application/vnd.sqlite3",
    ".svg": "image/svg+xml",
    ".swift": "text/x-swift",
    ".tar": "application/x-tar",
    ".tgz": "application/gzip",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".toml": "application/toml",
    ".ts": "text/typescript",
    ".tsv": "text/tab-separated-values",
    ".ttf": "font/ttf",
    ".txt": "text/plain",
    ".wav": "audio/wav",
    ".webm": "video/webm",
    ".webp": "image/webp",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xml": "application/xml",
    ".xz": "application/x-xz",
    ".yaml": "application/yaml",
    ".yml": "application/yaml",
    ".zip": "application/zip",
    ".zst": "application/zstd",
}

EXTENSION_KINDS = {
    ".3g2": "video",
    ".3gp": "video",
    ".7z": "archive",
    ".aac": "audio",
    ".ai": "document",
    ".aif": "audio",
    ".aiff": "audio",
    ".appimage": "executable",
    ".avif": "image",
    ".avi": "video",
    ".avro": "data",
    ".bat": "executable",
    ".bmp": "image",
    ".bz2": "archive",
    ".c": "code",
    ".cpp": "code",
    ".cr2": "image",
    ".crt": "certificate",
    ".cs": "code",
    ".css": "code",
    ".csv": "data",
    ".db": "data",
    ".deb": "executable",
    ".dmg": "disk_image",
    ".doc": "document",
    ".docx": "document",
    ".eml": "email",
    ".env": "config",
    ".eot": "font",
    ".epub": "document",
    ".exe": "executable",
    ".flac": "audio",
    ".flv": "video",
    ".gif": "image",
    ".geojson": "geospatial",
    ".gpkg": "geospatial",
    ".gz": "archive",
    ".go": "code",
    ".h": "code",
    ".h5": "data",
    ".heic": "image",
    ".heif": "image",
    ".html": "code",
    ".ics": "calendar",
    ".ini": "config",
    ".ipynb": "notebook",
    ".java": "code",
    ".jpeg": "image",
    ".jpg": "image",
    ".js": "code",
    ".json": "data",
    ".jsonl": "data",
    ".kml": "geospatial",
    ".kmz": "geospatial",
    ".kt": "code",
    ".log": "text",
    ".lua": "code",
    ".m4a": "audio",
    ".m4v": "video",
    ".md": "text",
    ".mdx": "text",
    ".mjs": "code",
    ".mkv": "video",
    ".mobi": "document",
    ".mov": "video",
    ".mp3": "audio",
    ".mp4": "video",
    ".mpeg": "video",
    ".mpg": "video",
    ".msi": "executable",
    ".nef": "image",
    ".ndjson": "data",
    ".odp": "presentation",
    ".ods": "spreadsheet",
    ".odt": "document",
    ".oga": "audio",
    ".ogg": "audio",
    ".ogv": "video",
    ".otf": "font",
    ".parquet": "data",
    ".pem": "certificate",
    ".php": "code",
    ".pdf": "document",
    ".pkg": "executable",
    ".png": "image",
    ".ppt": "presentation",
    ".pptx": "presentation",
    ".ps": "document",
    ".psd": "image",
    ".py": "code",
    ".rar": "archive",
    ".rpm": "executable",
    ".rb": "code",
    ".rs": "code",
    ".rtf": "document",
    ".sh": "code",
    ".shp": "geospatial",
    ".sqlite": "data",
    ".svg": "image",
    ".swift": "code",
    ".tar": "archive",
    ".tgz": "archive",
    ".tif": "image",
    ".tiff": "image",
    ".toml": "config",
    ".ts": "code",
    ".tsv": "data",
    ".ttf": "font",
    ".txt": "text",
    ".wav": "audio",
    ".webm": "video",
    ".webp": "image",
    ".woff": "font",
    ".woff2": "font",
    ".xls": "spreadsheet",
    ".xlsx": "spreadsheet",
    ".xml": "data",
    ".xz": "archive",
    ".yaml": "config",
    ".yml": "config",
    ".zip": "archive",
    ".zst": "archive",
}

COMPOUND_EXTENSION_KINDS = {
    ".tar.gz": "archive",
    ".tar.bz2": "archive",
    ".tar.xz": "archive",
    ".tar.zst": "archive",
}

MIME_MAJOR_KINDS = {
    "audio": "audio",
    "font": "font",
    "image": "image",
    "text": "text",
    "video": "video",
}

KIND_FAMILIES = {
    "archive": "archive",
    "audio": "media",
    "calendar": "data",
    "certificate": "security",
    "code": "text",
    "config": "text",
    "data": "data",
    "disk_image": "software",
    "document": "document",
    "email": "data",
    "executable": "software",
    "font": "asset",
    "geospatial": "data",
    "image": "media",
    "notebook": "data",
    "presentation": "document",
    "spreadsheet": "document",
    "text": "text",
    "unknown": "unknown",
    "video": "media",
}


def classify_filename(path: Path) -> FileTypeClassification:
    """Classify a file from its filename without reading file bytes."""
    suffixes = [suffix.lower() for suffix in path.suffixes]
    extension = suffixes[-1] if suffixes else ""
    compound_extension = _compound_extension(suffixes)
    filename_classification = FILENAME_CLASSIFICATIONS.get(path.name.lower())

    if filename_classification is not None and not extension:
        mime_type, file_kind = filename_classification
        return _classification(extension, None, mime_type, file_kind, "filename", "high")

    if compound_extension is not None:
        mime_type = COMPOUND_EXTENSION_MIME_TYPES[compound_extension]
        file_kind = COMPOUND_EXTENSION_KINDS[compound_extension]
        return _classification(
            extension,
            compound_extension,
            mime_type,
            file_kind,
            "compound_extension",
            "high",
        )

    if extension in EXTENSION_KINDS:
        mime_type = EXTENSION_MIME_TYPES.get(extension) or _guess_mime_type(path)
        return _classification(
            extension,
            None,
            mime_type,
            EXTENSION_KINDS[extension],
            "extension",
            "high",
        )

    mime_type = _guess_mime_type(path)
    if mime_type != "application/octet-stream":
        media_type = mime_type.split("/", 1)[0]
        file_kind = MIME_MAJOR_KINDS.get(media_type, "unknown")
        return _classification(extension, None, mime_type, file_kind, "mime", "medium")

    return _classification(extension, None, mime_type, "unknown", "unknown", "low")


def _compound_extension(suffixes: list[str]) -> str | None:
    for size in range(min(3, len(suffixes)), 1, -1):
        candidate = "".join(suffixes[-size:])
        if candidate in COMPOUND_EXTENSION_KINDS:
            return candidate
    return None


def _guess_mime_type(path: Path) -> str:
    mime_type, _ = mimetypes.guess_type(str(path))
    return mime_type or "application/octet-stream"


def _classification(
    extension: str,
    compound_extension: str | None,
    mime_type: str,
    file_kind: str,
    source: str,
    confidence: str,
) -> FileTypeClassification:
    if mime_type == "application/octet-stream":
        media_type = "unknown"
    else:
        media_type = mime_type.split("/", 1)[0]

    return FileTypeClassification(
        extension=extension.lstrip("."),
        compound_extension=compound_extension.lstrip(".") if compound_extension else None,
        mime_type=mime_type,
        media_type=media_type,
        file_kind=file_kind,
        file_family=KIND_FAMILIES.get(file_kind, "unknown"),
        classification_source=source,
        classification_confidence=confidence,
    )
