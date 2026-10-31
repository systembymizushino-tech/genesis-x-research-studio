"""Dataset acquisition logic, tested without network access."""
import hashlib
import json
from pathlib import Path

import pytest

from genesis_x_data.acquisition import (
    DatasetSpec,
    GcsSpec,
    ListingStep,
    download_file,
    fetch_dataset,
    load_manifest,
    parse_index,
    pick,
    read_lock,
    resolve_gcs,
    resolve_listing,
)

INDEX = """<html><body><a href="../">Parent</a><a href="?C=M">sort</a>
<a href="24.09/">24.09/</a><a href="25.03/">25.03/</a><a href="25.12/">25.12/</a><a href="latest/">latest/</a>
<a href="https://elsewhere.org/x">x</a></body></html>"""


def test_manifest_is_valid_and_covers_the_blueprint():
    manifest = load_manifest()
    ids = [d.id for d in manifest.datasets]
    assert len(ids) == len(set(ids))
    domains = {dom for d in manifest.datasets for dom in d.domains}
    assert {"A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "M", "N", "P", "Q"} <= domains
    tier1 = manifest.select(tier=1)
    assert "tms_liver_smartseq2" in {d.id for d in tier1}
    assert all(d.tier == 1 for d in tier1)
    for d in manifest.datasets:
        if d.access != "open":
            assert not d.downloadable, f"{d.id} must never be auto-downloaded"
    liver = next(d for d in manifest.datasets if d.id == "tms_liver_smartseq2")
    assert liver.census.expect == {"n_obs": 2859, "n_donors": 9} and liver.census.census_version == "2025-11-08"


def test_manifest_rejects_unsafe_or_inconsistent_entries():
    base = dict(id="x", title="t", domains=["A"], tier=1, license="CC0", attribution="a", permitted_uses=["research"], verified="v")
    with pytest.raises(ValueError, match="relative path"):
        DatasetSpec(**base, access="open", method="http", url="https://a/b", dest="../../etc/passwd")
    with pytest.raises(ValueError, match="manual"):
        DatasetSpec(**base, access="controlled", method="http", url="https://a/b", dest="x")
    with pytest.raises(ValueError, match="requires 'url'"):
        DatasetSpec(**base, access="open", method="http", dest="x")


def test_index_parsing_and_version_picking():
    names = parse_index(INDEX)
    assert names == ["24.09/", "25.03/", "25.12/", "latest/"]
    assert pick(names, r"^(\d+)\.(\d+)/$") == ["25.12/"]
    assert pick(["chembl_9_sqlite.tar.gz", "chembl_36_sqlite.tar.gz"], r"chembl_(\d+)_sqlite") == ["chembl_36_sqlite.tar.gz"]
    assert pick(names, r"nothing") == []


def test_listing_walk_with_append_and_all():
    pages = {
        "https://ftp.example.org/platform/": INDEX,
        "https://ftp.example.org/platform/25.12/output/target/": '<a href="part-0.parquet">p0</a><a href="part-1.parquet">p1</a><a href="_SUCCESS">s</a>',
    }
    urls = resolve_listing(
        [ListingStep(index="https://ftp.example.org/platform/", pattern=r"^(\d+)\.(\d+)/$"), ListingStep(append="output/target/"), ListingStep(pattern=r"\.parquet$", all=True)],
        fetch=lambda url: pages[url].encode(),
    )
    assert urls == ["https://ftp.example.org/platform/25.12/output/target/part-0.parquet", "https://ftp.example.org/platform/25.12/output/target/part-1.parquet"]
    with pytest.raises(LookupError, match="matches"):
        resolve_listing([ListingStep(index="https://ftp.example.org/platform/", pattern="zzz")], fetch=lambda url: pages[url].encode())


def test_gcs_resolution():
    payload = {"items": [{"name": "bulk-gex/v10/rna-seq/GTEx_v10_gene_tpm.gct.gz", "size": "123"}, {"name": "bulk-gex/v10/rna-seq/GTEx_v10_gene_reads.gct.gz", "size": "9"}]}
    urls = resolve_gcs(GcsSpec(bucket="adult-gtex", prefix="bulk-gex/v10/rna-seq/", pattern=r"gene_tpm\.gct\.gz$"), fetch=lambda url: json.dumps(payload).encode())
    assert urls == [("https://storage.googleapis.com/adult-gtex/bulk-gex/v10/rna-seq/GTEx_v10_gene_tpm.gct.gz", 123)]


def test_download_is_checksummed_and_recorded(tmp_path):
    source = tmp_path / "src.txt"
    source.write_bytes(b"genesis")
    out = download_file(source.as_uri(), tmp_path / "dest" / "copy.txt")
    assert out["sha256"] == hashlib.sha256(b"genesis").hexdigest() and out["bytes"] == 7
    assert (tmp_path / "dest" / "copy.txt").read_bytes() == b"genesis"
    spec = DatasetSpec(id="toy", title="toy", domains=["A"], tier=1, access="open", method="http", url=source.as_uri(), dest="ref/toy.txt",
                       license="CC0", attribution="test", permitted_uses=["research"], verified="test")
    first = fetch_dataset(spec, tmp_path / "root", log=lambda _m: None)
    assert first.status == "downloaded"
    assert read_lock(tmp_path / "root")["datasets"]["toy"]["license"] == "CC0"
    assert fetch_dataset(spec, tmp_path / "root", log=lambda _m: None).status == "present"


def test_manual_and_controlled_sources_only_return_instructions(tmp_path):
    ukb = next(d for d in load_manifest().datasets if d.id == "uk_biobank")
    result = fetch_dataset(ukb, tmp_path)
    assert result.status == "manual" and "Access Management" in result.message
    assert not (tmp_path / "genesis-x-downloads.json").exists()


def test_downloads_register_as_checksummed_dataset_versions(tmp_path, monkeypatch):
    from genesis_x_core.storage.db import create_all, make_engine, session_scope, make_session_factory
    from genesis_x_core.storage.orm import Dataset
    from genesis_x_data.acquisition import register_downloads

    root = tmp_path / "data"
    monkeypatch.setenv("GENESIS_DATA_ROOT", str(root))
    source = tmp_path / "src.obo"
    source.write_text("format-version: 1.2")
    spec = DatasetSpec(id="toy_ontology", title="toy", domains=["K"], tier=1, access="open", method="http", url=source.as_uri(),
                       dest="reference/toy.obo", license="CC BY 4.0", attribution="test", permitted_uses=["research"], verified="test")
    assert fetch_dataset(spec, root, log=lambda _m: None).status == "downloaded"
    url = f"sqlite:///{tmp_path / 'reg.db'}"
    create_all(make_engine(url))
    assert register_downloads(root, ["toy_ontology"], database_url=url) == ["toy_ontology"]
    assert register_downloads(root, ["toy_ontology"], database_url=url) == ["toy_ontology"]  # idempotent
    with session_scope(make_session_factory(make_engine(url))) as s:
        ds = s.query(Dataset).filter_by(name="toy_ontology").one()
        assert ds.license == "CC BY 4.0" and len(ds.versions) == 1
        assert ds.versions[0].uri == "data://reference/toy.obo" and ds.versions[0].checksum_sha256


def test_cli_lists_manifest(capsys):
    from app.cli import main

    assert main(["data", "list", "--tier", "1"]) == 0
    out = capsys.readouterr().out
    assert "tms_liver_smartseq2" in out and "uk_biobank" not in out


def test_cli_run_reports_unknown_dataset(tmp_path, monkeypatch, capsys):
    from app.cli import main

    monkeypatch.setenv("GENESIS_DATABASE_URL", f"sqlite:///{tmp_path / 'cli.db'}")
    monkeypatch.setenv("GENESIS_RESULTS_ROOT", str(tmp_path / "results"))
    assert main(["run", "aging.train_stage_classifier", "--dataset", "not_registered"]) == 2
    assert "data fetch --only not_registered" in capsys.readouterr().out
    assert main(["run", "system.selfcheck"]) == 0


def _toy(url, dest, **kw):
    return DatasetSpec(id=kw.pop("id", "toy"), title="toy", domains=["A"], tier=1, access="open", method=kw.pop("method", "http"), url=url, dest=dest,
                       license="CC0", attribution="test", permitted_uses=["research"], verified="test", **kw)


def test_existing_file_not_downloaded_by_the_fetcher_is_kept(tmp_path):
    """A hand-placed or historical file (like the AGE-X liver H5AD) must never be silently replaced."""
    source = tmp_path / "src.txt"
    source.write_bytes(b"fresh copy")
    root = tmp_path / "root"
    (root / "ref").mkdir(parents=True)
    (root / "ref" / "toy.txt").write_bytes(b"historical")
    spec = _toy(source.as_uri(), "ref/toy.txt")
    planned = fetch_dataset(spec, root, dry_run=True)
    assert planned.status == "kept" and planned.files[0]["exists"]
    kept = fetch_dataset(spec, root, log=lambda _m: None)
    assert kept.status == "kept" and kept.files[0]["found_on_disk"]
    assert (root / "ref" / "toy.txt").read_bytes() == b"historical"
    assert "toy" not in read_lock(root)["datasets"]  # not recorded, so --register leaves it alone
    replaced = fetch_dataset(spec, root, force=True, log=lambda _m: None)
    assert replaced.status == "downloaded" and (root / "ref" / "toy.txt").read_bytes() == b"fresh copy"


def test_error_pages_are_rejected_not_saved(tmp_path):
    from genesis_x_data.acquisition import check_content

    page = tmp_path / "served.zip"
    page.write_bytes(b"\n  <!DOCTYPE html><html><body>Please accept cookies</body></html>")
    with pytest.raises(ValueError, match="not a .zip file"):
        download_file(page.as_uri(), tmp_path / "out" / "genage.zip")
    assert not list((tmp_path / "out").iterdir())  # neither the file nor a .part is left behind
    html_as_text = tmp_path / "served.txt"
    html_as_text.write_bytes(b"<html><body>404</body></html>")
    with pytest.raises(ValueError, match="HTML page"):
        check_content(html_as_text, "ReactomePathways.txt")
    good = tmp_path / "ok.gz"
    good.write_bytes(b"\x1f\x8b\x08\x00rest")
    check_content(good)
    result = fetch_dataset(_toy(page.as_uri(), "ref/genage.zip"), tmp_path / "root", log=lambda _m: None)
    assert result.status == "failed" and "error page" in result.message


def test_interrupted_multi_file_fetch_resumes(tmp_path, monkeypatch):
    import genesis_x_data.acquisition as acq

    first, second = tmp_path / "part-0.parquet", tmp_path / "part-1.parquet"
    first.write_bytes(b"PAR1 first")
    monkeypatch.setattr(acq, "plan_urls", lambda spec: [(first.as_uri(), None), (second.as_uri(), None)])
    spec = _toy(None, "ot/", method="listing", listing=[ListingStep(index="https://example.org/")])
    root = tmp_path / "root"
    failed = fetch_dataset(spec, root, log=lambda _m: None)
    assert failed.status == "failed"
    entry = read_lock(root)["datasets"]["toy"]
    assert entry["complete"] is False and len(entry["files"]) == 1
    second.write_bytes(b"PAR1 second")
    resumed = fetch_dataset(spec, root, log=lambda _m: None)
    assert resumed.status == "downloaded" and len(resumed.files) == 2
    assert not resumed.files[0].get("found_on_disk")  # recognised from the lock, not treated as foreign
    assert read_lock(root)["datasets"]["toy"]["complete"] is True
    assert fetch_dataset(spec, root, log=lambda _m: None).status == "present"


def test_census_split_needs_a_folder_destination():
    from genesis_x_data.acquisition import CensusSpec

    census = CensusSpec(census_version="2025-11-08", organism="Mus musculus", obs_value_filter="assay == 'Smart-seq2'",
                        obs_column_names=["donor_id"], var_column_names=["feature_id"], split_by="tissue_general")
    with pytest.raises(ValueError, match="folder"):
        _toy(None, "processed/all.h5ad", method="census", census=census)
    assert _toy(None, "processed/all/", method="census", census=census).census.split_by == "tissue_general"
    spec = next(d for d in load_manifest().datasets if d.id == "tms_facs_all_tissues")
    assert spec.census.split_by == "tissue_general" and spec.dest.endswith("/")


def test_census_split_writes_one_file_per_tissue_and_resumes(tmp_path, monkeypatch):
    import sys
    import types

    import anndata as ad
    import numpy as np
    import pandas as pd
    from contextlib import contextmanager

    from genesis_x_data.acquisition import CensusSpec

    obs = pd.DataFrame({"tissue_general": ["liver", "liver", "bone marrow", "heart"]})
    queries = []

    class Table:
        def __init__(self, frame):
            self.frame = frame

        def read(self):
            return self

        def concat(self):
            return self

        def to_pandas(self):
            return self.frame

    datasets = pd.DataFrame({"collection_name": ["Tabula Muris Senis", "Other atlas"], "dataset_id": ["tms-1", "other-1"]})

    @contextmanager
    def open_soma(census_version):
        yield {"census_info": {"datasets": Table(datasets)}}

    def get_obs(census, organism, value_filter, column_names):
        assert "dataset_id in ['tms-1']" in value_filter
        return obs[column_names]

    def get_anndata(census, organism, obs_value_filter, obs_column_names, var_column_names):
        queries.append(obs_value_filter)
        tissue = obs_value_filter.rsplit("== ", 1)[1].strip("'")
        n = int((obs["tissue_general"] == tissue).sum())
        return ad.AnnData(X=np.ones((n, 3), dtype=np.float32),
                          obs=pd.DataFrame({"donor_id": [f"d{i}" for i in range(n)]}, index=[f"c{i}" for i in range(n)]))

    monkeypatch.setitem(sys.modules, "cellxgene_census", types.SimpleNamespace(open_soma=open_soma, get_obs=get_obs, get_anndata=get_anndata))
    census = CensusSpec(census_version="2025-11-08", organism="Mus musculus", obs_value_filter="assay == 'Smart-seq2'",
                        obs_column_names=["donor_id"], var_column_names=["feature_id"], collection_match="tabula muris senis", split_by="tissue_general")
    spec = _toy(None, "processed/tms_all/", method="census", census=census)
    root = tmp_path / "root"
    (root / "processed" / "tms_all").mkdir(parents=True)
    ad.AnnData(X=np.zeros((1, 3), dtype=np.float32)).write_h5ad(root / "processed" / "tms_all" / "heart.h5ad")  # from an earlier, interrupted run
    result = fetch_dataset(spec, root, log=lambda _m: None)
    assert result.status == "downloaded"
    names = sorted(Path(f["path"]).name for f in result.files)
    assert names == ["bone_marrow.h5ad", "heart.h5ad", "liver.h5ad"]
    assert len(queries) == 2 and not any("heart" in q for q in queries)  # the existing tissue was not queried again
    liver = next(f for f in result.files if f["path"].endswith("liver.h5ad"))
    assert liver["census"]["observed"]["n_obs"] == 2 and liver["census"]["part"] == {"tissue_general": "liver"}
    assert ad.read_h5ad(liver["path"]).n_obs == 2
    assert not list((root / "processed" / "tms_all").glob("*.part"))


def test_cli_dry_run_shows_kept_files_sizes_and_total(tmp_path, monkeypatch, capsys):
    import genesis_x_data.acquisition as acq
    from app.cli import main

    small, big = tmp_path / "small.txt", tmp_path / "big.txt"
    small.write_bytes(b"x" * 20_000)
    big.write_bytes(b"y" * 3_000_000)
    root = tmp_path / "root"
    (root / "ref").mkdir(parents=True)
    (root / "ref" / "liver.txt").write_bytes(b"historical")
    manifest = acq.Manifest(schema_version="1", manifest_version="test", datasets=[
        _toy(small.as_uri(), "ref/small.txt", id="small"), _toy(big.as_uri(), "ref/big.txt", id="big"), _toy(big.as_uri(), "ref/liver.txt", id="liver")])
    monkeypatch.setattr(acq, "load_manifest", lambda: manifest)
    assert main(["data", "fetch", "--tier", "1", "--dest", str(root), "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "(20.0 KB)" in out and "(3.0 MB)" in out
    assert "keep: " in out and "liver.txt" in out and "left untouched" in out
    assert "kept 1, planned 2" in out and "To download: 0.00 GB in 2 files" in out
