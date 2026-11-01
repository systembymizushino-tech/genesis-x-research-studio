# Deployment guide

Local research deployment on the owner's workstation (WSL), and the read-only dashboard snapshot on Vercel.

## After pulling the 1 Nov 2026 restructure

The code moved into the master prompt's layout (`modules/domain_NN_*`, 15 packages). Once, in WSL with the virtual environment active:

```bash
uv pip install -e . --no-deps        # registers the new packages (genesis_x_provenance, _security, _compute, ...)
genesis-x db upgrade                 # migration 0002 (experiment kinds, observation conditions)
PYTHONPATH=$PWD:$PWD/apps/api:$PWD/packages python -m pytest -q
```

Old import paths (for example `modules.aging.age_x`) still resolve, so saved notebooks and scripts keep working.

## Publishing the dashboard snapshot (Vercel)

With the API running against your data: `cd apps/web && npm run build && npm run snapshot`, then run `scripts\deploy-vercel.cmd` from `apps\web` (in WSL: `cmd.exe /c 'scripts\deploy-vercel.cmd'`). The snapshot recorder refuses pages that show an API error and snapshots much smaller than the last one, and removes local file paths before writing.

# Running GENESIS-X

## Where to run it on this computer

Your TMS liver dataset lives inside WSL (`/home/geronet/AGE-X/data/...`), and this repository lives on Windows (`C:\Users\presi\Projects\genesis-x-research-studio`, visible from WSL as `/mnt/c/Users/presi/Projects/genesis-x-research-studio`). Run the **API and worker inside WSL** so they can read the dataset. Run the dashboard from either side.

WSL's system Python is 3.10, which is too old: scikit-learn 1.8+ needs Python 3.11+. Use `uv` to get a newer Python without touching the system:

```bash
# inside WSL
cd /mnt/c/Users/presi/Projects/genesis-x-research-studio
curl -LsSf https://astral.sh/uv/install.sh | sh        # once
uv venv --python 3.13 ~/.venvs/genesis-x && source ~/.venvs/genesis-x/bin/activate
uv pip install -r requirements/lock.txt && uv pip install -e . --no-deps
cp configs/development/.env.example .env                # then edit .env
set -a; . ./.env; set +a
genesis-x db upgrade
genesis-x serve            # http://127.0.0.1:8000/docs
genesis-x worker           # second WSL terminal
```

Keep the virtual environment in your WSL home (`~/.venvs`), not inside the Windows folder: Linux virtual environments on `/mnt/c` are slow, and Windows cannot use them.

Dashboard (Windows PowerShell or WSL):

```powershell
cd apps\web
copy .env.example .env.local     # GENESIS_API_URL=http://127.0.0.1:8000
npm install
npm run dev                      # http://localhost:3000
```

The dashboard draws each page's live data as a 3D hologram (WebGL, three.js) behind the page: the module registry as a helix with orbiting services and domains, runs as a spiral, evidence as a ring tower from E0 to E5, model lifecycle stations around the AGE-X validation gauge, datasets as light columns and the audit log as a chain. Each hologram is built by a particle swarm sampled from its own geometry: on first load the projector ignites and the particles rise out of it; on every page change they flow from one hologram into the next, then the solid hologram scans in. The pointer ripples the hologram it touches, and a targeting reticle locks onto whatever you point at.

The **Biology** page is a guided, auto-playing tour from gene to protein in six holograms: a cell (membrane, nucleus and pores, nucleolus, chromatin, mitochondria, ribosomes, endoplasmic reticulum); a duplicated chromosome with its centromere and a gene locus unwinding into nucleosomes; the DNA double helix with colour-coded A–T and G–C base pairs and a gene with promoter, exons and introns; transcription by RNA polymerase II into mRNA with a 5′ cap; translation by a ribosome (rRNA and protein subunits) with tRNAs at the E, P and A sites and a growing peptide; and a folded protein with helices, a beta sheet, loops, surface and active site. The particles flow from one chapter's hologram into the next. Each chapter ties the biology to what the platform measures, with live numbers from the API (cells and genes in the AGE-X dataset, genes stable across folds, module status, which reference data is registered). The shapes are schematic, not to scale.

