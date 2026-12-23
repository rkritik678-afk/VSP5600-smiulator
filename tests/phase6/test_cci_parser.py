"""Tests for CCI CLI command parser, normalizer, and dispatcher."""

import pytest
from vsp5600.adapters.cci.errors import CciErrorCode


def test_cci_paircreate_si_lifecycle(cci_adapter, clock, txn_engine):
    mapping = {"GRP01:DEV01": (0x0001, 0x0002)}
    code, out, err = cci_adapter.execute_command("paircreate -g GRP01 -d DEV01 -m 0 -c 3", mapping)
    assert code == 0
    assert "1:0" in txn_engine.state.replication.shadowimage_pairs
    pair = txn_engine.state.replication.shadowimage_pairs["1:0"]
    assert pair.pair_status.value == "COPY"

    # Advance clock to complete sync
    clock.advance(400.0)
    assert pair.pair_status.value == "PAIR"

    # Split pair
    code, out, err = cci_adapter.execute_command("pairsplit -g GRP01 -d DEV01 -m 0", mapping)
    assert code == 0
    assert pair.pair_status.value == "PSUS"

    # Resync pair
    code, out, err = cci_adapter.execute_command("pairresync -g GRP01 -d DEV01 -m 0", mapping)
    assert code == 0
    assert pair.pair_status.value in ["COPY", "COPY(RS)"]


def test_cci_pairdisplay_output(cci_adapter, txn_engine):
    mapping = {"GRP01:DEV01": (0x0001, 0x0002)}
    cci_adapter.execute_command("paircreate -g GRP01 -d DEV01 -m 0", mapping)
    code, out, err = cci_adapter.execute_command("pairdisplay -g GRP01 -fc", mapping)
    assert code == 0
    assert "GRP01" in out
    assert "DEV01" in out
    assert "COPY" in out


def test_cci_raidcom_journal_operations(cci_adapter, txn_engine):
    code, out, err = cci_adapter.execute_command("raidcom add journal -journal_id 5 -ldev_id 0x0001")
    assert code == 0
    assert 5 in txn_engine.state.replication.ur_journals

    code, out, err = cci_adapter.execute_command("raidcom modify journal -journal_id 5 -inflow_control y -data_overflow_watch 120")
    assert code == 0
    j = txn_engine.state.replication.ur_journals[5]
    assert j.inflow_control is True
    assert j.data_overflow_watch == 120

    code, out, err = cci_adapter.execute_command("raidcom delete journal -journal_id 5")
    assert code == 0
    assert 5 not in txn_engine.state.replication.ur_journals


def test_cci_invalid_command_rejection(cci_adapter):
    code, out, err = cci_adapter.execute_command("invalid_vsp_command -foo bar")
    assert code == CciErrorCode.EX_INVCMD
    assert "Unknown or invalid command" in err
