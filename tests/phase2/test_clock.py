"""Deterministic Simulation Clock & Event Scheduling Tests."""

import pytest
from vsp5600.core.clock import SimulationClock


def test_clock_advance_and_task_execution():
    """Verifies priority queue execution of scheduled simulation tasks."""
    clock = SimulationClock(start_time=1000.0)

    results = []
    clock.schedule(5.0, lambda: results.append("task_5s"))
    clock.schedule(15.0, lambda: results.append("task_15s"))
    clock.schedule(10.0, lambda: results.append("task_10s"))

    # Advance 4s -> nothing fired
    clock.advance(4.0)
    assert clock.current_time == 1004.0
    assert results == []

    # Advance 7s (reaches 1011s) -> task at 5s and 10s should execute in order
    clock.advance(7.0)
    assert clock.current_time == 1011.0
    assert results == ["task_5s", "task_10s"]

    # Advance 10s (reaches 1021s) -> task at 15s executes
    clock.advance(10.0)
    assert clock.current_time == 1021.0
    assert results == ["task_5s", "task_10s", "task_15s"]


def test_clock_task_cancellation():
    """Verifies that cancelled tasks are not executed when due time arrives."""
    clock = SimulationClock(start_time=1000.0)

    results = []
    task_id = clock.schedule(10.0, lambda: results.append("should_not_run"))

    # Cancel task
    assert clock.cancel(task_id) is True

    # Advance past due time
    clock.advance(20.0)
    assert results == []


def test_clock_negative_advance_rejection():
    """Verifies that backwards clock advance is rejected."""
    clock = SimulationClock(start_time=1000.0)
    with pytest.raises(ValueError):
        clock.advance(-5.0)
