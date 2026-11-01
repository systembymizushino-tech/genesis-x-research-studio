"""Plate protocols and the interlocks that block them.

A protocol is a deck (labware in slots, pipettes with tip racks, an optional temperature module), the
reagents loaded into source wells, the plate's well assignments and an ordered list of transfer blocks.
``check_protocol`` runs every interlock and returns each check with its result; any failure blocks the
protocol. Nothing here moves liquid: the checks work on the plan, and ``export.dry_run`` replays the
exported text on a simulated robot.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from modules.domain_22_lab_automation.config import settings

ROWS = "ABCDEFGHIJKLMNOP"
IDENT = r"^[a-z][a-z0-9_]{0,30}$"
TOLERANCE_UL = 1e-6


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Labware(_Model):
    name: str = Field(pattern=IDENT, description="Identifier used in the protocol and the exported script.")
    load_name: str
    slot: int | None = Field(default=None, description="Deck slot; None when the labware sits on the temperature module.")
    on_module: bool = False
    label: str


class Pipette(_Model):
    name: str = Field(pattern=IDENT)
    model: str
    mount: Literal["left", "right"]
    tip_racks: list[str] = Field(min_length=1)


class Temperature(_Model):
    module: str = "temperature module gen2"
    slot: int
    target_c: float


class Location(_Model):
    labware: str
    well: str = Field(pattern=r"^[A-P][0-9]{1,2}$")


class Reagent(_Model):
    name: str
    role: Literal["assay_mix", "template", "control_source"]
    location: Location
    load_ul: float = Field(gt=0, description="Volume a person loads into the source well before the run.")
    assay: str | None = None
    sample_id: str | None = None


class Transfer(_Model):
    source: Location
    dest: Location


class Block(_Model):
    label: str
    pipette: str
    volume_ul: float = Field(gt=0)
    tip: Literal["one_per_block", "new_per_transfer"]
    transfers: list[Transfer] = Field(min_length=1)
    mix_repetitions: int = Field(default=0, ge=0, le=20)
    mix_volume_ul: float | None = Field(default=None, gt=0)


class WellAssignment(_Model):
    well: str = Field(pattern=r"^[A-P][0-9]{1,2}$")
    role: Literal["sample", "ntc", "no_rt", "positive"]
    assay: str
    sample_id: str | None = None
    group: str | None = None
    replicate: int = Field(ge=1)


class Requirements(_Model):
    target_assays: list[str] = Field(min_length=1)
    reference_assay: str
    controls: list[str] = Field(min_length=1)
    control_replicates: int = Field(ge=1)
    technical_replicates: int = Field(ge=1)
    reaction_ul: float = Field(gt=0)


class PlateProtocol(_Model):
    id: str
    title: str
    kind: Literal["qpcr_plate"] = "qpcr_plate"
    plate_format: Literal["96", "384"]
    plate: str
    labware: list[Labware]
    pipettes: list[Pipette]
    temperature: Temperature | None = None
    reagents: list[Reagent]
    wells: list[WellAssignment]
    blocks: list[Block]
    requirements: Requirements
    source: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)

    def fingerprint(self) -> str:
        """SHA-256 of the canonical protocol: an approval covers exactly this content."""
        return hashlib.sha256(json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def well_names(rows: int, columns: int) -> list[str]:
    return [f"{ROWS[r]}{c}" for r in range(rows) for c in range(1, columns + 1)]


def _well_ok(well: str, spec: dict[str, Any]) -> bool:
    m = re.fullmatch(r"([A-P])([0-9]{1,2})", well)
    return bool(m) and ROWS.index(m.group(1)) < spec["rows"] and 1 <= int(m.group(2)) <= spec["columns"]


def _check(checks: list[dict[str, Any]], cid: str, label: str, problems: list[str], *, detail: str = "") -> None:
    checks.append({"id": cid, "label": label, "passed": not problems, "blocking": True, "problems": problems[:20],
                   "n_problems": len(problems), "detail": detail})


def plan_volumes(p: PlateProtocol) -> dict[str, Any]:
    """Replay the blocks on paper: volumes per well, tips per pipette and tip-reuse problems."""
    volume: dict[tuple[str, str], float] = defaultdict(float)
    for r in p.reagents:
        volume[(r.location.labware, r.location.well)] += r.load_ul
    loaded = dict(volume)
    received: dict[tuple[str, str], list[str]] = defaultdict(list)
    tips: Counter[str] = Counter()
    reuse_problems: list[str] = []
    reagent_at = {(r.location.labware, r.location.well): r.name for r in p.reagents}
    for b in p.blocks:
        if b.tip == "one_per_block":
            tips[b.pipette] += 1
            sources = {(t.source.labware, t.source.well) for t in b.transfers}
            if len(sources) != 1:
                reuse_problems.append(f"'{b.label}' reuses one tip across {len(sources)} different sources")
        else:
            tips[b.pipette] += len(b.transfers)
        for t in b.transfers:
            src, dst = (t.source.labware, t.source.well), (t.dest.labware, t.dest.well)
            if b.tip == "one_per_block" and volume[dst] > TOLERANCE_UL:
                reuse_problems.append(f"'{b.label}' would touch liquid already in {dst[0]} {dst[1]} with a reused tip")
            volume[src] -= b.volume_ul
            volume[dst] += b.volume_ul
            received[dst].append(reagent_at.get(src, f"{src[0]} {src[1]}"))
    return {"volume": dict(volume), "loaded": loaded, "received": dict(received), "tips": dict(tips), "reuse_problems": reuse_problems}


def check_protocol(p: PlateProtocol, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run every interlock. Any failed check blocks the protocol."""
    cfg = cfg or settings()
    checks: list[dict[str, Any]] = []
    labware_cfg, pipette_cfg = cfg["labware"], cfg["pipettes"]
    lw = {x.name: x for x in p.labware}

    # Deck: known labware, valid and unique slots, module-only labware on the module.
    problems = []
    slots = [x.slot for x in p.labware if not x.on_module] + ([p.temperature.slot] if p.temperature else [])
    for x in p.labware:
        if x.load_name not in labware_cfg:
            problems.append(f"{x.name}: unknown labware '{x.load_name}'")
        if x.on_module and p.temperature is None:
            problems.append(f"{x.name}: placed on a temperature module that is not on the deck")
        if not x.on_module and (x.slot is None or x.slot not in cfg["deck_slots"]):
            problems.append(f"{x.name}: slot {x.slot} is not a usable deck slot")
        if labware_cfg.get(x.load_name, {}).get("module_only") and not x.on_module:
            problems.append(f"{x.name}: '{x.load_name}' must sit on the temperature module")
    for slot, n in Counter(slots).items():
        if n > 1:
            problems.append(f"slot {slot} holds {n} items")
    if len(lw) != len(p.labware):
        problems.append("two labware items share a name")
    if sum(1 for x in p.labware if x.on_module) > 1:
        problems.append("more than one labware item on the temperature module")
    if p.plate not in lw or labware_cfg.get(lw[p.plate].load_name, {}).get("kind") != "plate":
        problems.append(f"the destination '{p.plate}' is not a plate on the deck")
    _check(checks, "deck", "Deck layout: known labware, one item per slot", problems)

    # Pipettes and tip racks.
    problems = []
    for pip in p.pipettes:
        if pip.model not in pipette_cfg:
            problems.append(f"{pip.name}: unknown pipette '{pip.model}'")
            continue
        for rack in pip.tip_racks:
            if rack not in lw:
                problems.append(f"{pip.name}: tip rack '{rack}' is not on the deck")
            elif lw[rack].load_name != pipette_cfg[pip.model]["tip_rack"]:
                problems.append(f"{pip.name}: '{lw[rack].load_name}' tips do not fit {pip.model}")
    for mount, n in Counter(pip.mount for pip in p.pipettes).items():
        if n > 1:
            problems.append(f"{n} pipettes on the {mount} mount")
    _check(checks, "pipettes", "Pipettes mounted with matching tip racks", problems)

    # Temperature.
    problems = []
    if p.temperature:
        mod = cfg["modules"].get(p.temperature.module)
        if mod is None:
            problems.append(f"unknown module '{p.temperature.module}'")
        elif not mod["min_c"] <= p.temperature.target_c <= mod["max_c"]:
            problems.append(f"target {p.temperature.target_c} °C is outside {mod['min_c']}–{mod['max_c']} °C")
    _check(checks, "temperature", "Temperature within the module's range", problems,
           detail=f"{p.temperature.target_c:g} °C" if p.temperature else "no temperature control")

    # Wells exist on their labware.
    problems = []
    locations = [r.location for r in p.reagents] + [t.source for b in p.blocks for t in b.transfers] + [t.dest for b in p.blocks for t in b.transfers]
    locations += [Location(labware=p.plate, well=w.well) for w in p.wells]
    for loc in locations:
        if loc.labware not in lw:
            problems.append(f"{loc.labware}: not on the deck")
        elif not _well_ok(loc.well, labware_cfg.get(lw[loc.labware].load_name, {"rows": 0, "columns": 0})):
            problems.append(f"{loc.labware} has no well {loc.well}")
    _check(checks, "wells", "Every well exists on its labware", sorted(set(problems)))

    # Volumes within the pipette's range (transfers and mixing).
    problems = []
    pips = {pip.name: pip for pip in p.pipettes}
    for b in p.blocks:
        pip = pips.get(b.pipette)
        if pip is None or pip.model not in pipette_cfg:
            problems.append(f"'{b.label}': pipette '{b.pipette}' is not mounted")
            continue
        lo, hi = pipette_cfg[pip.model]["min_ul"], pipette_cfg[pip.model]["max_ul"]
        if not lo <= b.volume_ul <= hi:
            problems.append(f"'{b.label}': {b.volume_ul:g} µL is outside {pip.model}'s {lo}–{hi} µL")
        if b.mix_repetitions and (b.mix_volume_ul is None or not lo <= b.mix_volume_ul <= hi):
            problems.append(f"'{b.label}': mix volume {b.mix_volume_ul} µL is outside {lo}–{hi} µL")
    _check(checks, "pipette_volumes", "Every transfer and mix within the pipette's volume range", problems)

    plan = plan_volumes(p)

    # Tips: enough tips, and a reused tip never touches liquid.
    problems = list(plan["reuse_problems"])
    for name, needed in plan["tips"].items():
        pip = pips.get(name)
        if pip is None:
            continue
        available = sum(labware_cfg.get(lw[r].load_name, {}).get("rows", 0) * labware_cfg.get(lw[r].load_name, {}).get("columns", 0)
                        for r in pip.tip_racks if r in lw)
        if needed > available:
            problems.append(f"{name} needs {needed} tips; its racks hold {available}")
    _check(checks, "tips", "Enough tips, and a reused tip only dispenses into empty wells", problems,
           detail=", ".join(f"{k}: {v} tips" for k, v in sorted(plan["tips"].items())))

    # Well capacity and source volumes (including dead volume).
    problems = []
    for (name, well), vol in plan["volume"].items():
        spec = labware_cfg.get(lw[name].load_name, {}) if name in lw else {}
        cap = spec.get("max_volume_ul")
        if cap is not None and max(vol, plan["loaded"].get((name, well), 0.0)) > cap + TOLERANCE_UL:
            problems.append(f"{name} {well}: {max(vol, plan['loaded'].get((name, well), 0.0)):g} µL exceeds its {cap:g} µL capacity")
        if (name, well) in plan["loaded"]:
            dead = spec.get("dead_volume_ul", 0)
            if vol < dead - TOLERANCE_UL:
                problems.append(f"{name} {well}: {plan['loaded'][(name, well)]:g} µL loaded leaves {vol:g} µL, below the {dead:g} µL dead volume")
    _check(checks, "volumes", "No well overfilled, and every source keeps its dead volume", problems)

    # Controls, reference gene and replicates.
    req = p.requirements
    by_assay_role: Counter[tuple[str, str]] = Counter((w.assay, w.role) for w in p.wells)
    problems = []
    for assay in [*req.target_assays, req.reference_assay]:
        for control in req.controls:
            n = by_assay_role[(assay, control)]
            if n < req.control_replicates:
                problems.append(f"{assay}: {n} {control} wells, {req.control_replicates} required")
    _check(checks, "controls", "Every assay has its positive, negative (no-RT) and no-template controls", problems,
           detail=f"{len(req.controls)} control types × {req.control_replicates} replicates per assay")

    problems = []
    per_sample: dict[str, set[str]] = defaultdict(set)
    reps: Counter[tuple[str, str]] = Counter()
    for w in p.wells:
        if w.role == "sample":
            per_sample[str(w.sample_id)].add(w.assay)
            reps[(str(w.sample_id), w.assay)] += 1
    for sample, assays in sorted(per_sample.items()):
        if req.reference_assay not in assays:
            problems.append(f"{sample}: no {req.reference_assay} reference-gene wells")
        for assay in req.target_assays:
            if assay not in assays:
                problems.append(f"{sample}: no {assay} wells")
    _check(checks, "reference_gene", f"Every sample is measured with the reference gene ({req.reference_assay})", problems)
    problems = [f"{s} {a}: {n} technical replicates, {req.technical_replicates} required" for (s, a), n in sorted(reps.items()) if n < req.technical_replicates]
    _check(checks, "replicates", "Technical replicates per sample and assay", problems, detail=f"{req.technical_replicates} per sample and assay")

    # Every assigned well gets exactly its assay mix and its template; nothing else is dispensed.
    problems = []
    expected_template = {"ntc": "control:ntc", "no_rt": "control:no_rt", "positive": "control:positive"}
    reagents = {r.name: r for r in p.reagents}
    assigned = {w.well: w for w in p.wells}
    if len(assigned) != len(p.wells):
        problems.append("a well is assigned twice")
    for (name, well), got in plan["received"].items():
        if name != p.plate:
            problems.append(f"{name} {well}: receives liquid but is not the plate")
            continue
        w = assigned.get(well)
        if w is None:
            problems.append(f"{well}: receives liquid but has no assignment")
            continue
        want = sorted([f"mix:{w.assay}", f"template:{w.sample_id}" if w.role == "sample" else expected_template[w.role]])
        if sorted(got) != want:
            problems.append(f"{well}: receives {sorted(got)}, expected {want}")
    for well in assigned:
        if (p.plate, well) not in plan["received"]:
            problems.append(f"{well}: assigned but receives nothing")
        elif abs(plan["volume"][(p.plate, well)] - req.reaction_ul) > TOLERANCE_UL:
            problems.append(f"{well}: ends at {plan['volume'][(p.plate, well)]:g} µL, not the {req.reaction_ul:g} µL reaction")
    unknown = sorted({g for got in plan["received"].values() for g in got if g not in reagents})
    if unknown:
        problems.append(f"liquid from unregistered sources: {unknown[:5]}")
    _check(checks, "plate_map", "Each well receives exactly its assay mix and template", problems,
           detail=f"{len(p.wells)} wells at {req.reaction_ul:g} µL")

    passed = all(c["passed"] for c in checks)
    return {"passed": passed, "status": "passed" if passed else "blocked", "checks": checks,
            "n_failed": sum(1 for c in checks if not c["passed"]), "tips": plan["tips"]}
