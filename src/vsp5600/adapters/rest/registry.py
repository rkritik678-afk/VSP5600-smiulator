"""Formal REST Endpoint Registry for VSP 5600 Simulator.

Maintains the authoritative registry of all 44 documented Detailed REST API endpoints,
their HTTP methods, paths, request/response schemas, async job support, and citations.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class RestEndpointDefinition:
    """Formal definition of a documented REST API endpoint."""
    ep_id: str
    feature_id: str
    method: str
    path: str
    request_schema_documented: bool
    response_schema_documented: bool
    async_job: bool
    error_codes_documented: bool
    applicability_class: str
    source_doc: str
    source_page: str
    preconditions: str
    state_effects: str
    status: str = "IMPLEMENTED"
    gap_id: Optional[str] = None


class RestEndpointRegistry:
    """Authoritative registry for all 44 documented REST API endpoints."""

    def __init__(self):
        self._endpoints: Dict[str, RestEndpointDefinition] = {}
        self._init_registry()

    def _init_registry(self):
        # ---------------------------------------------------------------------
        # TrueCopy Endpoints (7 rows: EP-TC-001 .. EP-TC-007)
        # ---------------------------------------------------------------------
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-001",
            feature_id="REP-003",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 210-245",
            preconditions="Session authenticated; resource locked; LDEVs formatted; remote paths established",
            state_effects="Creates TrueCopy pair (copyType: TC); returns Job ID; transitions to COPY then PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-002",
            feature_id="REP-003",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 246-258",
            preconditions="Session authenticated",
            state_effects="None (Returns array of remote mirror copy pairs)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-003",
            feature_id="REP-003",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 259-270",
            preconditions="Session authenticated; pair exists",
            state_effects="None (Returns single copypair object with syncRate and fenceLevel)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-004",
            feature_id="REP-003",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/split/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 271-285",
            preconditions="Pair in PAIR or COPY status",
            state_effects="Splits TC pair to PSUS / SSUS (or SSWS if secondaryVolumeWrite: true)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-005",
            feature_id="REP-003",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/resync/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 286-299",
            preconditions="Pair in PSUS, SSUS, or PSUE status",
            state_effects="Resynchronizes TC pair; copies differential tracks; returns to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-006",
            feature_id="REP-003",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/takeover/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 300-315",
            preconditions="Secondary array accessed; pair split/suspended",
            state_effects="Converts S-VOL to SSWS; reverses replication direction if swap: true",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TC-007",
            feature_id="REP-003",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 316-328",
            preconditions="Pair exists",
            state_effects="Deletes TC pair relationship; returns volumes to SMPL",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Universal Replicator Endpoints (11 rows: EP-UR-001 .. EP-UR-011)
        # ---------------------------------------------------------------------
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-001",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 210-245",
            preconditions="Master & restore journals registered; remote paths active",
            state_effects="Creates UR replication pair (copyType: UR); returns Job ID",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-002",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/split/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 271-285",
            preconditions="Pair in PAIR, COPY, or PFUL",
            state_effects="Splits UR pair in Flush or Purge mode; transitions to PSUS",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-003",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/resync/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 286-299",
            preconditions="Pair in PSUS, SSUS, PSUE, or PFUS",
            state_effects="Merges bitmaps; copies differential tracks; returns to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-004",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/takeover/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 300-315",
            preconditions="Secondary array accessed; pair split/suspended",
            state_effects="Converts S-VOL to SSWS; swaps master/restore journal roles",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-005",
            feature_id="REP-004",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 316-328",
            preconditions="Target pair exists",
            state_effects="Deletes UR pair relationship; unbinds volumes (5-min cooldown on force)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-006",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/journals",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 330-345",
            preconditions="DP-VOL >= 10GB formatted",
            state_effects="Creates Journal object and binds Active/Reserve JNL-VOL",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-007",
            feature_id="REP-004",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/journals",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 346-358",
            preconditions="Session authenticated",
            state_effects="None (Returns array of journal objects with status, mirror, and utilization)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-008",
            feature_id="REP-004",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 359-370",
            preconditions="Session authenticated; journal exists",
            state_effects="None (Returns detailed single journal object)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-009",
            feature_id="REP-004",
            method="PATCH",
            path="/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 371-389",
            preconditions="Journal exists; valid mirror status",
            state_effects="Modifies Inflow Control, Overflow Watch, Cache Mode, Path Watch Time",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-010",
            feature_id="REP-004",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 390-401",
            preconditions="All pairs in journal deleted (mirror status Initial)",
            state_effects="Deletes journal object; unbinds JNL-VOLs",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-UR-011",
            feature_id="REP-004",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-storages",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 123, 402-420",
            preconditions="Session authenticated; remote array reachable",
            state_effects="Adds remote storage array connection and configures path group",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Global-Active Device Endpoints (5 rows: EP-GAD-001 .. EP-GAD-005)
        # ---------------------------------------------------------------------
        self._register(RestEndpointDefinition(
            ep_id="EP-GAD-001",
            feature_id="REP-005",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9024-19",
            source_page="REST Ref pp. 210-245; GAD Guide p. 180",
            preconditions="Remote paths active; Quorum configured; VSM established",
            state_effects="Creates GAD active-active pair (copyType: GAD); returns Job ID; transitions to COPY then PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-GAD-002",
            feature_id="REP-005",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/quorums",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9024-19",
            source_page="REST Ref pp. 420-435; GAD Guide p. 143",
            preconditions="Session authenticated; external storage path active or virtual quorum specified",
            state_effects="Creates Quorum Disk resource object (quorum ID 0..31); returns Job ID",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-GAD-003",
            feature_id="REP-005",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/quorums",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9024-19",
            source_page="REST Ref pp. 436-445; GAD Guide p. 143",
            preconditions="Session authenticated",
            state_effects="None (Returns array of configured quorum disk objects and health status)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-GAD-004",
            feature_id="REP-005",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/quorums/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9024-19",
            source_page="REST Ref pp. 446-455; GAD Guide p. 143",
            preconditions="Session authenticated; quorum disk exists",
            state_effects="None (Returns single quorum disk object with response timeout and path status)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-GAD-005",
            feature_id="REP-005",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/quorums/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9024-19",
            source_page="REST Ref pp. 456-465; GAD Guide p. 143",
            preconditions="No active GAD pairs referencing target quorum disk",
            state_effects="Deletes quorum disk configuration; returns Job ID",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Thin Image Endpoints (9 rows: EP-TI-001 .. EP-TI-009)
        # ---------------------------------------------------------------------
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-001",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 180-195",
            preconditions="Pool exists; valid LDEVs; TI license active",
            state_effects="Creates Thin Image snapshot pair; returns Job ID; transitions to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-002",
            feature_id="REP-002",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/snapshots",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 196-205",
            preconditions="Session authenticated",
            state_effects="None (Returns array of snapshot objects with status and pool ID)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-003",
            feature_id="REP-002",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 206-215",
            preconditions="Session authenticated; snapshot exists",
            state_effects="None (Returns single snapshot object)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-004",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/split/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 216-225",
            preconditions="Snapshot in PAIR or PFUL status",
            state_effects="Splits snapshot pair to store point-in-time data (transitions to PSUS)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-005",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/restore/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 226-235",
            preconditions="Snapshot in PSUS or PFUS status",
            state_effects="Restores snapshot differential data to P-VOL (COPY RS-R -> PAIR)",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-006",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/resync/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 236-245",
            preconditions="Snapshot in PSUS or PFUS status",
            state_effects="Re-synchronizes snapshot pair; returns to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-007",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/assign-svol/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 246-255",
            preconditions="Snapshot data in pool without S-VOL",
            state_effects="Assigns S-VOL to snapshot data",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-008",
            feature_id="REP-002",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}/actions/unassign-svol/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 256-265",
            preconditions="Snapshot pair has assigned S-VOL",
            state_effects="Unassigns S-VOL from snapshot data while preserving pool data",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-TI-009",
            feature_id="REP-002",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/snapshots/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04",
            source_page="pp. 122, 266-275",
            preconditions="Snapshot exists",
            state_effects="Deletes snapshot pair; frees unshared pool pages; returns to SMPL",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # ShadowImage Endpoints (12 rows: EP-SI-001 .. EP-SI-012)
        # ---------------------------------------------------------------------
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-001",
            feature_id="REP-001",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Valid user session token",
            state_effects="Returns list of SI pairs with P-VOL/S-VOL IDs, status, MU#, CTG ID",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-002",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Target LDEVs in SMPL state; matching capacity/emulation",
            state_effects="Creates SI pair; transitions SMPL -> COPY -> PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-003",
            feature_id="REP-001",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair exists",
            state_effects="Returns detailed sync rate, status, MU#, and CTG ID",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-004",
            feature_id="REP-001",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair in PAIR, PSUS, or PSUE status",
            state_effects="Deletes pair relationship; returns volumes to SMPL",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-005",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}/actions/split/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair in PAIR status",
            state_effects="Splits pair; transitions to PSUS",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-006",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}/actions/resync/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair in PSUS or PSUE status",
            state_effects="Resynchronizes pair; transitions to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-007",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}/actions/restore/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair in PSUS or PSUE status; P-VOL offline; L1 pair only",
            state_effects="Restores P-VOL from S-VOL; transitions RCPY -> PAIR",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-008",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copypairs/{object-ID}/actions/swap/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Pair in PSUS or PSUE status; SOM 1 enabled",
            state_effects="Swaps P-VOL and S-VOL roles",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-009",
            feature_id="REP-001",
            method="GET",
            path="/v1/objects/storages/{storageDeviceId}/local-copygroups",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=False,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Valid user session token",
            state_effects="Returns list of SI local copy groups",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-010",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copygroups",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Valid user session token",
            state_effects="Creates CTG copy group container",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-011",
            feature_id="REP-001",
            method="DELETE",
            path="/v1/objects/storages/{storageDeviceId}/local-copygroups/{object-ID}",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="Group exists",
            state_effects="Deletes copy group container",
            status="IMPLEMENTED"
        ))
        self._register(RestEndpointDefinition(
            ep_id="EP-SI-012",
            feature_id="REP-001",
            method="POST",
            path="/v1/objects/storages/{storageDeviceId}/local-copygroups/{object-ID}/actions/split/invoke",
            request_schema_documented=True,
            response_schema_documented=True,
            async_job=True,
            error_codes_documented=True,
            applicability_class="FAMILY-LEVEL",
            source_doc="MK-26VSP1B027-04 / MK-98RD9021-16",
            source_page="REST Ref p. 110; SI Guide p. 18, 110",
            preconditions="All pairs in copy group in PAIR status",
            state_effects="Splits all pairs in group consistently to PSUS",
            status="IMPLEMENTED"
        ))

    def _register(self, ep: RestEndpointDefinition):
        self._endpoints[ep.ep_id] = ep

    def get_endpoint(self, ep_id: str) -> Optional[RestEndpointDefinition]:
        return self._endpoints.get(ep_id)

    def list_endpoints(self) -> List[RestEndpointDefinition]:
        return list(self._endpoints.values())

    @property
    def total_count(self) -> int:
        return len(self._endpoints)
