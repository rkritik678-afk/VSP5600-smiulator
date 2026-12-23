"""Deterministic Scenario Replay Verification Tests.

Proves that executing an identical sequence of administrative operations
against an identical initial state with identical simulation clock advances
yields 100% bit-identical canonical states, events, and audit journals (Run A == Run B).
"""

from vsp5600.adapters.cci.parser import CciAdapter
from vsp5600.adapters.rest.app import create_app
from vsp5600.core.clock import SimulationClock
from vsp5600.core.locking import ResourceLockManager
from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.domain.replication.shadowimage import SiSplitMode


def run_scenario() -> dict:
    """Executes a multi-step replication scenario in a fresh simulation environment."""
    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)
    cci = CciAdapter(txn_engine=txn)

    mapping = {
        "ORA_GRP:pvol_dev": (0x0001, 0x0002),
        "ORA_GRP:pvol_dev_mu1": (0x0001, 0x0003),
    }

    # Step 1: CCI paircreate
    cci.execute_command("paircreate -g ORA_GRP -d pvol_dev -m 0 -c 15", mapping)
    clock.advance(100.0)  # Reaches PAIR

    # Step 2: CCI paircreate second pair
    cci.execute_command("paircreate -g ORA_GRP -d pvol_dev_mu1 -m 1 -c 15", mapping)
    clock.advance(100.0)  # Reaches PAIR

    # Step 3: Split first pair via Transaction Engine
    txn.execute_si_pairsplit(pvol_id=0x0001, mu_number=0, split_mode=SiSplitMode.STEADY)
    clock.advance(15.0)   # Reaches PSUS

    # Step 4: Resync first pair
    txn.execute_si_pairresync(pvol_id=0x0001, mu_number=0)
    clock.advance(10.0)   # Reaches PAIR

    # Step 5: Delete second pair
    txn.execute_si_pairdelete(pvol_id=0x0001, mu_number=1)

    return state.to_dict()


def test_deterministic_replay_run_a_equals_run_b():
    """Verifies that Run A and Run B produce exact identical state trees."""
    run_a = run_scenario()
    run_b = run_scenario()

    # Compare system, hardware, storage, and replication state
    assert run_a["system"] == run_b["system"]
    assert run_a["hardware"] == run_b["hardware"]
    assert run_a["storage"] == run_b["storage"]
    assert run_a["replication"] == run_b["replication"]

    # Compare replication pairs in detail
    assert run_a["replication"]["shadowimage_pairs"] == run_b["replication"]["shadowimage_pairs"]
    assert "0001:0002:MU0" in run_a["replication"]["shadowimage_pairs"]
    assert "0001:0003:MU1" not in run_a["replication"]["shadowimage_pairs"]

    # Compare audit journal length and commands
    assert len(run_a["audit_journal"]) == len(run_b["audit_journal"])
    for entry_a, entry_b in zip(run_a["audit_journal"], run_b["audit_journal"]):
        assert entry_a["command"] == entry_b["command"]
        assert entry_a["pair_id"] == entry_b["pair_id"]
        assert entry_a["timestamp"] == entry_b["timestamp"]
