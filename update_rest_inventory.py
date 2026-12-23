import csv, os

os.makedirs('docs/inventory', exist_ok=True)

rest_inventory = [
    # TrueCopy REST Endpoints (REP-003)
    {
        "ep_id": "EP-TC-001", "feature_id": "REP-003", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6 (Storage Device ID prefix 900000 for VSP 5600/5600H)",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 210-245",
        "preconditions": "Session authenticated; resource locked; LDEVs formatted; remote paths established",
        "state_effects": "Creates TrueCopy pair (copyType: TC); returns Job ID; transitions to COPY then PAIR",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-002", "feature_id": "REP-003", "method": "GET", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "no", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 246-258",
        "preconditions": "Session authenticated", "state_effects": "None (Returns array of remote mirror copy pairs)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-003", "feature_id": "REP-003", "method": "GET", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "no", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 259-270",
        "preconditions": "Session authenticated; pair exists", "state_effects": "None (Returns single copypair object with syncRate and fenceLevel)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-004", "feature_id": "REP-003", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/split/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 271-285",
        "preconditions": "Pair in PAIR or COPY status", "state_effects": "Splits TC pair to PSUS / SSUS (or SSWS if secondaryVolumeWrite: true)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-005", "feature_id": "REP-003", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/resync/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 286-299",
        "preconditions": "Pair in PSUS, SSUS, or PSUE status", "state_effects": "Resynchronizes TC pair; copies differential tracks; returns to PAIR",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-006", "feature_id": "REP-003", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/takeover/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 300-315",
        "preconditions": "Secondary array accessed; pair split/suspended", "state_effects": "Converts S-VOL to SSWS; reverses replication direction if swap: true",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-TC-007", "feature_id": "REP-003", "method": "DELETE", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 316-328",
        "preconditions": "Pair exists", "state_effects": "Deletes TC pair relationship; returns volumes to SMPL",
        "status": "not_started", "gap_id": ""
    },
    # Universal Replicator REST Endpoints (REP-004)
    {
        "ep_id": "EP-UR-001", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 210-245",
        "preconditions": "Master & restore journals registered; remote paths active", "state_effects": "Creates UR replication pair (copyType: UR); returns Job ID",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-002", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/split/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 271-285",
        "preconditions": "Pair in PAIR, COPY, or PFUL", "state_effects": "Splits UR pair in Flush or Purge mode; transitions to PSUS",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-003", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/resync/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 286-299",
        "preconditions": "Pair in PSUS, SSUS, PSUE, or PFUS", "state_effects": "Merges bitmaps; copies differential tracks; returns to PAIR",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-004", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/takeover/invoke",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 300-315",
        "preconditions": "Secondary array accessed; pair split/suspended", "state_effects": "Converts S-VOL to SSWS; swaps master/restore journal roles",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-005", "feature_id": "REP-004", "method": "DELETE", "path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 316-328",
        "preconditions": "Target pair exists", "state_effects": "Deletes UR pair relationship; unbinds volumes (5-min cooldown on force)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-006", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/journals",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 122, 330-345",
        "preconditions": "DP-VOL >= 10GB formatted", "state_effects": "Creates Journal object and binds Active/Reserve JNL-VOL",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-007", "feature_id": "REP-004", "method": "GET", "path": "/v1/objects/storages/{storageDeviceId}/journals",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "no", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 122, 346-358",
        "preconditions": "Session authenticated", "state_effects": "None (Returns array of journal objects with status, mirror, and utilization)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-008", "feature_id": "REP-004", "method": "GET", "path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "no", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 122, 359-370",
        "preconditions": "Session authenticated; journal exists", "state_effects": "None (Returns detailed single journal object)",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-009", "feature_id": "REP-004", "method": "PATCH", "path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 122, 371-389",
        "preconditions": "Journal exists; valid mirror status", "state_effects": "Modifies Inflow Control, Overflow Watch, Cache Mode, Path Watch Time",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-010", "feature_id": "REP-004", "method": "DELETE", "path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 122, 390-401",
        "preconditions": "All pairs in journal deleted (mirror status Initial)", "state_effects": "Deletes journal object; unbinds JNL-VOLs",
        "status": "not_started", "gap_id": ""
    },
    {
        "ep_id": "EP-UR-011", "feature_id": "REP-004", "method": "POST", "path": "/v1/objects/storages/{storageDeviceId}/remote-storages",
        "request_schema_documented": "yes", "response_schema_documented": "yes", "async_job": "yes", "error_codes_documented": "yes",
        "applicability_class": "EXPLICIT-5600", "evidence_page_naming_5600": "MK-26VSP1B027-04 p. 6",
        "source_doc": "MK-26VSP1B027-04", "source_page": "pp. 123, 402-420",
        "preconditions": "Session authenticated; remote array reachable", "state_effects": "Adds remote storage array connection and configures path group",
        "status": "not_started", "gap_id": ""
    }
]

with open('docs/inventory/rest_endpoints.csv', 'w', newline='', encoding='utf-8') as f:
    fieldnames = [
        "ep_id", "feature_id", "method", "path", "request_schema_documented", "response_schema_documented",
        "async_job", "error_codes_documented", "applicability_class", "evidence_page_naming_5600",
        "source_doc", "source_page", "preconditions", "state_effects", "status", "gap_id"
    ]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in rest_inventory:
        writer.writerow(row)

print("docs/inventory/rest_endpoints.csv updated successfully.")
