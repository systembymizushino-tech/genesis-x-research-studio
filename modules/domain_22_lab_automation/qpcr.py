"""qPCR plates generated from planned Domain 08 experiments.

A two-group qPCR comparison (for example young and old mice) becomes a plate: every animal is measured
with the target assay and the reference-gene assay in technical replicates, and every assay gets its
no-template, no-RT and positive controls. The layout is randomised; the deck, source tubes, volumes and
transfer blocks follow from it. The result is a plan for a person to review, not a run.
"""
from __future__ import annotations

import math
import re
from typing import Any

from genesis_x_core.errors import ValidationFailedError
from modules.domain_22_lab_automation.config import settings
from modules.domain_22_lab_automation.layout import randomise
from modules.domain_22_lab_automation.protocol import (
    Block, Labware, Location, Pipette, PlateProtocol, Reagent, Requirements, Temperature, Transfer, WellAssignment, well_names,
)

TUBE_RACK = "opentrons_24_tuberack_nest_1.5ml_snapcap"
COLD_BLOCK = "opentrons_24_aluminumblock_nest_1.5ml_snapcap"
TEMPERATURE_SLOT = 3
PLATE_SLOT = 1
FREE_SLOTS = [2, 4, 5, 6, 7, 8, 9, 10, 11]
CONTROL_ORDER = ("ntc", "no_rt", "positive")


def _ceil_ul(x: float) -> float:
    return float(math.ceil(x - 1e-9))


def choose_pipette(volume_ul: float, cfg: dict[str, Any]) -> str:
    """The smallest pipette whose range covers the volume (the interlock reports it if none does)."""
    fits = [(spec["max_ul"], model) for model, spec in cfg["pipettes"].items() if spec["min_ul"] <= volume_ul <= spec["max_ul"]]
    return min(fits)[1] if fits else min((spec["max_ul"], model) for model, spec in cfg["pipettes"].items())[1]


