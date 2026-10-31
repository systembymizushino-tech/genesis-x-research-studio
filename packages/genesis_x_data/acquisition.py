"""Dataset acquisition: manifest, source resolution, checksummed downloads, lock file.

Run on a machine with internet access:

    genesis-x data fetch --tier 1 --dest /path/to/data --dry-run
    genesis-x data fetch --tier 1 --dest /path/to/data --register

Design rules:
* Registration and controlled-access sources are never downloaded automatically.
* Every file gets a SHA-256 and an entry in ``<dest>/genesis-x-downloads.json``
  (source URL, resolved URL, license, retrieval time) so it can be registered
  as a dataset version with its provenance.
* Downloads resume, are written to a temporary name and only renamed when complete.
* Existing files are never overwritten without ``--force``, and a download that is
  plainly an error page (wrong file signature, or HTML) is rejected.
* Sources are fetched one at a time with a descriptive User-Agent (some providers,
  such as HAGR, ask users not to hammer their servers).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

MANIFEST_PATH = Path(__file__).resolve().parents[2] / "datasets" / "manifest.yaml"
LOCK_NAME = "genesis-x-downloads.json"
USER_AGENT = "GENESIS-X-Research-Studio dataset fetcher/0.2 (non-commercial research; one request at a time)"
CHUNK = 1024 * 1024


# --------------------------------------------------------------------------- manifest

class CensusSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    census_version: str
    organism: str
    obs_value_filter: str
    obs_column_names: list[str]
    var_column_names: list[str]
    collection_match: str | None = None
    split_by: str | None = None  # write one H5AD per value of this obs column (bounded memory)
    expect: dict[str, int] = Field(default_factory=dict)


class GcsSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bucket: str
    prefix: str
    pattern: str
    all: bool = False


class ListingStep(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: str | None = None
    pattern: str | None = None
    append: str | None = None
    all: bool = False


class DatasetSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z0-9_]+$")
    title: str
    domains: list[str]
    tier: Literal[1, 2, 3]
    access: Literal["open", "registration", "controlled"]
    method: Literal["http", "listing", "gcs", "census", "api", "manual"]
    url: str | None = None
    listing: list[ListingStep] | None = None
    gcs: GcsSpec | None = None
    census: CensusSpec | None = None
    instructions: str | None = None
    dest: str | None = None
    license: str
    attribution: str
    permitted_uses: list[str]
    verified: str
    notes: str | None = None

    @model_validator(mode="after")
    def _consistent(self) -> DatasetSpec:
        needs = {"http": "url", "listing": "listing", "gcs": "gcs", "census": "census"}
        if self.method in needs and getattr(self, needs[self.method]) is None:
            raise ValueError(f"{self.id}: method '{self.method}' requires '{needs[self.method]}'")
        if self.method in ("api", "manual") and not self.instructions:
            raise ValueError(f"{self.id}: method '{self.method}' requires instructions")
        if self.access != "open" and self.method != "manual":
            raise ValueError(f"{self.id}: registration/controlled sources must use method 'manual'")
        if self.method in ("http", "listing", "gcs", "census") and not self.dest:
            raise ValueError(f"{self.id}: dest is required for downloadable sources")
        if self.census and self.census.split_by and not (self.dest or "").endswith("/"):
            raise ValueError(f"{self.id}: census split_by writes one file per value, so dest must be a folder ending in '/'")
        if self.dest and (self.dest.startswith("/") or ".." in Path(self.dest).parts):
            raise ValueError(f"{self.id}: dest must be a relative path inside the data root")
        return self

    @property
    def downloadable(self) -> bool:
        return self.access == "open" and self.method in ("http", "listing", "gcs", "census")


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str
    manifest_version: str
    datasets: list[DatasetSpec]

    @model_validator(mode="after")
    def _unique(self) -> Manifest:
        ids = [d.id for d in self.datasets]
        dupes = {i for i in ids if ids.count(i) > 1}
        if dupes:
            raise ValueError(f"duplicate dataset ids: {sorted(dupes)}")
        return self

    def select(self, *, tier: int | None = None, only: list[str] | None = None) -> list[DatasetSpec]:
        if only:
            unknown = set(only) - {d.id for d in self.datasets}
            if unknown:
                raise ValueError(f"unknown dataset ids: {sorted(unknown)}")
            return [d for d in self.datasets if d.id in only]
        return [d for d in self.datasets if tier is None or d.tier <= tier]


def load_manifest(path: str | Path | None = None) -> Manifest:
    return Manifest.model_validate(yaml.safe_load(Path(path or MANIFEST_PATH).read_text(encoding="utf-8")))


# --------------------------------------------------------------------------- resolution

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


def resolve_listing(steps: list[ListingStep], fetch: Fetcher = http_get) -> list[str]:
    """Walk listing steps; returns one or more absolute URLs."""
    base: str | None = None
    urls: list[str] = []
    for step in steps:
        if step.index:
            base = step.index
        if step.append:
            base = urllib.parse.urljoin(base or "", step.append)
        if step.pattern:
            if base is None:
                raise ValueError("listing step has a pattern but no index")
            names = parse_index(fetch(base).decode("utf-8", "replace"))
            chosen = pick(names, step.pattern, all_matches=step.all)
            if not chosen:
                raise LookupError(f"nothing in {base} matches /{step.pattern}/ (found: {names[:15]})")
            if step.all:
                urls = [urllib.parse.urljoin(base, n) for n in chosen]
                base = None
            else:
                base = urllib.parse.urljoin(base, chosen[0])
    if base is not None:
        urls = [base]
    return urls


def resolve_gcs(spec: GcsSpec, fetch: Fetcher = http_get) -> list[tuple[str, int | None]]:
    """Public-bucket listing through the GCS JSON API (no credentials needed)."""
    query = urllib.parse.urlencode({"prefix": spec.prefix, "delimiter": "/", "fields": "items(name,size),nextPageToken"})
    payload = json.loads(fetch(f"https://storage.googleapis.com/storage/v1/b/{spec.bucket}/o?{query}"))
    items = payload.get("items", [])
    names = [i["name"] for i in items]
    chosen = pick(names, spec.pattern, all_matches=spec.all)
    if not chosen:
        raise LookupError(f"no object under gs://{spec.bucket}/{spec.prefix} matches /{spec.pattern}/ (found: {names[:15]})")
    sizes = {i["name"]: int(i["size"]) if "size" in i else None for i in items}
    return [(f"https://storage.googleapis.com/{spec.bucket}/{urllib.parse.quote(n)}", sizes.get(n)) for n in chosen]


# --------------------------------------------------------------------------- download

@dataclass
class FetchResult:
    dataset_id: str
    status: str  # downloaded | present | kept | planned | failed | manual
    files: list[dict[str, Any]] = field(default_factory=list)
    message: str = ""


KEPT_MESSAGE = ("already on disk but not downloaded by this tool: left untouched and not registered "
                "(--force replaces it with a fresh download)")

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


def _remote_size(url: str) -> int | None:
    request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
            length = response.headers.get("Content-Length")
            return int(length) if length else None
    except (urllib.error.URLError, ValueError):
        return None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _file_record(path: Path, url: str, **extra: Any) -> dict[str, Any]:
    return {"path": str(path), "url": url, "sha256": _sha256(path), "bytes": path.stat().st_size, **extra}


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
    return _file_record(target, url)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "unknown"


def _collection_filter(census: Any, c: CensusSpec) -> tuple[str, str]:
    if not c.collection_match:
        return c.obs_value_filter, "not requested"
    datasets = census["census_info"]["datasets"].read().concat().to_pandas()
    hit = datasets[datasets["collection_name"].str.lower().str.contains(c.collection_match.lower(), regex=False)]
    if not len(hit):
        return c.obs_value_filter, f"no collection matched '{c.collection_match}'; filter applied without collection restriction"
    ids = ", ".join(repr(x) for x in sorted(hit["dataset_id"]))
    return f"({c.obs_value_filter}) and dataset_id in [{ids}]", f"restricted to {len(hit)} datasets of collections matching '{c.collection_match}'"


def _census_part(census: Any, c: CensusSpec, value_filter: str, target: Path, collection_note: str, *,
                 expect: dict[str, int], part: dict[str, str] | None = None) -> dict[str, Any]:
    import gc

    import cellxgene_census

    target.parent.mkdir(parents=True, exist_ok=True)
    adata = cellxgene_census.get_anndata(
        census, organism=c.organism, obs_value_filter=value_filter, obs_column_names=c.obs_column_names, var_column_names=c.var_column_names
    )
    if adata.n_obs == 0:
        raise ValueError(f"no cells matched {value_filter}")
    observed = {"n_obs": int(adata.n_obs), "n_vars": int(adata.n_vars),
                "n_donors": int(adata.obs["donor_id"].nunique()) if "donor_id" in adata.obs else None}
    partial = target.with_name(target.name + ".part")
    adata.write_h5ad(partial)
    del adata
    gc.collect()
    partial.replace(target)
    mismatches = {k: {"expected": v, "observed": observed.get(k)} for k, v in expect.items() if observed.get(k) != v}
    return _file_record(target, f"census:{c.census_version}", census={
        "version": c.census_version, "obs_value_filter": value_filter, "collection_filter": collection_note,
        "observed": observed, "expectation_mismatches": mismatches, **({"part": part} if part else {}),
    })


def _census_download(spec: DatasetSpec, dest_root: Path, *, reuse: Callable[[Path, str], dict[str, Any] | None],
                     add: Callable[[dict[str, Any], bool], None], log: Callable[[str], None]) -> None:
    """Query CELLxGENE Census. With ``split_by``, one H5AD per value, so peak memory is the largest part."""
    try:
        import cellxgene_census
    except ImportError as exc:
        raise RuntimeError("Install the [data] extra (cellxgene-census) on Linux or macOS (WSL on Windows) to use Census sources.") from exc
    c = spec.census
    assert c is not None and spec.dest is not None
    source = f"census:{c.census_version}"
    with cellxgene_census.open_soma(census_version=c.census_version) as census:
        value_filter, collection_note = _collection_filter(census, c)
        if not c.split_by:
            add(_census_part(census, c, value_filter, dest_root / spec.dest, collection_note, expect=c.expect), True)
            return
        column = c.split_by
        obs = cellxgene_census.get_obs(census, c.organism, value_filter=value_filter, column_names=[column])
        values = sorted(obs[column].astype(str).unique())
        if not values:
            raise ValueError(f"no cells matched {value_filter}")
        log(f"  {len(obs):,} cells in {len(values)} parts by {column}: {', '.join(values)}")
        del obs
        for value in values:
            target = dest_root / spec.dest / f"{_slug(value)}.h5ad"
            record = reuse(target, source)
            if record is not None:
                log(f"  {value}: keeping {target.name} (already on disk)")
                add(record, False)
                continue
            log(f"  {value}: querying")
            add(_census_part(census, c, f"({value_filter}) and {column} == {value!r}", target, collection_note,
                             expect={}, part={column: value}), True)


def _lock_path(dest_root: Path) -> Path:
    return dest_root / LOCK_NAME


def read_lock(dest_root: Path) -> dict[str, Any]:
    path = _lock_path(dest_root)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"datasets": {}}


def write_lock(dest_root: Path, lock: dict[str, Any]) -> None:
    path = _lock_path(dest_root)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(lock, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def plan_urls(spec: DatasetSpec, fetch: Fetcher = http_get) -> list[tuple[str, int | None]]:
    if spec.method == "http":
        return [(spec.url or "", None)]
    if spec.method == "listing":
        return [(u, None) for u in resolve_listing(spec.listing or [], fetch)]
    if spec.method == "gcs":
        assert spec.gcs is not None
        return resolve_gcs(spec.gcs, fetch)
    return []


def _target_for(spec: DatasetSpec, dest_root: Path, url: str) -> Path:
    assert spec.dest is not None
    if spec.dest.endswith("/"):
        name = urllib.parse.unquote(urllib.parse.urlparse(url).path.rsplit("/", 1)[-1])
        return dest_root / spec.dest / name
    return dest_root / spec.dest


def _plan(spec: DatasetSpec, dest_root: Path) -> list[dict[str, Any]]:
    """What a fetch would do, without downloading: target paths, sizes, and which files are already on disk."""
    if spec.method == "census":
        c = spec.census
        assert c is not None and spec.dest is not None
        if c.split_by:
            folder = dest_root / spec.dest
            have = len(list(folder.glob("*.h5ad"))) if folder.is_dir() else 0
            note = f"one H5AD per {c.split_by}" + (f"; {have} already on disk will be kept" if have else "")
            return [{"path": f"{folder}/", "url": f"census:{c.census_version}", "note": note}]
        target = dest_root / spec.dest
        exists = target.is_file()
        return [{"path": str(target), "url": f"census:{c.census_version}", "exists": exists,
                 **({"bytes": target.stat().st_size} if exists else {})}]
    planned = []
    for url, size in plan_urls(spec):
        target = _target_for(spec, dest_root, url)
        exists = target.is_file()
        planned.append({"path": str(target), "url": url, "exists": exists,
                        "bytes": target.stat().st_size if exists else (size if size is not None else _remote_size(url))})
    return planned


def fetch_dataset(spec: DatasetSpec, dest_root: Path, *, dry_run: bool = False, force: bool = False, log: Callable[[str], None] = print) -> FetchResult:
    """Fetch one manifest source into ``dest_root``.

    Files already on disk are never overwritten without ``force``: a file recorded in the lock is
    reused, and a file the fetcher did not download is kept as is (status ``kept`` when every
    file of the source is like that, so a hand-placed or historical file is not re-registered).
    The lock is updated after every file, so an interrupted multi-file fetch resumes.
    """
    if not spec.downloadable:
        return FetchResult(spec.id, "manual", message=f"[{spec.access}/{spec.method}] {spec.instructions}")
    lock = read_lock(dest_root)
    previous = lock["datasets"].get(spec.id)
    if previous and previous.get("complete", True) and not force and all(Path(f["path"]).is_file() for f in previous.get("files", [])):
        return FetchResult(spec.id, "present", previous["files"], "already downloaded (use --force to refetch)")
    if dry_run:
        try:
            planned = _plan(spec, dest_root)
        except Exception as exc:  # noqa: BLE001 - reported per dataset
            return FetchResult(spec.id, "failed", message=f"{type(exc).__name__}: {exc}")
        if not force and planned and all(p.get("exists") for p in planned):
            return FetchResult(spec.id, "kept", planned, KEPT_MESSAGE)
        return FetchResult(spec.id, "planned", planned, spec.census.obs_value_filter if spec.census else "")

    known = {} if force or not previous else {f["path"]: f for f in previous.get("files", [])}
    files: list[dict[str, Any]] = []
    new = 0

    def save(complete: bool) -> None:
        lock["datasets"][spec.id] = {
            "title": spec.title, "license": spec.license, "attribution": spec.attribution, "permitted_uses": spec.permitted_uses,
            "domains": spec.domains, "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds"), "complete": complete, "files": files,
        }
        write_lock(dest_root, lock)

    def reuse(target: Path, url: str) -> dict[str, Any] | None:
        if force or not target.is_file():
            return None
        record = known.get(str(target))
        if record and record.get("bytes") == target.stat().st_size:
            return record
        return _file_record(target, url, found_on_disk=True)

    def add(record: dict[str, Any], downloaded: bool) -> None:
        nonlocal new
        files.append(record)
        if downloaded:
            new += 1
            save(complete=False)

    try:
        if spec.method == "census":
            assert spec.census is not None and spec.dest is not None
            existing = None if spec.census.split_by else reuse(dest_root / spec.dest, f"census:{spec.census.census_version}")
            if existing is not None:
                add(existing, False)
            else:
                log(f"  querying CELLxGENE Census {spec.census.census_version} (this can take minutes)")
                _census_download(spec, dest_root, reuse=reuse, add=add, log=log)
        else:
            for url, _size in plan_urls(spec):
                target = _target_for(spec, dest_root, url)
                record = reuse(target, url)
                if record is not None:
                    log(f"  keeping {target} (already on disk)")
                    add(record, False)
                else:
                    log(f"  downloading {url}")
                    add(download_file(url, target), True)
    except Exception as exc:  # noqa: BLE001 - reported per dataset; other datasets continue
        return FetchResult(spec.id, "failed", files, message=f"{type(exc).__name__}: {exc}")
    if new == 0 and previous is None and all(f.get("found_on_disk") for f in files):
        return FetchResult(spec.id, "kept", files, KEPT_MESSAGE)
    save(complete=True)
    return FetchResult(spec.id, "downloaded" if new else "present", files)


def register_downloads(dest_root: Path, ids: list[str], *, database_url: str | None = None, principal_name: str = "dataset-fetcher") -> list[str]:
    """Register downloaded files as dataset versions (checksummed, with license and permitted uses)."""
    from sqlalchemy import select

    from genesis_x_core.contracts import Role
    from genesis_x_core.storage.db import make_engine, make_session_factory, session_scope
    from genesis_x_core.storage.orm import Dataset
    from genesis_x_data.registry import add_version, register_dataset
    from genesis_x_governance.permissions import Principal

    lock = read_lock(dest_root)
    principal = Principal(principal_name, Role.RESEARCHER)
    factory = make_session_factory(make_engine(database_url))
    registered = []
    with session_scope(factory) as session:
        for dataset_id in ids:
            entry = lock["datasets"].get(dataset_id)
            if not entry:
                continue
            dataset = session.execute(select(Dataset).where(Dataset.name == dataset_id)).scalar_one_or_none()
            if dataset is None:
                dataset = register_dataset(session, principal, {
                    "name": dataset_id, "source": entry["attribution"], "license": entry["license"],
                    "permitted_uses": entry["permitted_uses"], "description": entry["title"],
                })
            version_label = entry["retrieved_at"][:10]
            existing = {v.version for v in dataset.versions}
            for index, file in enumerate(entry["files"]):
                label = version_label if len(entry["files"]) == 1 else f"{version_label}#{index + 1}"
                if label in existing:
                    continue
                add_version(session, principal, dataset.id, {"version": label, "path": file["path"],
                                                             "lineage": {"source_url": file["url"], "retrieved_at": entry["retrieved_at"], **({"census": file["census"]} if "census" in file else {}),
                                                                         **({"found_on_disk": True} if file.get("found_on_disk") else {})}})
            registered.append(dataset_id)
    return registered
