import pytest

from genesis_x_core.contracts import EvidenceMaturity as M
from genesis_x_core.contracts import EvidenceRelation as R
from genesis_x_core.contracts import EvidenceType as T
from genesis_x_core.errors import PermissionDeniedError, ValidationFailedError
from genesis_x_core.storage.db import session_scope
from genesis_x_knowledge_graph import claim_graph as kg
from genesis_x_evidence import service
from genesis_x_evidence.maturity import LinkedEvidence, assess
from tests.support import ALICE, BOB, DAVE


def test_maturity_rules_are_cumulative():
    assert assess([]).max_supported == M.E0
    one = [LinkedEvidence(T.MODEL_OUTPUT, R.SUPPORTS, "lab1")]
    assert assess(one).max_supported == M.E1
    two_same_group = one + [LinkedEvidence(T.ANALYSIS, R.SUPPORTS, "lab1")]
    assert assess(two_same_group).max_supported == M.E1, "same independence group is not corroboration"
    independent = one + [LinkedEvidence(T.PUBLICATION, R.SUPPORTS, "lab2")]
    assert assess(independent).max_supported == M.E2
    experimental = independent + [LinkedEvidence(T.EXPERIMENTAL_OBSERVATION, R.SUPPORTS, "lab3")]
    assert assess(experimental).max_supported == M.E3
    replicated = experimental + [LinkedEvidence(T.EXPERIMENTAL_OBSERVATION, R.SUPPORTS, "lab4")]
    assert assess(replicated).max_supported == M.E4
    clinical = replicated + [LinkedEvidence(T.CLINICAL, R.SUPPORTS, "trial1")]
    assert assess(clinical).max_supported == M.E4
    assert assess(clinical, translational_review_approved=True).max_supported == M.E5


def test_experimental_evidence_without_corroboration_stops_at_e1():
    only_experiment = [LinkedEvidence(T.EXPERIMENTAL_OBSERVATION, R.SUPPORTS, "lab1")]
    result = assess(only_experiment)
    assert result.max_supported == M.E1 and result.unmet_for_next[0].startswith("E2")


def test_contradictions_are_reported():
    ev = [LinkedEvidence(T.ANALYSIS, R.SUPPORTS, "a"), LinkedEvidence(T.ANALYSIS, R.CONTRADICTS, "b")]
    assert any("contradict" in w for w in assess(ev).warnings)


def _claim_with_sources(s, groups):
    claim = service.create_claim(s, ALICE, {"statement": "Gene X expression rises with age in hepatocytes.", "claim_type": "association"})
    for g in groups:
        src = service.add_source(s, ALICE, {"source_type": "analysis", "citation": f"analysis {g}", "independence_group": g})
        service.link_evidence(s, ALICE, claim.id, {"source_id": src.id, "relation": "supports"})
    return claim


def test_promotion_never_exceeds_evidence_and_respects_roles(factory):
    with session_scope(factory) as s:
        claim = _claim_with_sources(s, ["d1"])
        with pytest.raises(PermissionDeniedError, match="agents"):
            service.promote(s, DAVE, claim.id, "E1", "agent wants to promote")
        with pytest.raises(ValidationFailedError, match="at most E1"):
            service.promote(s, BOB, claim.id, "E2", "trying to over-promote")
        assert service.promote(s, ALICE, claim.id, "E1", "single analysis supports it").maturity == "E1"
    with session_scope(factory) as s:
        claim2 = _claim_with_sources(s, ["d1", "d2"])
        with pytest.raises(PermissionDeniedError, match="reviewer"):
            service.promote(s, ALICE, claim2.id, "E2", "two independent analyses")
        assert service.promote(s, BOB, claim2.id, "E2", "two independent analyses agree").maturity == "E2"


def test_claims_cannot_start_as_experimentally_validated(factory):
    with session_scope(factory) as s, pytest.raises(ValidationFailedError):
        service.create_claim(s, ALICE, {"statement": "X is validated by assertion alone", "claim_type": "experimentally_validated"})


def test_mechanistic_edges_need_claims_and_inherit_live_status(factory):
    with session_scope(factory) as s:
        with pytest.raises(ValidationFailedError, match="must cite a claim"):
            kg.add_edge(s, ALICE, {"subject_type": "compound", "subject_id": "c1", "predicate": "binds", "object_type": "protein", "object_id": "P1"})
        claim = service.create_claim(s, DAVE, {"statement": "Compound c1 is predicted to bind protein P1.", "claim_type": "prediction"})
        edge = kg.add_edge(s, DAVE, {"subject_type": "compound", "subject_id": "c1", "predicate": "binds", "object_type": "protein", "object_id": "P1", "claim_id": claim.id})
        assert kg.current_status(s, edge) == "prediction@E0"
        ref = kg.add_edge(s, ALICE, {"subject_type": "gene", "subject_id": "Alb", "predicate": "expressed_in", "object_type": "cell_type", "object_id": "hepatocyte"})
        assert ref.edge_status == "reference_annotation"
        assert len(kg.neighbors(s, "protein", "P1")) == 1
        assert kg.neighbors(s, "protein", "P1", min_maturity="E1") == []
