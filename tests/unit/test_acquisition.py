"""Dataset acquisition logic, tested without network access."""
import hashlib
import json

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
