"""Domain 22 (V): Laboratory automation, the Human-Supervised Self-Driving Lab Controller.

Implemented: plate protocols with interlocks that block unsafe or incomplete runs, randomised 96- and
384-well layouts, qPCR plates generated from planned Domain 08 experiments, Opentrons Python API v2
export with a simulated step-by-step dry run, release only through a human approval with separation of
duties, and a Gaussian-process optimiser for campaigns, benchmarked against random search.

The platform never drives an instrument. Exported protocols are text for a person to review and run.
"""
MODULE_ID = "V"
NUMBER = 22
STATUS = "partially_implemented"

LIMITATIONS = [
    "No instrument is driven: protocols are generated, checked and dry-run on a simulated OT-2 only.",
    "Interlock limits (pipette ranges, well volumes, dead volumes, temperatures) are configured assumptions from labware definitions, not calibration data.",
    "The dry run checks the protocol's logic and volumes, not liquid-handling accuracy, evaporation or reagent stability.",
    "The reference gene is a configured default; its stability across age must be validated before qPCR results are interpreted.",
    "The optimiser benchmark uses analytic test functions; it shows the software behaves as designed, not that it will find good lab conditions.",
]
