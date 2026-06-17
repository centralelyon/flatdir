"""List entries from an HTTP directory listing."""

from __future__ import annotations

import html.parser
import re
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Sequence

from .listing import FilterRule

IGNORE_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", ".idea", ".vscode", ".ipynb_checkpoints", ".pytest_cache", ".ruff_cache"}


class UrlListingError(Exception):
    """Raised when a remote URL cannot be listed."""


class _LinkParser(html.parser.HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "a":
            return
        for name, value in attrs:
            if name.lower() == "href" and value:
                self.hrefs.append(value)


def list_url_entries(
    root_url: str,
    limit: int | None = None,
    depth: int | None = None,
    min_depth: int | None = None,
    add_depth: int | None = None,
    exclude: Sequence[FilterRule] | None = None,
    exclude_contains: Sequence[FilterRule] | None = None,
    only: list[tuple[str, str | None]] | None = None,
    add_fields: dict[str, object] | None = None,
    match: str | None = None,
    sort_by: str | None = None,
    sort_desc: bool = False,
    ignore_typical: bool = False,
    use_defaults: bool = True,
    exclude_folders: Sequence[str] | None = None,
) -> list[dict[str, object]]:
    """Return flatdir entries discovered from links in a remote directory page."""
    normalized_root = _normalize_directory_url(root_url)
    pattern = re.compile(match) if match else None
    entries: list[dict[str, object]] = []
    visited_dirs: set[str] = set()

    def walk(page_url: str, parent_parts: tuple[str, ...]) -> None:
        current_depth = len(parent_parts)
        if depth is not None and depth >= 0 and current_depth > depth:
            return
        if page_url in visited_dirs:
            return
        visited_dirs.add(page_url)

        for href in _fetch_links(page_url):
            child_url = _normalize_url(urllib.parse.urljoin(page_url, href))
            if not child_url.startswith(normalized_root) or child_url == page_url:
                continue

            rel_parts, is_directory = _relative_url_parts(child_url, normalized_root, href)
            if not rel_parts or len(rel_parts) != current_depth + 1:
                continue

            name = rel_parts[-1]
            if is_directory and ignore_typical and (name in IGNORE_DIRS or name.endswith(".egg-info")):
                continue
            if is_directory and exclude_folders and _folder_excluded(rel_parts, exclude_folders):
                continue

            item_depth = len(rel_parts)
            entry = _build_entry(
                name,
                "directory" if is_directory else "file",
                parent_parts,
                child_url,
                use_defaults,
            )

            if add_fields and (add_depth is None or item_depth == add_depth):
                entry.update(add_fields)

            if (
                not _excluded(entry, exclude)
                and not _excluded_contains(entry, exclude_contains)
                and _included(entry, only)
                and _matched(entry, pattern)
                and (min_depth is None or min_depth <= 0 or item_depth >= min_depth)
            ):
                entries.append(entry)

            if is_directory and (depth is None or depth < 0 or item_depth <= depth):
                walk(child_url, rel_parts)

    walk(normalized_root, ())

    sort_field = sort_by if sort_by else "name"
    entries.sort(key=lambda entry: _sort_value(entry.get(sort_field)), reverse=sort_desc)
    if limit is not None and limit >= 0:
        entries = entries[:limit]
    return entries


def _normalize_directory_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise UrlListingError("--url requires an http:// or https:// URL")
    normalized = _normalize_url(url)
    return normalized if normalized.endswith("/") else f"{normalized}/"


def _normalize_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    return urllib.parse.urlunparse(parsed._replace(fragment="", query=""))


def _fetch_links(url: str) -> list[str]:
    request = urllib.request.Request(url, headers={"User-Agent": "flatdir"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                raise UrlListingError(f"URL is not an HTML directory listing: {url}")
            charset = response.headers.get_content_charset() if hasattr(response.headers, "get_content_charset") else None
            body = response.read().decode(charset or "utf-8", errors="replace")
    except urllib.error.URLError as exc:
        raise UrlListingError(f"could not fetch URL {url}: {exc}") from exc

    parser = _LinkParser()
    parser.feed(body)
    return parser.hrefs


def _relative_url_parts(url: str, root_url: str, href: str) -> tuple[tuple[str, ...], bool]:
    relative = url.removeprefix(root_url).strip("/")
    if not relative:
        return (), href.endswith("/") or url.endswith("/")
    parts = tuple(urllib.parse.unquote(part) for part in relative.split("/") if part)
    is_directory = href.endswith("/") or url.endswith("/")
    return parts, is_directory


def _build_entry(
    name: str,
    entry_type: str,
    parent_parts: tuple[str, ...],
    url: str,
    use_defaults: bool,
) -> dict[str, object]:
    entry: dict[str, object] = {"name": name}
    if not use_defaults:
        return entry

    entry["type"] = entry_type
    entry["path"] = "/".join(parent_parts) if parent_parts else "."
    if entry_type == "file":
        headers = _fetch_head_headers(url)
        size = headers.get("Content-Length")
        mtime = headers.get("Last-Modified")
        if size is not None:
            try:
                entry["size"] = int(size)
            except ValueError:
                pass
        if mtime:
            entry["mtime"] = mtime
    return entry


def _fetch_head_headers(url: str):
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "flatdir"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.headers
    except urllib.error.URLError:
        return {}


def _folder_excluded(rel_parts: tuple[str, ...], exclude_folders: Sequence[str]) -> bool:
    relative_path = "/".join(rel_parts)
    for folder in exclude_folders:
        normalized = folder.strip().rstrip("/\\").replace("\\", "/")
        if not normalized:
            continue
        if "/" in normalized:
            if relative_path == normalized:
                return True
        elif rel_parts[-1] == normalized:
            return True
    return False


def _excluded(entry: dict[str, object], exclude: Sequence[FilterRule] | None) -> bool:
    if not exclude:
        return False
    return any(
        str(entry.get(field_name, "")) in _filter_value_strings(values)
        for field_name, values in exclude
    )


def _excluded_contains(entry: dict[str, object], exclude_contains: Sequence[FilterRule] | None) -> bool:
    if not exclude_contains:
        return False
    return any(
        any(value.casefold() in str(entry.get(field_name, "")).casefold() for value in _filter_value_strings(values))
        for field_name, values in exclude_contains
    )


def _included(entry: dict[str, object], only: list[tuple[str, str | None]] | None) -> bool:
    if not only:
        return True
    required: dict[str, set[str | None]] = {}
    for field_name, value in only:
        required.setdefault(field_name, set()).add(value)
    for field_name, values in required.items():
        if field_name not in entry:
            return False
        if None not in values and str(entry.get(field_name, "")) not in values:
            return False
    return True


def _matched(entry: dict[str, object], pattern: re.Pattern[str] | None) -> bool:
    if pattern is None:
        return True
    return pattern.search(str(entry.get("name", ""))) is not None


def _filter_value_strings(value) -> tuple[str, ...]:
    if isinstance(value, str):
        return (value,)
    return tuple(str(v) for v in value)


def _sort_value(value: object) -> tuple[int, object]:
    if value is None:
        return (0, "")
    if isinstance(value, (int, float)):
        return (1, value)
    return (2, str(value).lower())
