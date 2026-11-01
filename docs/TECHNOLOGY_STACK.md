# Technology stack

What runs today, against the master prompt's default stack. Dependencies are added when a module needs them (master prompt, Part 5); versions are pinned in `requirements/lock.txt` and `apps/web/package-lock.json`.

| Area | In use | Prompt default not yet used, and why |
|---|---|---|
| Backend | Python 3.11+ (3.13 in development), FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, a separate worker process | — |
| Database | SQLite through SQLAlchemy | PostgreSQL and pgvector: one workstation does not need them yet; switching is a `GENESIS_DATABASE_URL` change (DECISIONS D-003) |
| Queue | database-backed run queue, polled by the worker | Redis: not needed for one machine |
| Scientific computing | NumPy, SciPy, pandas, AnnData, h5py, scikit-learn 1.8+, joblib | Scanpy, PyArrow, Biopython: added with the first module that needs them |
| Quantum chemistry | PySCF; an exact statevector simulator in NumPy | Qiskit, PennyLane: not needed for exact simulation (DECISIONS D-004); planned for noise models and hardware adapters |
| Data access | urllib transport with resumable checksummed downloads (`genesis_x_connectors`), CELLxGENE Census (Linux, macOS, WSL) | DVC: the dataset registry and checksums cover versioning for now |
| Machine learning | scikit-learn | PyTorch, JAX, Transformers, PyTorch Geometric, DGL, DeepChem, RDKit, OpenMM: arrive with Domains 06, 07, 12 and 25 |
| Frontend | Next.js 15, React 19, TypeScript, three.js 0.186 with React Three Fiber and postprocessing; plain CSS with design tokens | Tailwind, Plotly, Cytoscape.js: the 3D hologram system draws graphs and charts directly |
| Observability | JSON logs (`genesis_x_monitoring`), readiness checks, request IDs | Prometheus, Grafana, OpenTelemetry: no deployed service to scrape yet |
| Experiment tracking | workflow runs, reproducibility passports, the model registry | MLflow: the platform's own registry records what MLflow would |
| Hosting | local (WSL on the owner's machine); a read-only dashboard snapshot on Vercel | Docker images exist for the API (`infra/containers/Dockerfile.api`); object storage not needed yet |
| Tests | pytest (unit, integration, contract, security, leakage, scientific, end-to-end, module, example), Playwright screenshots of the dashboard | frontend component tests not written yet |