The **Genome** page draws all 21 mouse chromosomes from GENCODE M39 to scale, hanging from their centromeres (mouse chromosomes are acrocentric), with brightness showing protein-coding gene density per 2 Mb. Amber rings mark the genes AGE-X selected in every validation fold, at their real positions; pink and violet ticks mark GenAge and CellAge genes; the nodes beneath are the top GO processes, Reactome pathways and the GenAge and CellAge lists from `genomics.enrichment`, linked by light threads to their member genes (wireframe means not significant at FDR 0.05). A scanning line sweeps the karyotype. Selecting a gene unfurls a magnified double helix beside it. The page has a gene lookup (symbol or Ensembl ID) with orthologs, ageing annotations, Reactome pathways, GO processes and how often AGE-X selected the gene, the full enrichment tables, and the provenance of every reference source. It needs the reference index: `genesis-x run genomics.build_reference_index`, then `genesis-x run genomics.enrichment` after a gene-stability audit.

**Explore mode** makes every hologram interactive. Open it with "Explore in 3D", the **E** key, or by clicking or double-clicking anything in a hologram; the page steps aside and the hologram fills the screen.

* Drag to rotate, scroll or pinch to zoom, right-drag to pan. Double-click zooms toward that point.
* Click an object, or a label in the Biology tour, to fly the camera to it and open its information panel: module status, code location and gaps; run state, timing, errors; claim statement and maturity; model lifecycle, validation and limitations; what each AGE-X gauge measure means; donor roles; dataset license, uses, size, checksum and location; audit-event operation and actor; definitions for every labelled part of the cell; chromosome size and gene counts; a gene's location, orthologs, ageing annotations, pathways and fold selection; an annotation's overlap, expected count, p and q values.
* The panel's buttons call the platform: **Run again** or **Cancel run** for workflow runs, **Verify checksum** and **Run quality check** (single-cell H5AD files) for datasets, **Show evaluation records** for model versions, **Record as a claim (E0)** for an enrichment result (the claim is created as a proposed observation with the enrichment run linked as evidence; repeated clicks don't duplicate it). "Show in the list" jumps to the matching row on the page.
* The search box finds any object in the current hologram by name; ← and → step through them.
* The toolbar has zoom in/out, reset view, auto-rotate, speed (pause, 0.25×, 0.5×, 1×, 2× for slow-motion viewing), labels on/off, full screen and a PNG screenshot of the current frame with all effects.

| Key | Action |
|---|---|
| E | Enter explore mode |
| Esc | Close the panel, then leave explore mode |
| + / − | Zoom in / out |
| R or 0 | Reset the view |
| W A S D | Tilt and rotate |
| ← / → | Previous / next object |
| / | Search |
| Space | Auto-rotate |
| L | Labels |
| F | Full screen |
| P | Screenshot |

The quality picker in the top bar sets the load:

| Level | What you get |
|---|---|
| **Cinematic** (default) | 140,000 assembly particles, reflective floor, light rays from the projector, anamorphic lens streak, foreground bokeh, shock ripple and glitch on each change, scanlines, film grain, neutral film tone mapping |
| **Ultra** | 70,000 particles, bloom, lens streak, shock ripple, colour fringing, grain |
| **High** | 24,000 particles, bloom |
| **Eco** | no particles or post-processing, for weak graphics |

The choice is remembered per browser. Resolution drops automatically if the frame rate falls; the corner read-out shows the current frame rate. **Sound** (projector hum, assembly sweep, lock-on tick, all synthesised in the browser) is off until you switch it on. Motion stops for visitors who prefer reduced motion, and the pages still work without WebGL. When the API is down, every page shows a "No signal" projection and how to start the API.

`npm run dev` compiles pages on first visit; for the smoothest experience use `npm run build` then `npm start`.

## Reproducing AGE-X on the real data

```bash
# inside WSL, environment activated, .env loaded
uv pip install 'cellxgene-census>=1.16'
export GENESIS_DATA_ROOT=/mnt/c/Users/presi/AGE-X/data
genesis-x data fetch --only tms_liver_smartseq2 --register      # CELLxGENE Census 2025-11-08 query, checksummed
for wf in aging.train_stage_classifier aging.evaluate_all_donor_splits aging.pseudobulk_evaluation aging.gene_stability_audit; do
  genesis-x run "$wf" --dataset tms_liver_smartseq2 --param seed=42
done
```

