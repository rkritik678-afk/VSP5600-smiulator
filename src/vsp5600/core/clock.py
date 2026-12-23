"""Deterministic Simulation Clock and Event Scheduler.

Eliminates wall-clock sleep and enables bit-accurate time-travel,
reproducible replay, and deterministic replication progress progression.
"""

from dataclasses import dataclass, field
import heapq
from typing import Any, Callable, Dict, List, Optional
import uuid


@dataclass(order=True)
class ScheduledTask:
    """A scheduled task in the simulation event queue."""
    due_time: float
    task_id: str = field(compare=False)
    description: str = field(compare=False)
    callback: Callable[[], Any] = field(compare=False)
    created_at: float = field(compare=False)
    metadata: Dict[str, Any] = field(default_factory=dict, compare=False)
    is_cancelled: bool = field(default=False, compare=False)


@dataclass
class SimulationClock:
    """Authoritative deterministic clock for the VSP 5600 simulation engine."""
    start_time: float = 1700000000.0  # Unix timestamp epoch (fixed deterministic baseline)
    _current_time: float = field(init=False)
    _task_queue: List[ScheduledTask] = field(default_factory=list, init=False)
    _task_registry: Dict[str, ScheduledTask] = field(default_factory=dict, init=False)
    _step_count: int = field(default=0, init=False)

    def __post_init__(self):
        self._current_time = self.start_time

    @property
    def current_time(self) -> float:
        """Returns the current deterministic simulation timestamp in seconds."""
        return self._current_time

    def now(self) -> float:
        """Returns the current deterministic simulation timestamp in seconds (method form)."""
        return self._current_time

    @property
    def step_count(self) -> int:
        """Returns the number of clock advance steps executed."""
        return self._step_count


    def advance(self, delta_seconds: float) -> List[Any]:
        """Advances simulation time deterministically and executes all tasks due in interval.
        
        Args:
            delta_seconds: Non-negative seconds to advance the clock.
            
        Returns:
            List of execution results from executed callbacks.
            
        Raises:
            ValueError: If delta_seconds is negative.
        """
        if delta_seconds < 0:
            raise ValueError(f"Cannot advance clock backwards: {delta_seconds}s")

        target_time = self._current_time + delta_seconds
        executed_results = []

        while self._task_queue and self._task_queue[0].due_time <= target_time:
            task = heapq.heappop(self._task_queue)
            if task.is_cancelled:
                self._task_registry.pop(task.task_id, None)
                continue

            # Advance clock exactly to task execution time
            self._current_time = task.due_time
            self._task_registry.pop(task.task_id, None)

            try:
                result = task.callback()
                if result is not None:
                    executed_results.append(result)
            except Exception as e:
                # Task execution errors should be captured
                executed_results.append({"task_id": task.task_id, "error": str(e)})

        # Settle clock at target timestamp
        self._current_time = target_time
        self._step_count += 1
        return executed_results

    def schedule(
        self,
        delay_seconds: float,
        callback: Callable[[], Any],
        description: str = "",
        metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """Schedules a callback to execute after delay_seconds of simulation time.
        
        Args:
            delay_seconds: Seconds from current simulation time.
            callback: Callable to execute.
            description: Human-readable task description.
            metadata: Optional metadata dictionary.
            
        Returns:
            Unique task_id string.
        """
        if delay_seconds < 0:
            raise ValueError(f"Task delay must be non-negative: {delay_seconds}s")

        task_id = str(uuid.uuid4())
        due_time = self._current_time + delay_seconds
        task = ScheduledTask(
            due_time=due_time,
            task_id=task_id,
            description=description,
            callback=callback,
            created_at=self._current_time,
            metadata=metadata or {}
        )
        heapq.heappush(self._task_queue, task)
        self._task_registry[task_id] = task
        return task_id

    def cancel(self, task_id: str) -> bool:
        """Cancels a scheduled task if pending."""
        if task_id in self._task_registry:
            task = self._task_registry[task_id]
            task.is_cancelled = True
            del self._task_registry[task_id]
            return True
        return False

    def reset(self, start_time: Optional[float] = None) -> None:
        """Resets the clock and clears all pending tasks."""
        self._current_time = start_time if start_time is not None else self.start_time
        self._task_queue.clear()
        self._task_registry.clear()
        self._step_count = 0
