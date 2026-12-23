"""Scenario Registry and Validator for VSP 5600 Simulator (Phase 7).

Provides catalog registration, schema validation, prerequisite checking, and built-in
training scenarios across Hardware, Storage, Connectivity, SI, TI, TC, UR, and GAD.
"""

from __future__ import annotations

import copy
from typing import Dict, List, Optional

from vsp5600.domain.scenarios.models import (
    ScenarioDefinition,
    ScenarioObjective,
    ScenarioTimelineEvent,
)


class ScenarioValidationError(Exception):
    """Raised when a scenario definition is invalid."""


class ScenarioRegistry:
    """Catalog and validator for training/test scenarios."""

    def __init__(self):
        self._scenarios: Dict[str, ScenarioDefinition] = {}
        self._register_default_scenarios()

    def register_scenario(self, scenario: ScenarioDefinition) -> None:
        """Validate and register a scenario in the catalog."""
        self.validate_scenario(scenario)
        self._scenarios[scenario.scenario_id] = copy.deepcopy(scenario)

    def get_scenario(self, scenario_id: str) -> Optional[ScenarioDefinition]:
        """Retrieve a deep copy of a scenario definition."""
        scn = self._scenarios.get(scenario_id)
        return copy.deepcopy(scn) if scn else None

    def list_scenarios(self) -> List[Dict[str, Any]]:
        """List summary of all registered scenarios."""
        return [
            {
                "scenario_id": s.scenario_id,
                "version": s.version,
                "title": s.title,
                "difficulty": s.difficulty,
                "classification": s.classification,
                "objectives_count": len(s.objectives),
                "timeline_events_count": len(s.timeline),
            }
            for s in self._scenarios.values()
        ]

    def validate_scenario(self, scenario: ScenarioDefinition) -> None:
        """Validate scenario structure, safety limits, and machine-evaluable objectives."""
        if not scenario.scenario_id or not scenario.scenario_id.strip():
            raise ScenarioValidationError("Scenario must have a non-empty scenario_id")
        if not scenario.version or not scenario.version.strip():
            raise ScenarioValidationError("Scenario must have a valid version string")
        if not scenario.title or not scenario.title.strip():
            raise ScenarioValidationError("Scenario must have a non-empty title")
        if not scenario.objectives:
            raise ScenarioValidationError("Scenario must define at least one objective")

        # Validate safety limits
        max_sim_seconds = scenario.safety_limits.get("max_sim_seconds", 0)
        if max_sim_seconds <= 0 or max_sim_seconds > 86400:
            raise ScenarioValidationError("Safety limit max_sim_seconds must be between 1 and 86400")

        # Validate timeline ordering and offsets
        for t in scenario.timeline:
            if t.time_offset_seconds < 0:
                raise ScenarioValidationError("Timeline event cannot have negative time_offset_seconds")
            if t.time_offset_seconds > max_sim_seconds:
                raise ScenarioValidationError(
                    f"Timeline event offset {t.time_offset_seconds} exceeds max_sim_seconds {max_sim_seconds}"
                )

        # Validate objectives
        obj_ids = set()
        for obj in scenario.objectives:
            if not obj.objective_id:
                raise ScenarioValidationError("Objective missing objective_id")
            if obj.objective_id in obj_ids:
                raise ScenarioValidationError(f"Duplicate objective_id: {obj.objective_id}")
            obj_ids.add(obj.objective_id)

            if obj.points < 0:
                raise ScenarioValidationError("Objective points cannot be negative")
            if not obj.expected_condition:
                raise ScenarioValidationError(f"Objective {obj.objective_id} has empty expected_condition")

    def _register_default_scenarios(self) -> None:
        """Register the 7 representative phase 7 scenarios."""
        # 1. SCN-HW-001: Hardware Drive Failure & Parity Group Degradation
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-HW-001",
                version="1.0.0",
                title="Hardware Drive Fault & Parity Group Diagnosis",
                description="Simulates physical drive failure in Parity Group 1-1 and tests diagnosis and spare recovery.",
                difficulty="BEGINNER",
                documentation_reference="Hitachi VSP 5000 Series Hardware Guide & Provisioning Guide",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=10,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "DRIVE_FAILURE",
                            "target_type": "DRIVE",
                            "target_id": "DRIVE-001",
                            "severity": "CRITICAL",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-HW-001-1",
                        title="Identify Degraded Parity Group",
                        description="Verify Parity Group 1-1 is detected in DEGRADED status.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="parity_group:1-1",
                        expected_condition={"status": "DEGRADED"},
                        points=40,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-HW-001-2",
                        title="Recover Drive Fault",
                        description="Replace faulted drive and verify drive is restored to NORMAL.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="drive:DRIVE-001",
                        expected_condition={"status": "NORMAL"},
                        points=60,
                    ),
                ],
                allowed_actions=["raidcom", "get_drive", "recover_fault"],
                forbidden_actions=["delete_pool", "format_ldev"],
            )
        )

        # 2. SCN-CONN-001: FC Path Loss & Host Connectivity Recovery
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-CONN-001",
                version="1.0.0",
                title="FC Port Path Loss & Host Visibility Recovery",
                description="Simulates Fibre Channel port loss and validates path diagnosis and port recovery.",
                difficulty="INTERMEDIATE",
                documentation_reference="Hitachi Provisioning Guide & Host Attachment Guide",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=15,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "PORT_FAILURE",
                            "target_type": "PORT",
                            "target_id": "CL1-A",
                            "severity": "CRITICAL",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-CONN-001-1",
                        title="Detect Port Failure",
                        description="Observe port CL1-A transitioning to FAILED/OFFLINE.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="port:CL1-A",
                        expected_condition={"status": "OFFLINE"},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-CONN-001-2",
                        title="Restore Port Online",
                        description="Recover port CL1-A to ONLINE status.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="port:CL1-A",
                        expected_condition={"status": "ONLINE"},
                        points=50,
                    ),
                ],
                allowed_actions=["raidcom", "modify_port", "recover_fault"],
            )
        )

        # 3. SCN-SI-001: ShadowImage Pair Suspend & Resync Recovery
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-SI-001",
                version="1.0.0",
                title="ShadowImage Replication Interruption & Resync",
                description="Simulates ShadowImage replication interruption and validates pair resync to PAIR status.",
                difficulty="INTERMEDIATE",
                documentation_reference="Hitachi ShadowImage User Guide",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=20,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "SI_FAULT",
                            "target_type": "REPLICATION_PAIR",
                            "target_id": "SI-PAIR-01",
                            "severity": "WARNING",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-SI-001-1",
                        title="Verify PSUS State",
                        description="Confirm SI pair entered PSUS (split/suspended) state upon fault.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="si_pair:SI-PAIR-01",
                        expected_condition={"status": "PSUS"},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-SI-001-2",
                        title="Resync SI Pair",
                        description="Perform pairresync to restore SI pair to PAIR status.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="si_pair:SI-PAIR-01",
                        expected_condition={"status": "PAIR"},
                        points=50,
                    ),
                ],
            )
        )

        # 4. SCN-TI-001: Thin Image Pool Pressure Alert & Recovery
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-TI-001",
                version="1.0.0",
                title="Thin Image Pool Warning Threshold & Snapshot Safety",
                description="Simulates high snapshot pool consumption triggering warning threshold and verifies alert handling.",
                difficulty="INTERMEDIATE",
                documentation_reference="Hitachi Thin Image User Guide",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=10,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "TI_POOL_PRESSURE",
                            "target_type": "POOL",
                            "target_id": "POOL-TI-01",
                            "severity": "WARNING",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-TI-001-1",
                        title="Detect Pool Warning Threshold",
                        description="Verify TI pool alert is raised above warning threshold.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="pool:POOL-TI-01",
                        expected_condition={"warning_alert": True},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-TI-001-2",
                        title="Expand or Recover TI Pool",
                        description="Clear pool pressure condition and restore pool health.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="pool:POOL-TI-01",
                        expected_condition={"warning_alert": False},
                        points=50,
                    ),
                ],
            )
        )

        # 5. SCN-TC-001: TrueCopy Remote Path Failure & Recovery
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-TC-001",
                version="1.0.0",
                title="TrueCopy Remote Path Failure & MinimumPath Violation",
                description="Simulates remote path degradation dropping below MinimumPath and validates pair suspension and recovery.",
                difficulty="ADVANCED",
                documentation_reference="Hitachi TrueCopy User Guide (MK-90RD7018)",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=15,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "TC_REMOTE_PATH_FAILURE",
                            "target_type": "REMOTE_PATH",
                            "target_id": "PATH-GRP-01",
                            "severity": "CRITICAL",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-TC-001-1",
                        title="Observe TC Pair Suspension",
                        description="Verify TC pair enters PSUS/PSUE due to remote path failure.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="tc_pair:TC-PAIR-01",
                        expected_condition={"status": "PSUS"},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-TC-001-2",
                        title="Restore Path & Resync TC Pair",
                        description="Recover remote path and resynchronize TC pair to PAIR state.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="tc_pair:TC-PAIR-01",
                        expected_condition={"status": "PAIR"},
                        points=50,
                    ),
                ],
            )
        )

        # 6. SCN-UR-001: Universal Replicator Journal Pressure & Overflow Watch
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-UR-001",
                version="1.0.0",
                title="UR Journal Pressure & Inflow Control Observation",
                description="Simulates journal fill rate exceeding threshold within Data Overflow Watch period.",
                difficulty="ADVANCED",
                documentation_reference="Hitachi Universal Replicator User Guide (MK-90RD7029)",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=20,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "UR_JOURNAL_PRESSURE",
                            "target_type": "UR_JOURNAL",
                            "target_id": "JNL-01",
                            "severity": "WARNING",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-UR-001-1",
                        title="Observe Journal Warning Alert",
                        description="Detect journal usage exceeding 80% warning threshold.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="ur_journal:JNL-01",
                        expected_condition={"usage_alert": "WARNING"},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-UR-001-2",
                        title="Relieve Journal Pressure",
                        description="Restore journal usage below warning threshold.",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="ur_journal:JNL-01",
                        expected_condition={"usage_alert": "NORMAL"},
                        points=50,
                    ),
                ],
            )
        )

        # 7. SCN-GAD-001: GAD Quorum Communication Loss & IO Mode Diagnosis
        self.register_scenario(
            ScenarioDefinition(
                scenario_id="SCN-GAD-001",
                version="1.0.0",
                title="GAD Quorum Communication Loss & Independent IO Mode Evaluation",
                description="Simulates Quorum Disk communication loss and verifies GAD pair io_mode preservation per documented GAD rules.",
                difficulty="ADVANCED",
                documentation_reference="Hitachi Global-Active Device User Guide (MK-92RD8012)",
                classification="DOCUMENTED_EXACT",
                timeline=[
                    ScenarioTimelineEvent(
                        time_offset_seconds=15,
                        action_type="INJECT_FAULT",
                        payload={
                            "fault_type": "GAD_QUORUM_LOSS",
                            "target_type": "QUORUM",
                            "target_id": "QUORUM-01",
                            "severity": "CRITICAL",
                        },
                    )
                ],
                objectives=[
                    ScenarioObjective(
                        objective_id="OBJ-GAD-001-1",
                        title="Diagnose Quorum Disconnection",
                        description="Verify Quorum disk status indicates communication error.",
                        evaluation_type="CANONICAL_STATE",
                        target_resource="quorum:QUORUM-01",
                        expected_condition={"status": "ERROR"},
                        points=50,
                    ),
                    ScenarioObjective(
                        objective_id="OBJ-GAD-001-2",
                        title="Restore Quorum & Verify Primary I/O Mode",
                        description="Recover Quorum communication and verify primary volume io_mode remains Local (Writable).",
                        evaluation_type="RECOVERY_VERIFIED",
                        target_resource="gad_pair:GAD-PAIR-01",
                        expected_condition={"pvol_io_mode": "Local", "quorum_status": "NORMAL"},
                        points=50,
                    ),
                ],
            )
        )
