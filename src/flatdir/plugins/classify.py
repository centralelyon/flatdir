"""Plugin: classify files by filename extension across common file types."""

from __future__ import annotations

import functools
from pathlib import Path

from flatdir.filetypes import FileTypeClassification, classify_filename


@functools.lru_cache(maxsize=4096)
def _classify(path: Path) -> FileTypeClassification | None:
    if path.is_dir():
        return None
    return classify_filename(path)


def extension(path: Path, root: Path) -> str | None:
    """Return the lowercase final extension without the dot."""
    classification = _classify(path)
    return classification.extension if classification else None


def compound_extension(path: Path, root: Path) -> str | None:
    """Return a recognized compound extension such as tar.gz."""
    classification = _classify(path)
    return classification.compound_extension if classification else None


def mime_type(path: Path, root: Path) -> str | None:
    """Return the MIME type inferred from the filename."""
    classification = _classify(path)
    return classification.mime_type if classification else None


def media_type(path: Path, root: Path) -> str | None:
    """Return the MIME major type such as image, video, audio, or text."""
    classification = _classify(path)
    return classification.media_type if classification else None


def file_kind(path: Path, root: Path) -> str | None:
    """Return the semantic file kind such as image, video, archive, or code."""
    classification = _classify(path)
    return classification.file_kind if classification else None


def file_family(path: Path, root: Path) -> str | None:
    """Return a broad family such as media, document, data, text, or software."""
    classification = _classify(path)
    return classification.file_family if classification else None


def classification_source(path: Path, root: Path) -> str | None:
    """Return which filename signal produced the classification."""
    classification = _classify(path)
    return classification.classification_source if classification else None


def classification_confidence(path: Path, root: Path) -> str | None:
    """Return high, medium, or low confidence for the classification."""
    classification = _classify(path)
    return classification.classification_confidence if classification else None
