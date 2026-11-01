"""Data schemas for Quantum Advantage Verification Suite results. Energies in Hartree."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict

from genesis_x_core.result_schema import ResultSchema


class Verdict(BaseModel):
    model_config = ConfigDict(extra="allow")
    status: str  # "no_advantage" for every benchmark so far: each has an exact classical answer
    summary: str
    reasons: str


class Benchmark(BaseModel):
    model_config = ConfigDict(extra="allow")
    molecule: str
    bond_length: float
    basis: str
    qubits: int
    sector_dimension: int
    classical: dict[str, Any]
    errors_vs_fci: dict[str, float]
    vqe: dict[str, Any]
    verdict: Verdict


class QuantumReport(ResultSchema):
    """``quantum-report.json`` from ``quantum.advantage_verification``."""
    status: str
    chemical_accuracy_hartree: float
    benchmarks: list[Benchmark]
    curves: list[dict[str, Any]]
    summary: dict[str, Any]
    limitations: list[str]


RESULT_SCHEMAS = {"quantum_advantage_report": QuantumReport}
