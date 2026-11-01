"""Scientific domain modules, one folder per domain of the master build prompt (``domain_01`` to ``domain_25``).

Each module has a ``module.yaml`` manifest, a ``config.yaml``, a README with its implementation and
validation status and known limitations, its source, data schemas, tests and an example workflow.
``modules/catalog.yaml`` is the status registry the API serves.
"""
import genesis_x_core  # noqa: F401  (installs redirects so pre-restructure import paths keep working)
