"""Asynchronous Job Management Service for VSP 5600 REST API.

Provides deterministic job IDs, lifecycle tracking (Queued -> Running -> Completed/Failed),
affected resource linking, error reporting, and simulation clock integration.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional


class JobStatus(str, Enum):
    QUEUED = "Queued"
    RUNNING = "Running"
    COMPLETED = "Completed"
    FAILED = "Failed"


@dataclass
class JobRecord:
    """Asynchronous job representation matching MK-26VSP1B027-04 schema."""
    job_id: int
    status: JobStatus = JobStatus.COMPLETED
    created_at: float = 0.0
    completed_at: Optional[float] = None
    affected_resources: List[str] = field(default_factory=list)
    error: Optional[Dict[str, Any]] = None
    operation_name: str = ""
    result_data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        d: Dict[str, Any] = {
            "jobId": self.job_id,
            "status": self.status.value,
            "affectedResources": self.affected_resources,
        }
        if self.error:
            d["error"] = self.error
        if self.result_data:
            d["result"] = self.result_data
        return d


class JobService:
    """Deterministic Asynchronous Job Manager."""

    def __init__(self):
        self._jobs: Dict[int, JobRecord] = {}
        self._job_counter: int = 1000

    def create_job(
        self,
        operation_name: str,
        current_time: float,
        affected_resources: Optional[List[str]] = None,
        status: JobStatus = JobStatus.COMPLETED,
        error: Optional[Dict[str, Any]] = None,
        result_data: Optional[Dict[str, Any]] = None
    ) -> JobRecord:
        """Creates and tracks a new job record with deterministic ID."""
        self._job_counter += 1
        job_id = self._job_counter
        job = JobRecord(
            job_id=job_id,
            status=status,
            created_at=current_time,
            completed_at=current_time if status in [JobStatus.COMPLETED, JobStatus.FAILED] else None,
            affected_resources=affected_resources or [],
            error=error,
            operation_name=operation_name,
            result_data=result_data
        )
        self._jobs[job_id] = job
        return job

    def get_job(self, job_id: int) -> Optional[JobRecord]:
        """Retrieves a job record by ID."""
        return self._jobs.get(job_id)

    def list_jobs(self) -> List[JobRecord]:
        """Lists all registered jobs."""
        return list(self._jobs.values())
