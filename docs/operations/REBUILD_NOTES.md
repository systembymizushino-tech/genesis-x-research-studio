# Rebuild notes — 30 Oct 2026

**What happened:** on 30 Oct 2026 the owner asked for a from-scratch rebuild to the Complete Master Architecture, with permanent deletion of all existing files. The previous folder was not under version control.

**Audit before deletion (read-only):**
- FastAPI scaffold v0.1 with 7 endpoints; 13/13 tests passed.
- AGE-X package `genesis_x_aging_prediction` with v1 and v2 artifacts. Both loaded and predicted through the API, but only under scikit-learn ≥ 1.8.
- Results: v2 held-out evaluation, 24-fold all-donor evaluation, hepatocyte pseudobulk and gene-stability audit (see `docs/validation/AGE_X_HISTORY.md`).
- Next.js single-page UI; an identical duplicate copy `_aging_prediction_staging`; empty scaffold folders.

**Carried forward:**
- Normalization, artifact format (v1 and v2 load), inference contract, read-only AnnData bridge (OMNI-GENOME-X loader preferred via `GENESIS_OMNI_ROOT`).
- Donor-held-out protocols, all-donor splits, pseudobulk LOO and gene-stability audit, now on shared validation services.
- The fail-closed experiment readiness gate.

**Not carried forward (deleted):** trained artifacts, prediction CSVs and JSON reports, the old UI and the staging duplicate.

**Fixed while porting:**
- scikit-learn requirement corrected from `>=1.4` to `>=1.8` (with Python 3.11+).
- Absolute paths in reports replaced by portable URIs.
- `/models` no longer reports an empty registry while models exist; it reads the registry.
- The model registry now gates inference on lifecycle state and checksums.
