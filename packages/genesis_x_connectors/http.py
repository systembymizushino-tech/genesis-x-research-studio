"""HTTP transport for public scientific sources: directory listings, resumable checksummed downloads and content checks.

Used by dataset acquisition (``genesis_x_data.acquisition``) and by any adapter that fetches public files.
Requests carry a descriptive User-Agent and run one at a time; providers such as HAGR ask not to be hammered.
"""
from __future__ import annotations

import hashlib
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

USER_AGENT = "GENESIS-X-Research-Studio dataset fetcher/0.2 (non-commercial research; one request at a time)"
CHUNK = 1024 * 1024


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            for key, value in attrs:
                if key == "href" and value:
                    self.hrefs.append(value)


def parse_index(html: str) -> list[str]:
    """Entry names from an Apache/nginx-style directory index."""
    parser = _Links()
    parser.feed(html)
    names = []
    for href in parser.hrefs:
        if href.startswith(("?", "#", "/", "..", "mailto:")) or "://" in href:
            continue
        names.append(urllib.parse.unquote(href))
    return list(dict.fromkeys(names))


def version_key(match: re.Match[str]) -> tuple:
    groups = match.groups() or (match.group(0),)
    return tuple(int(g) if g and g.isdigit() else (g or "") for g in groups)


def pick(names: list[str], pattern: str, *, all_matches: bool = False) -> list[str]:
    regex = re.compile(pattern)
    matched = [(n, m) for n in names if (m := regex.search(n))]
    if not matched:
        return []
    if all_matches:
        return [n for n, _ in matched]
    return [max(matched, key=lambda nm: version_key(nm[1]))[0]]


Fetcher = Callable[[str], bytes]


def http_get(url: str, timeout: float = 60) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - URLs come from the reviewed manifest
        return response.read()


# Leading bytes of the binary formats in the manifest; a mismatch usually means an HTML error,
# login or cookie page was served instead of the file.
MAGIC = {".zip": b"PK", ".gz": b"\x1f\x8b", ".bz2": b"BZh", ".parquet": b"PAR1", ".h5ad": b"\x89HDF"}


def check_content(path: Path, name: str | None = None) -> None:
    """Raise ValueError when a downloaded file is clearly not the file it is named as."""
    name = (name or path.name).lower()
    with path.open("rb") as handle:
        head = handle.read(512)
    if not head:
        raise ValueError(f"{name}: the server sent an empty file")
    for suffix, magic in MAGIC.items():
        if name.endswith(suffix):
            if not head.startswith(magic):
                raise ValueError(f"{name}: not a {suffix} file (starts with {head[:24]!r}); the server probably sent an error page")
            return
    if not name.endswith((".html", ".htm")) and head.lstrip().lower().startswith((b"<!doctype html", b"<html")):
        raise ValueError(f"{name}: the server sent an HTML page instead of the data file")


def remote_size(url: str) -> int | None:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            length = response.headers.get("Content-Length")
            return int(length) if length else None
    except (urllib.error.URLError, ValueError):
        return None


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_record(path: Path, url: str, **extra: Any) -> dict[str, Any]:
    return {"path": str(path), "url": url, "sha256": sha256_file(path), "bytes": path.stat().st_size, **extra}


def download_file(url: str, target: Path, *, retries: int = 3) -> dict[str, Any]:
    """Resumable download to ``target`` with SHA-256 and a content check; atomic rename on completion."""
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    for attempt in range(1, retries + 1):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {"User-Agent": USER_AGENT}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=120) as response:  # noqa: S310
                resumed = offset and response.status == 206
                mode = "ab" if resumed else "wb"
                with partial.open(mode) as handle:
                    while chunk := response.read(CHUNK):
                        handle.write(chunk)
            break
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == retries:
                raise
            time.sleep(2 * attempt)
    try:
        check_content(partial, target.name)
    except ValueError:
        partial.unlink(missing_ok=True)
        raise
    partial.replace(target)
    return file_record(target, url)
