"""Canonical Event Generation & Audit Journal Verification Tests."""

from vsp5600.domain.replication.shadowimage import SiSplitMode


def test_canonical_event_and_audit_generation(phase2_env):
    """Verifies that mutations generate canonical events and audit journal records."""
    txn = phase2_env["txn_engine"]
    state = phase2_env["state"]
    clock = phase2_env["clock"]

    # Initial events and audit
    assert len(state.events) == 0
    assert len(state.audit_journal) == 0

    # Execute paircreate
    pair = txn.execute_si_paircreate(
        pvol_id=0x0001,
        svol_id=0x0002,
        mu_number=0,
        caller_interface="CCI",
        session_id="test_session"
    )

    # Verify event
    assert len(state.events) == 1
    event = state.events[0]
    assert event["event_type"] == "SI_PAIR_CREATED"
    assert event["pair_id"] == pair.pair_id
    assert event["timestamp"] == clock.current_time
    assert "event_id" in event

    # Verify audit journal
    assert len(state.audit_journal) == 1
    audit = state.audit_journal[0]
    assert audit["command"] == "paircreate"
    assert audit["caller"] == "CCI"
    assert audit["pair_id"] == pair.pair_id
    assert audit["timestamp"] == clock.current_time
    assert "tx_id" in audit
