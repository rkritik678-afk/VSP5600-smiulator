"""Tests for complete CCI and REST inventory coverage against reconciled inventories."""

import csv
from pathlib import Path
import pytest

from vsp5600.adapters.cci.registry import CciCommandRegistry
from vsp5600.adapters.rest.registry import RestEndpointRegistry


def test_cci_inventory_coverage():
    """Verifies that all 51 documented CCI commands in cci_commands.csv are registered."""
    registry = CciCommandRegistry()
    assert registry.total_count == 51, f"Expected 51 registered CCI commands, found {registry.total_count}"

    csv_path = Path("docs/inventory/cci_commands.csv")
    assert csv_path.exists(), "docs/inventory/cci_commands.csv must exist"

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 51, f"Expected 51 CSV rows in cci_commands.csv, found {len(rows)}"

    for row in rows:
        cmd_id = row["cmd_id"]
        cmd_def = registry.get_command(cmd_id)
        assert cmd_def is not None, f"Command {cmd_id} ({row['command']}) missing from CciCommandRegistry"
        assert cmd_def.feature_id == row["feature_id"]
        assert cmd_def.applicability_class == row["applicability_class"]
        assert cmd_def.status == "IMPLEMENTED"


def test_rest_inventory_coverage():
    """Verifies that all 44 documented REST endpoints in rest_endpoints.csv are registered."""
    registry = RestEndpointRegistry()
    assert registry.total_count == 44, f"Expected 44 registered REST endpoints, found {registry.total_count}"

    csv_path = Path("docs/inventory/rest_endpoints.csv")
    assert csv_path.exists(), "docs/inventory/rest_endpoints.csv must exist"

    with open(csv_path, mode="r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 44, f"Expected 44 CSV rows in rest_endpoints.csv, found {len(rows)}"

    for row in rows:
        ep_id = row["ep_id"]
        ep_def = registry.get_endpoint(ep_id)
        assert ep_def is not None, f"Endpoint {ep_id} ({row['path']}) missing from RestEndpointRegistry"
        assert ep_def.method == row["method"]
        assert ep_def.feature_id == row["feature_id"]
        assert ep_def.status == "IMPLEMENTED"
