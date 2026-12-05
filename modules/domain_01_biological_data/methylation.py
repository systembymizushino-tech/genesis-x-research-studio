"""DNA methylation arrays from GEO series-matrix files: metadata, beta values and quality control.

``read_series_matrix`` streams the gzipped file once. Sample characteristics ("age (y): 67",
"gender: F", "plate: 1") become typed columns; contact fields (names, e-mail, address) are dropped and
never written to a result. Beta values are stored as float32 with missing values as NaN.

Quality control (``methylation_qc``) checks what an analysis needs: that values are proportions
between 0 and 1, the missingness of each sample and each probe, each sample's median beta and the
bimodality expected of a 450k array (most probes near 0 or near 1), and the spread of the metadata.
Probes missing in more than ``max_probe_missing`` of samples and samples missing more than
``max_sample_missing`` of probes are listed for exclusion; nothing is imputed here.

The parsed matrix is cached as ``.npy`` next to the run's results, keyed by the file's checksum.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Any

import numpy as np

DROP = re.compile(r"contact|email|address|phone|fax|city|state|zip|country|institute|department|laboratory|street|name_ch", re.IGNORECASE)


def _split(line: str) -> list[str]:
    return [x.strip().strip('"') for x in line.rstrip("\n").split("\t")]


def _typed(value: str) -> Any:
    try:
        f = float(value)
        return int(f) if f.is_integer() and "." not in value else f
    except ValueError:
        return value


def read_series_matrix(path: str | Path, *, max_probes: int | None = None, chunk: int = 50_000) -> dict[str, Any]:
    """Samples (with typed characteristics), probe ids and a probes x samples float32 matrix."""
    import pandas as pd

    path = Path(path)
    series: dict[str, str] = {}
    samples: dict[str, list[str]] = {}
    characteristics: list[list[str]] = []
    begin = None
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        for number, line in enumerate(handle):
            if line.startswith("!series_matrix_table_begin"):
                begin = number
                break
            if line.startswith("!Series_"):
                key, *vals = _split(line)
                series.setdefault(key[8:], " ".join(vals))
            elif line.startswith("!Sample_"):
                key, *vals = _split(line)
                key = key[8:]
                if key == "characteristics_ch1":
                    characteristics.append(vals)
                elif not DROP.search(key):
                    samples.setdefault(key, vals)
    if begin is None:
        raise ValueError("Not a GEO series matrix: no '!series_matrix_table_begin' line.")
    expected = int(samples.get("data_row_count", ["0"])[0] or 0)
    probes: list[str] = []
    blocks: list[np.ndarray] = []
    reader = pd.read_csv(path, sep="\t", skiprows=begin + 1, index_col=0, na_values=["null", "NA", "NaN", ""], chunksize=chunk,
                         compression="gzip", low_memory=False)
    ids: list[str] = []
    for frame in reader:
        frame = frame[~frame.index.astype(str).str.startswith("!")]
        if not ids:
            ids = [str(c) for c in frame.columns]
        probes.extend(frame.index.astype(str).tolist())
        blocks.append(frame.to_numpy(dtype=np.float32, na_value=np.nan))
        if max_probes and len(probes) >= max_probes:
            break
    beta = np.vstack(blocks) if blocks else np.zeros((0, len(ids)), dtype=np.float32)
    if max_probes:
        beta, probes = beta[:max_probes], probes[:max_probes]
    n = len(ids)
    meta: list[dict[str, Any]] = [{"geo_accession": ids[i]} for i in range(n)]
    for key in ("title", "source_name_ch1", "platform_id", "organism_ch1"):
        if key in samples:
            for i in range(n):
                meta[i][key] = samples[key][i]
    for row in characteristics:
        for i, cell in enumerate(row[:n]):
            if ":" in cell:
                k, v = cell.split(":", 1)
                k = re.sub(r"[^a-z0-9]+", "_", k.strip().lower()).strip("_")
                meta[i][k] = _typed(v.strip())
    return {"series": {k: v for k, v in series.items() if not DROP.search(k)}, "samples": meta, "probes": probes, "beta": beta,
            "expected_rows": expected}


def age_column(samples: list[dict[str, Any]]) -> str | None:
    for key in samples[0] if samples else []:
        if key.startswith("age") and all(isinstance(s.get(key), (int, float)) for s in samples):
            return key
    return None


def methylation_qc(parsed: dict[str, Any], *, max_probe_missing: float = 0.05, max_sample_missing: float = 0.05, near: float = 0.2) -> dict[str, Any]:
    B = parsed["beta"]
    samples = parsed["samples"]
    n_probes, n_samples = B.shape
    finite = np.isfinite(B)
    out_of_range = int(((B < 0) | (B > 1))[finite].sum()) if n_probes else 0
    probe_missing = 1 - finite.mean(axis=1) if n_probes else np.array([])
    sample_missing = 1 - finite.mean(axis=0) if n_probes else np.zeros(n_samples)
    med = np.nanmedian(B, axis=0) if n_probes else np.zeros(n_samples)
    low = np.nanmean(B < near, axis=0) if n_probes else np.zeros(n_samples)
    high = np.nanmean(B > 1 - near, axis=0) if n_probes else np.zeros(n_samples)
    bimodal = low + high
    issues, warnings = [], []
    if out_of_range:
        issues.append(f"{out_of_range} values outside 0 to 1: these are not beta values")
    expected = int(parsed.get("expected_rows") or 0)
    if expected and n_probes != expected:
        issues.append(f"{n_probes} probes read but the file declares {expected}: the file looks truncated or was read partially")
    bad_samples = [samples[i]["geo_accession"] for i in np.flatnonzero(sample_missing > max_sample_missing)]
    bad_probes = int((probe_missing > max_probe_missing).sum())
    if bad_samples:
        warnings.append(f"{len(bad_samples)} samples miss more than {max_sample_missing:.0%} of probes")
    spread = float(np.median(np.abs(bimodal - np.median(bimodal)))) * 1.4826
    z = (bimodal - np.median(bimodal)) / spread if spread > 1e-6 else np.zeros_like(bimodal)
    odd = [samples[i]["geo_accession"] for i in np.flatnonzero(z < -4)] if n_probes >= 1000 else []
    if odd:
        warnings.append(f"{len(odd)} samples have far fewer probes near 0 or 1 than the rest (possible failed hybridisation or mixed sample)")
    age_key = age_column(samples)
    meta_summary: dict[str, Any] = {}
    for key in sorted({k for s in samples for k in s} - {"geo_accession", "title", "source_name_ch1"}):
        values = [s.get(key) for s in samples]
        if all(isinstance(v, (int, float)) for v in values):
            arr = np.asarray(values, dtype=float)
            meta_summary[key] = {"kind": "numeric", "min": float(arr.min()), "median": float(np.median(arr)), "max": float(arr.max()),
                                 "histogram": dict(zip(["edges", "counts"], [x.tolist() for x in np.histogram(arr, bins=16)[::-1]], strict=True))}
        else:
            counts: dict[str, int] = {}
            for v in values:
                counts[str(v)] = counts.get(str(v), 0) + 1
            meta_summary[key] = {"kind": "category", "levels": dict(sorted(counts.items(), key=lambda kv: -kv[1])[:30]), "n_levels": len(counts)}
    status = "failed" if issues else ("passed_with_warnings" if warnings else "passed")
    return {
        "status": status, "issues": issues, "warnings": warnings, "n_probes": int(n_probes), "n_samples": int(n_samples), "declared_probes": expected or None,
        "platform": sorted({str(s.get("platform_id")) for s in samples}), "age_column": age_key,
        "missing": {"total_fraction": float(1 - finite.mean()) if n_probes else 0.0, "probes_over_threshold": bad_probes, "max_probe_missing": max_probe_missing,
                    "samples_over_threshold": bad_samples, "max_sample_missing": max_sample_missing,
                    "per_sample_max": float(sample_missing.max()) if n_samples else 0.0},
        "samples": [{"geo_accession": s["geo_accession"], "missing": float(sample_missing[i]), "median_beta": float(med[i]), "near_0_or_1": float(bimodal[i]),
                     **{k: s[k] for k in s if k not in ("geo_accession", "title", "source_name_ch1", "organism_ch1", "platform_id")}} for i, s in enumerate(samples)],
        "atypical_samples": odd, "metadata": meta_summary,
        "beta_histogram": dict(zip(["counts", "edges"], [x.tolist() for x in np.histogram(B[finite][:: max(1, int(finite.sum() // 2_000_000))], bins=50, range=(0, 1))], strict=True)) if n_probes else {},
    }


def cache(parsed: dict[str, Any], folder: Path) -> dict[str, str]:
    folder.mkdir(parents=True, exist_ok=True)
    np.save(folder / "beta.npy", parsed["beta"])
    (folder / "probes.json").write_text(json.dumps(parsed["probes"]), encoding="utf-8")
    (folder / "samples.json").write_text(json.dumps(parsed["samples"]), encoding="utf-8")
    return {"beta": str(folder / "beta.npy"), "probes": str(folder / "probes.json"), "samples": str(folder / "samples.json")}


def load_cache(folder: Path, *, mmap: bool = True) -> dict[str, Any]:
    return {"beta": np.load(folder / "beta.npy", mmap_mode="r" if mmap else None), "probes": json.loads((folder / "probes.json").read_text(encoding="utf-8")),
            "samples": json.loads((folder / "samples.json").read_text(encoding="utf-8"))}