Installing `cellxgene-census` (1.18) downgrades pandas from the lock's 3.1.0 to 2.3.3, because Census does not support pandas 3 yet. The full test suite passes with either version, and the AGE-X numbers do not depend on pandas.

If `processed/tms_liver_smartseq2.h5ad` is already in the data root (as on the owner's computer), the fetch reports `kept` and neither replaces nor re-registers it. That copy is already registered as version `2026-09-29` in `var/genesis_x.db`.

If you prefer the copy already in WSL (`/home/geronet/AGE-X/data/processed/tms_liver_smartseq2.h5ad`), set `GENESIS_DATA_ROOT=/home/geronet/AGE-X/data` and register it with `POST /api/v1/datasets` and `/versions` instead. Results land in `var/results/<run_id>/`, each with a `reproducibility-passport.json`, and are listed under `GET /api/v1/reports/runs/<run_id>`. The full dataset catalog and the download instructions are in `docs/data_governance/DATASETS.md`.

## Authentication

* Development: `GENESIS_AUTH_MODE=dev` lets unauthenticated requests act as `dev-admin`. This is refused unless `GENESIS_ENV=development`.
* Anything shared: create keys with `genesis-x keys new --name alice --role researcher`, put them in `GENESIS_API_KEYS` through a secret manager, and set `GENESIS_AUTH_MODE=api_key`. Approval needs a second person, so create at least one `reviewer` key.

## Deployment stages (blueprint section 15)

1. **Development (current):** SQLite in `var/`, local API, worker and dashboard.
2. **Research deployment:** PostgreSQL (`GENESIS_DATABASE_URL=postgresql+psycopg://...`, add `psycopg[binary]`), a separate worker process, object storage mounted as `GENESIS_ARTIFACTS_ROOT` and `GENESIS_RESULTS_ROOT`, restricted network access, and backups of the database and artifact roots.
3. **Scaled** and **production-grade** stages only once there is a measured need. Do not add Kubernetes, a graph database or distributed orchestration before then.

## Hosted read-only copy (Vercel)

The dashboard can be published on Vercel as a **read-only snapshot**: the platform API, database and data stay on this computer, and the hosted copy serves answers recorded from them (`apps/web/snapshot/api.json`). On Vercel it switches to the snapshot by itself (it sees `VERCEL=1`); locally, `GENESIS_SNAPSHOT=1` does the same. In a snapshot every hologram, panel and table works, action buttons are hidden, a badge shows the capture date, and gene lookup covers the genes recorded: AGE-X's every-fold genes and a set of well-known ageing genes.

Refresh the snapshot whenever the data changes (the API must be running):

```powershell
cd apps\web
npm run build
npm run snapshot        # opens every page in record mode and writes snapshot\api.json
```

The recorder replaces local file paths with `[local path]`. Look over the file before publishing: it holds run IDs, dataset names and checksums, model metrics, evidence claims and the audit log's user names. Commit it, then deploy from `apps\web`:

```powershell
scripts\deploy-vercel.cmd   # or double-click it; the first run signs you in and creates the Vercel project
```

`.vercelignore` keeps `.env*` files and build output out of the upload. Without Deployment Protection the production URL is public; Vercel Authentication can restrict it to your Vercel account on every plan. To point a hosted copy at a live API instead, the API must be reachable from the internet with `GENESIS_AUTH_MODE=api_key`; set `GENESIS_LIVE=1`, `GENESIS_API_URL` and `GENESIS_API_KEY` in the Vercel project and protect the deployment, because its buttons act with that key.

## Maintenance commands

| Task | Command |
|---|---|
| Apply migrations | `genesis-x db upgrade` |
| Show module statuses | `genesis-x registry show` |
| Verify the audit chain | `genesis-x audit verify` |
| Regenerate JSON schemas after changing contracts | `genesis-x schemas export` |
| New migration after changing `storage/orm.py` | `alembic revision --autogenerate -m "..."` then review the file |
| Tests | `pytest` |