def design_from_experiment(design: dict[str, Any], cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Target gene, groups and replicates from a Domain 08 qPCR candidate or planned experiment."""
    cfg = cfg or settings()
    if design.get("kind") != "qpcr_age_comparison":
        raise ValidationFailedError("Only qPCR age-comparison experiments can be turned into a plate.", details={"kind": design.get("kind")})
    gene = design.get("gene")
    n = int(design.get("animals_per_group") or 0)
    if not gene or n < 2:
        raise ValidationFailedError("The experiment needs a gene and at least two animals per group.", details={"gene": gene, "animals_per_group": n})
    m = re.search(r"(\d+)\s+technical replicates", str(design.get("design", "")))
    reps = int(m.group(1)) if m else int(cfg["qpcr"]["technical_replicates"])
    groups = [str(g) for g in (design.get("groups") or ["young", "old"])]
    return {"target_gene": str(gene), "groups": {g: n for g in groups}, "technical_replicates": reps}


def build_qpcr_protocol(*, protocol_id: str, title: str, target_gene: str, groups: dict[str, int], plate_format: str = "96",
                        avoid_edges: bool = False, seed: int = 42, technical_replicates: int | None = None,
                        source: dict[str, Any] | None = None, cfg: dict[str, Any] | None = None) -> tuple[PlateProtocol, dict[str, Any]]:
    """The plate protocol and its layout report. Raises ReadinessError if the reactions do not fit the plate."""
    cfg = cfg or settings()
    q = cfg["qpcr"]
    fmt = q["formats"].get(str(plate_format))
    if fmt is None:
        raise ValidationFailedError(f"Unknown plate format '{plate_format}'; use 96 or 384.")
    reference = str(q["reference_gene"])
    if reference.lower() == target_gene.lower():
        raise ValidationFailedError(f"The target gene {target_gene} is the configured reference gene; choose another reference.")
    assays = [target_gene, reference]
    reps = int(technical_replicates or q["technical_replicates"])
    c_reps = int(q["control_replicates"])
    controls = [c for c in CONTROL_ORDER if c in q["controls"]]
    samples = [(f"{g}-{i}", g) for g, n in groups.items() for i in range(1, int(n) + 1)]

    reactions = [{"role": "sample", "assay": a, "sample_id": s, "group": g, "replicate": r} for s, g in samples for a in assays for r in range(1, reps + 1)]
    reactions += [{"role": c, "assay": a, "sample_id": None, "group": None, "replicate": r} for a in assays for c in controls for r in range(1, c_reps + 1)]
    layout = randomise(reactions, str(plate_format), avoid_edges=avoid_edges, seed=seed)
    wells = sorted((WellAssignment(**w) for w in layout["wells"]), key=lambda w: well_names(*((8, 12) if plate_format == "96" else (16, 24))).index(w.well))

    mix_ul, template_ul = float(fmt["mix_ul"]), float(fmt["template_ul"])
    reaction_ul = mix_ul + template_ul
    overage = float(q["overage"])
    tube_dead = float(cfg["labware"][COLD_BLOCK].get("dead_volume_ul", 0))
    rack_dead = float(cfg["labware"][TUBE_RACK].get("dead_volume_ul", 0))

    # Deck.
    labware = [Labware(name="plate", load_name=fmt["plate"], slot=PLATE_SLOT, label=f"qPCR plate ({plate_format}-well)"),
               Labware(name="reagents", load_name=COLD_BLOCK, slot=None, on_module=True, label=f"Assay mixes and controls at {q['reagent_temperature_c']} °C")]
    free = list(FREE_SLOTS)
    n_racks = math.ceil(len(samples) / 24)
    for i in range(1, n_racks + 1):
        labware.append(Labware(name=f"samples_{i}", load_name=TUBE_RACK, slot=free.pop(0), label=f"Sample cDNA, rack {i}"))

    mix_pip, tpl_pip = choose_pipette(mix_ul, cfg), choose_pipette(template_ul, cfg)
    models = list(dict.fromkeys([mix_pip, tpl_pip]))
    tips_needed = {m: 0 for m in models}
    tips_needed[mix_pip] += len(assays)
    tips_needed[tpl_pip] += len(wells)
    pipettes = []
    for mount, model in zip(("left", "right"), models, strict=False):
        rack_load = cfg["pipettes"][model]["tip_rack"]
        spec = cfg["labware"][rack_load]
        n_tip_racks = max(1, math.ceil(tips_needed[model] / (spec["rows"] * spec["columns"])))
        racks = []
        for _ in range(n_tip_racks):
            if not free:
                break  # the tip interlock reports the shortfall
            name = f"tips_{model.split('_')[0]}_{len(racks) + 1}"
            labware.append(Labware(name=name, load_name=rack_load, slot=free.pop(0), label=f"{model} tips, rack {len(racks) + 1}"))
            racks.append(name)
        pipettes.append(Pipette(name=model.split("_")[0], model=model, mount=mount, tip_racks=racks or ["missing_tip_rack"]))
    pip_name = {m: m.split("_")[0] for m in models}

    # Source tubes and the volumes a person loads.
    cold_wells = well_names(4, 6)
    sample_wells = well_names(4, 6)
    reagents: list[Reagent] = []
    mix_loc = {}
    for i, assay in enumerate(assays):
        n_wells = sum(1 for w in wells if w.assay == assay)
        mix_loc[assay] = Location(labware="reagents", well=cold_wells[i])
        reagents.append(Reagent(name=f"mix:{assay}", role="assay_mix", assay=assay, location=mix_loc[assay],
                                load_ul=_ceil_ul(n_wells * mix_ul * (1 + overage) + tube_dead)))
    control_loc = {}
    for j, c in enumerate(controls):
        n_wells = sum(1 for w in wells if w.role == c)
        control_loc[c] = Location(labware="reagents", well=cold_wells[6 + j])
        reagents.append(Reagent(name=f"control:{c}", role="control_source", location=control_loc[c],
                                load_ul=_ceil_ul(n_wells * template_ul * (1 + overage) + tube_dead)))
    sample_loc = {}
    for k, (s, _g) in enumerate(samples):
        sample_loc[s] = Location(labware=f"samples_{k // 24 + 1}", well=sample_wells[k % 24])
        n_wells = sum(1 for w in wells if w.sample_id == s)
        reagents.append(Reagent(name=f"template:{s}", role="template", sample_id=s, location=sample_loc[s],
                                load_ul=_ceil_ul(n_wells * template_ul * (1 + overage) + rack_dead)))

    # Transfers: each assay mix into its empty wells with one tip, then every template with a fresh tip, mixed.
    mix_cap = float(cfg["pipettes"][tpl_pip]["max_ul"])
    blocks = [Block(label=f"Assay mix {assay}", pipette=pip_name[mix_pip], volume_ul=mix_ul, tip="one_per_block",
                    transfers=[Transfer(source=mix_loc[assay], dest=Location(labware="plate", well=w.well)) for w in wells if w.assay == assay])
              for assay in assays]
    blocks.append(Block(
        label="Templates and controls", pipette=pip_name[tpl_pip], volume_ul=template_ul, tip="new_per_transfer",
        mix_repetitions=int(q["mix_after_template"]["repetitions"]), mix_volume_ul=min(mix_cap, reaction_ul / 2),
        transfers=[Transfer(source=sample_loc[w.sample_id] if w.role == "sample" else control_loc[w.role], dest=Location(labware="plate", well=w.well)) for w in wells],
    ))

    protocol = PlateProtocol(
        id=protocol_id, title=title, plate_format=str(plate_format), plate="plate", labware=labware, pipettes=pipettes,
        temperature=Temperature(slot=TEMPERATURE_SLOT, target_c=float(q["reagent_temperature_c"])),
        reagents=reagents, wells=wells, blocks=blocks,
        requirements=Requirements(target_assays=[target_gene], reference_assay=reference, controls=controls, control_replicates=c_reps,
                                  technical_replicates=reps, reaction_ul=reaction_ul),
        source=source or {},
        notes=[
            f"Sample tubes are slots for each animal's cDNA ({', '.join(groups)}); fill them as listed before the run.",
            f"{reference} is the configured reference gene. Check its stability across the groups before normalising to it.",
            f"Volumes include {overage:.0%} overage plus each tube's dead volume.",
            "Seal, spin down and run the plate on the qPCR instrument by hand; the platform does not control it.",
        ],
    )
    return protocol, {k: v for k, v in layout.items() if k != "wells"}
