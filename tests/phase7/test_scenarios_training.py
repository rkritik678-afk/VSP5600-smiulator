"""Tests for Scenario Registry, Execution, Training Sessions, Scoring, and Diagnostic Evidence."""

import pytest

from vsp5600.domain.scenarios.models import ScenarioState
from vsp5600.domain.training.models import TrainingSessionStatus


def test_scenario_registry_default_scenarios(scenario_registry):
    """Verify all 7 default training scenarios are registered and validated."""
    scenarios = scenario_registry.list_scenarios()
    assert len(scenarios) == 7

    expected_ids = {
        "SCN-HW-001",
        "SCN-CONN-001",
        "SCN-SI-001",
        "SCN-TI-001",
        "SCN-TC-001",
        "SCN-UR-001",
        "SCN-GAD-001",
    }
    registered_ids = {s["scenario_id"] for s in scenarios}
    assert expected_ids.issubset(registered_ids)


def test_scenario_execution_timeline_and_objectives(scenario_engine, fault_engine, txn_engine):
    """Verify scenario timeline triggers fault and evaluates canonical objectives."""
    scn = scenario_engine.initialize("SCN-HW-001", txn_engine.state, fault_engine, txn_engine.clock)
    assert scenario_engine.state == ScenarioState.READY
    assert len(scn.objectives) == 2

    # Start scenario
    scenario_engine.start()
    assert scenario_engine.state == ScenarioState.RUNNING

    # Record diagnosis action
    scenario_engine.record_action("CCI", "raidcom", {"cmd": "get parity_group"})

    # Advance clock to T=10 (timeline event injects fault)
    scenario_engine.advance_time(10)

    # Objective 1: identify degraded PG
    objs = scenario_engine.evaluate_objectives()
    assert objs[0].completed is True

    # Trainee performs recovery action
    active_faults = fault_engine.get_active_faults()
    assert len(active_faults) == 1
    fault_engine.recover_fault(active_faults[0].fault_id)

    # Re-evaluate
    objs = scenario_engine.evaluate_objectives()
    assert objs[1].completed is True
    assert scenario_engine.state == ScenarioState.COMPLETED


def test_training_session_scoring_and_evidence(training_engine, txn_engine, fault_engine):
    """Verify training session lifecycle, evidence logging, and explainable scoring."""
    session = training_engine.create_session("SCN-HW-001", "trainee_alice", txn_engine.state)
    assert session.status == TrainingSessionStatus.READY
    assert session.session_id.startswith("SES-")

    training_engine.start_session(session.session_id)
    assert session.status == TrainingSessionStatus.RUNNING

    # Log diagnostic evidence
    ev = training_engine.collect_evidence(
        session.session_id,
        evidence_type="FAULT",
        resource_id="DRV-00-00",
        data={"symptom": "Parity group degraded"},
    )
    assert ev.evidence_id.startswith("EVD-")
    assert len(session.evidence_collected) == 1

    # Advance time and trigger timeline fault
    training_engine.scenario_engine.advance_time(10)

    # Record compliant action
    training_engine.record_session_action(
        session.session_id,
        interface="CCI",
        operation="raidcom",
        details={"args": "-login"},
    )

    # Recover fault
    active = fault_engine.get_active_faults()
    if active:
        fault_engine.recover_fault(active[0].fault_id)

    # Evaluate score
    score = training_engine.evaluate_session(session.session_id, txn_engine.state)
    assert score.total_score >= 70
    assert score.objective_score > 0
    assert score.action_penalty == 0
    assert len(score.explanation) > 0
    assert session.status == TrainingSessionStatus.COMPLETED


def test_scoring_determinism(training_engine, txn_engine, fault_engine):
    """Verify identical session execution yields deterministic, explainable score."""
    s1 = training_engine.create_session("SCN-CONN-001", "trainee_1", txn_engine.state)
    training_engine.start_session(s1.session_id)
    training_engine.scenario_engine.advance_time(15)

    active = fault_engine.get_active_faults()
    if active:
        fault_engine.recover_fault(active[0].fault_id)

    score1 = training_engine.evaluate_session(s1.session_id, txn_engine.state)

    # Second run with same actions
    s2 = training_engine.create_session("SCN-CONN-001", "trainee_2", txn_engine.state)
    training_engine.start_session(s2.session_id)
    training_engine.scenario_engine.advance_time(15)

    active2 = fault_engine.get_active_faults()
    if active2:
        fault_engine.recover_fault(active2[0].fault_id)

    score2 = training_engine.evaluate_session(s2.session_id, txn_engine.state)

    assert score1.total_score == score2.total_score
    assert score1.objective_score == score2.objective_score
    assert score1.action_penalty == score2.action_penalty
