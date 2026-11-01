import time

import pytest

from genesis_x_core.identifiers import PREFIXES, is_id, kind_of, new_id
from genesis_x_provenance import canonical_json, portable_uri, resolve_uri, sha256_bytes, sha256_file


def test_identifiers_are_typed_unique_and_time_sortable():
    first = new_id("dataset")
    time.sleep(0.002)
    second = new_id("dataset")
    assert first != second and first < second
    assert kind_of(first) == "dataset"
    assert is_id(first, "dataset") and not is_id(first, "model")
    assert all(len(new_id(k).split("_", 1)[1]) == 25 for k in PREFIXES)


@pytest.mark.parametrize("bad", ["", "ds_short", "zz_" + "0" * 25, "DS_" + "0" * 25])
def test_invalid_identifiers_are_rejected(bad):
    with pytest.raises(ValueError):
        kind_of(bad)
    with pytest.raises(ValueError):
        new_id("not-a-kind")


def test_canonical_json_is_order_independent():
    assert canonical_json({"b": 1, "a": [1, 2]}) == canonical_json({"a": [1, 2], "b": 1})
    assert sha256_bytes(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_portable_uris_round_trip(tmp_path):
    root = tmp_path / "data"
    (root / "sub").mkdir(parents=True)
    f = root / "sub" / "x.h5ad"
    f.write_bytes(b"123")
    uri = portable_uri(f, roots={"data": root})
    assert uri == "data://sub/x.h5ad"
    assert resolve_uri(uri, roots={"data": root}) == f
    assert sha256_file(f) == sha256_bytes(b"123")
    outside = tmp_path / "other.txt"
    outside.write_text("x")
    assert portable_uri(outside, roots={"data": root}).startswith("file://")
    with pytest.raises(ValueError):
        resolve_uri("results://x", roots={"data": root})


def test_old_import_paths_resolve_to_the_moved_modules():
    """Saved scripts and notebooks from before the 1 Nov 2026 restructure keep working: the old name is the same module object."""
    import importlib

    pairs = [("modules.aging.age_x.model", "modules.domain_02_age_x.model"), ("modules.causal_biology.falsification", "modules.domain_04_causal_biology.falsification"),
             ("genesis_x_evidence.reference_graph", "genesis_x_knowledge_graph.reference_graph"), ("genesis_x_core.provenance", "genesis_x_provenance.core"),
             ("modules.experimental_science.value", "modules.domain_08_experimental_science.value")]
    for old, new in pairs:
        assert importlib.import_module(old) is importlib.import_module(new), old
    from modules.genomics.omni_genome_x.index import ReferenceIndex
    from modules.domain_03_omni_genome_x.index import ReferenceIndex as Moved
    assert ReferenceIndex is Moved
