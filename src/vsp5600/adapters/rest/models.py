"""Pydantic Request and Response Models for VSP 5600 Detailed REST API.

Matching schema specifications from MK-26VSP1B027-04.
"""

from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


# -----------------------------------------------------------------------------
# Authentication / Session Schemas
# -----------------------------------------------------------------------------

class SessionAuthRequest(BaseModel):
    userId: Optional[str] = None
    password: Optional[str] = None


class SessionAuthResponse(BaseModel):
    sessionId: int
    token: str


# -----------------------------------------------------------------------------
# ShadowImage (Local Copy) Schemas
# -----------------------------------------------------------------------------

class CreateLocalCopyPairRequest(BaseModel):
    pvolLdevId: int = Field(..., description="Primary volume LDEV ID")
    svolLdevId: int = Field(..., description="Secondary volume LDEV ID")
    muNumber: int = Field(0, description="Mirror Unit number (0..2 for L1)")
    copyPace: Union[int, str] = Field(3, description="Copy pace (1..15 or 'slow' | 'medium' | 'fast')")
    splitImmediately: bool = Field(False, description="Split immediately on creation")
    splitType: Optional[str] = Field("steady", description="Split type: steady or quick")
    consistencyGroupId: Optional[int] = Field(None, description="Consistency group ID (0..127)")


class LocalCopyPairResponse(BaseModel):
    localCopyPairId: str
    pvolLdevId: int
    svolLdevId: int
    muNumber: int
    status: str
    copyOperation: str
    syncRate: int
    consistencyGroupId: Optional[int] = None


class CreateLocalCopyGroupRequest(BaseModel):
    copyGroupName: str
    consistencyGroupId: int


class LocalCopyGroupResponse(BaseModel):
    copyGroupId: str
    copyGroupName: str
    consistencyGroupId: int
    pairCount: int = 0


# -----------------------------------------------------------------------------
# Thin Image (Snapshot) Schemas
# -----------------------------------------------------------------------------

class CreateSnapshotRequest(BaseModel):
    pvolLdevId: int = Field(..., description="Primary volume LDEV ID")
    svolLdevId: Optional[int] = Field(None, description="Secondary volume V-VOL LDEV ID")
    poolId: int = Field(..., description="Snapshot/DP Pool ID")
    snapshotId: int = Field(0, description="Snapshot ID (0..1023)")
    snapshotGroupName: Optional[str] = Field(None, description="Snapshot group name")
    autoSplit: bool = Field(False, description="Auto split snapshot")


class SnapshotResponse(BaseModel):
    snapshotId: int
    pvolLdevId: int
    svolLdevId: Optional[int] = None
    poolId: int
    status: str
    snapshotGroupName: Optional[str] = None
    muNumber: int = 0
    pairType: str = "SNAPSHOT"
    concordanceRate: int = 100


class AssignSvolRequest(BaseModel):
    svolLdevId: int


# -----------------------------------------------------------------------------
# Remote Mirror Copy Pairs (TrueCopy, Universal Replicator, GAD) Schemas
# -----------------------------------------------------------------------------

class CreateRemoteMirrorCopyPairRequest(BaseModel):
    copyType: str = Field(..., description="TC, UR, or GAD")
    pvolLdevId: int = Field(..., description="Primary volume local LDEV ID")
    remoteStorageDeviceId: str = Field(..., description="Remote array storage device ID (serial)")
    svolLdevId: int = Field(..., description="Secondary volume remote LDEV ID")
    fenceLevel: Optional[str] = Field("data", description="Fence level: never, status, data")
    copyPace: Optional[int] = Field(3, description="Copy pace")
    journalId: Optional[int] = Field(None, description="Journal ID for UR")
    mirrorId: Optional[int] = Field(0, description="Mirror ID for UR")
    quorumId: Optional[int] = Field(None, description="Quorum Disk ID for GAD")
    consistencyGroupId: Optional[int] = Field(None, description="Consistency group ID")


class RemoteMirrorCopyPairResponse(BaseModel):
    remoteMirrorCopyPairId: str
    copyType: str
    pvolLdevId: int
    remoteStorageDeviceId: str
    svolLdevId: int
    status: str
    syncRate: int
    fenceLevel: Optional[str] = None
    journalId: Optional[int] = None
    quorumId: Optional[int] = None
    ioMode: Optional[str] = None


class SplitRemoteCopyPairRequest(BaseModel):
    secondaryVolumeWrite: bool = Field(False, description="Enable secondary volume write access")
    splitMode: Optional[str] = Field("flush", description="Flush or purge for UR")


