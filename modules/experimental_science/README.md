# Experimental science (Domain H) — partially implemented

Implemented: experiment records (`/api/v1/experiments`) and the fail-closed readiness gate (`/experiments/validate`, `/experiments/simulate`). A simulation is never run, and no prediction is produced, without a registered dataset version that passed QC, a stated intervention and control, a target cell population, a reference genome and a validated perturbation model. None is registered yet.

Planned: Experiment Value Calculator, assay and plate QC, protocol versioning, observation ingestion into closed-loop learning.