class TakeoverRemoteCopyPairRequest(BaseModel):
    swap: bool = Field(False, description="Swap replication direction")


# -----------------------------------------------------------------------------
# Universal Replicator Journals Schemas
# -----------------------------------------------------------------------------

class CreateJournalRequest(BaseModel):
    journalId: int = Field(..., description="Journal ID (0..255)")
    inflowControl: bool = Field(False, description="Inflow control enable")
    dataOverflowWatch: int = Field(60, description="Data overflow watch timer (0..600s)")
    journalVolumeLdevIds: Optional[List[int]] = Field(default_factory=list)


class ModifyJournalRequest(BaseModel):
    inflowControl: Optional[bool] = None
    dataOverflowWatch: Optional[int] = None


class JournalResponse(BaseModel):
    journalId: int
    status: str
    inflowControl: bool
    dataOverflowWatch: int
    journalVolumeCount: int = 0
    utilizationRate: int = 0


# -----------------------------------------------------------------------------
# Global-Active Device Quorums Schemas
# -----------------------------------------------------------------------------

class CreateQuorumRequest(BaseModel):
    quorumId: int = Field(..., description="Quorum Disk ID (0..31)")
    externalLdevId: Optional[int] = Field(None, description="External storage LDEV ID")
    timeoutSeconds: int = Field(10, description="Response guaranteed timeout (2..45s)")


class QuorumResponse(BaseModel):
    quorumId: int
    status: str
    timeoutSeconds: int
    externalLdevId: Optional[int] = None


# -----------------------------------------------------------------------------
# Remote Storage Connection Schemas
# -----------------------------------------------------------------------------

class CreateRemoteStorageRequest(BaseModel):
    remoteStorageDeviceId: str
    model: str = "VSP 5600"
    pathGroupId: int = 1


class RemoteStorageResponse(BaseModel):
    remoteStorageDeviceId: str
    model: str
    pathGroupId: int
    status: str = "Normal"


# -----------------------------------------------------------------------------
# Asynchronous Job Response Schema
# -----------------------------------------------------------------------------

class JobResponse(BaseModel):
    jobId: int
    status: str
    affectedResources: List[str] = Field(default_factory=list)
    error: Optional[Dict[str, Any]] = None


# -----------------------------------------------------------------------------
# Simulation Control Schemas (/sim/v1/...)
# -----------------------------------------------------------------------------

class AdvanceClockRequest(BaseModel):
    seconds: float = Field(..., description="Seconds to advance deterministic simulation clock")


class AdvanceClockResponse(BaseModel):
    current_time: float
    step_count: int
    executed_tasks_count: int


class InjectFaultRequest(BaseModel):
    faultType: str = Field(..., description="Fault type name (e.g. DRIVE_FAILURE, PORT_FAILURE)")
    targetType: str = Field(..., description="Target component type (DRIVE, PORT, POOL, etc.)")
    targetId: str = Field(..., description="Target component identifier")
    severity: Optional[str] = Field("CRITICAL", description="Fault severity (INFO, WARNING, CRITICAL)")
    expectedObservableEffects: Optional[List[str]] = Field(default_factory=list)


class ScheduleFaultRequest(BaseModel):
    faultType: str = Field(...)
    targetType: str = Field(...)
    targetId: str = Field(...)
    triggerTime: int = Field(..., description="Simulation time in seconds when fault triggers")
    severity: Optional[str] = Field("CRITICAL")
    expectedObservableEffects: Optional[List[str]] = Field(default_factory=list)


class RecoverFaultRequest(BaseModel):
    recoveryType: Optional[str] = Field("OPERATOR", description="OPERATOR, COMMAND, AUTOMATIC, SIMULATOR_ONLY")


class CreateSnapshotSimRequest(BaseModel):
    snapshotId: Optional[str] = Field(None, description="Deterministic snapshot ID")
    description: Optional[str] = Field("", description="Snapshot description")


class RestoreSnapshotSimRequest(BaseModel):
    snapshotData: Dict[str, Any] = Field(..., description="Full serialized snapshot structure")


class ReplayRequest(BaseModel):
    records: List[Dict[str, Any]] = Field(..., description="List of recorded operations")


class CreateTrainingSessionRequest(BaseModel):
    scenarioId: str = Field(..., description="Scenario ID (e.g. SCN-HW-001)")
    traineeId: str = Field(..., description="Trainee identifier")


class RecordSessionActionRequest(BaseModel):
    interface: str = Field(..., description="CCI, REST, etc.")
    operation: str = Field(..., description="Executed operation name")
    details: Optional[Dict[str, Any]] = Field(default_factory=dict)

