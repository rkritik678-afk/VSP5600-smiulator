import os, csv

os.makedirs('docs/inventory', exist_ok=True)

rest_rows = [
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        "Request_Schema_Body": '{"copyType": "UR", "pvolLdevId": <int>, "svolStorageDeviceId": "<id>", "svolLdevId": <int>, "pvolJournalId": <int 0-255>, "svolJournalId": <int 0-255>, "mirrorId": <int 0-3>, "copyPace": "<Slower|Medium|Faster>", "copyPriority": <int 1-256>, "initialCopyType": "<Entire|None|DeltaResync>"}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{pairId}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Poll GET /v1/objects/storages/{storageDeviceId}/jobs/{jobId} until state is 'Completed'. Header 'Response-Job-Wait: Wait' waits synchronously up to timeout.",
        "Documented_Errors": "400 Bad Request (detailCode: 104800Z-TYPE-... / SSB EAA6, EAB6, EAB8, EB60), 409 Conflict (Lock error / detailCode KART40047-E), 500 Internal Error (detailCode KART30000-E)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 210-245; MK-98RD9023-17 pp. 94-97",
        "Applicability": "FAMILY-5000 (VSP 5000 Detailed API / SVOS RF 9.8.7)"
    },
    {
        "HTTP_Method": "GET",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs",
        "Request_Schema_Body": "None (Query parameters: ?copyType=UR&pvolLdevId=<id>&journalId=<id>)",
        "Response_Schema_Body": '{"data": [{"copypairId": "<id>", "copyType": "UR", "pvolLdevId": <int>, "svolStorageDeviceId": "<id>", "svolLdevId": <int>, "status": "<PAIR|COPY|PSUS|PSUE|PFUL|PFUS|SSWS>", "pvolJournalId": <int>, "svolJournalId": <int>, "mirrorId": <int>, "syncRate": <int 0-100>, "consistencyStatus": "<Mirror|Volume>"}]}',
        "Async_Behavior": "Synchronous: Returns HTTP 200 OK with pair array.",
        "Documented_Errors": "400 Bad Request (Invalid filter parameters), 401 Unauthorized (Invalid session token), 404 Storage Not Found",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 246-258; MK-98RD9023-17 pp. 14-22",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "GET",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
        "Request_Schema_Body": "None",
        "Response_Schema_Body": '{"copypairId": "<id>", "copyType": "UR", "pvolLdevId": <int>, "svolStorageDeviceId": "<id>", "svolLdevId": <int>, "status": "<PAIR|COPY|PSUS|PSUE|PFUL|PFUS|SSWS>", "pvolJournalId": <int>, "svolJournalId": <int>, "mirrorId": <int>, "syncRate": <int 0-100>, "consistencyStatus": "<Mirror|Volume>", "copyPace": "<Slower|Medium|Faster>", "copyPriority": <int>}',
        "Async_Behavior": "Synchronous: Returns HTTP 200 OK with detailed pair object.",
        "Documented_Errors": "404 Not Found (Specified copypair does not exist)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 259-270; MK-98RD9023-17 pp. 14-22",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/split/invoke",
        "Request_Schema_Body": '{"parameters": {"splitMode": "<Flush|Purge>", "secondaryVolumeWrite": <boolean>, "timeout": <int>}}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. In Flush mode, Job transitions to Complete once master journal is drained to S-VOL and status is PSUS.",
        "Documented_Errors": "400 Bad Request (Invalid state for split / SSB EB50, EB66), 409 Conflict (Resource locked), 500 Internal Server Error",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 271-285; MK-98RD9023-17 pp. 98-100",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/resync/invoke",
        "Request_Schema_Body": '{"parameters": {"copyPriority": <int 1-256>, "swap": <boolean>}}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Poll Job object until state is Complete and pair status reaches PAIR.",
        "Documented_Errors": "400 Bad Request (Invalid state for resync / SSB EAA1, EAB6, EAB8, EB60), 409 Conflict (Resource locked)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 286-299; MK-98RD9023-17 pp. 100-103",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}/actions/takeover/invoke",
        "Request_Schema_Body": '{"parameters": {"swap": <boolean>}}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Converts S-VOL to writable SSWS state and swaps journal master/restore roles.",
        "Documented_Errors": "400 Bad Request (detailCode: KART40390-E / SSB EB66), 409 Conflict (Resource lock error)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 300-315; MK-98RD9023-17 pp. 18, 210-213",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "DELETE",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}",
        "Request_Schema_Body": '{"parameters": {"force": <boolean>}}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-mirror-copypairs/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. If force=true, pair is deleted locally without remote confirmation (5-minute cooldown applies).",
        "Documented_Errors": "400 Bad Request (SSB B901, B9E0), 409 Conflict (Lock error)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 316-328; MK-98RD9023-17 pp. 104-105",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/journals",
        "Request_Schema_Body": '{"journalId": <int 0-255>, "journalLdevId": <int>, "inflowControl": <boolean>, "dataOverflowWatch": <int 0-600>, "cacheMode": <boolean>, "pathWatchTime": <int>}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/journals/{journalId}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Poll Job object until journal registration completes.",
        "Documented_Errors": "400 Bad Request (Invalid DP-VOL size < 10GB / unsupported volume attribute / SSB 00c3), 409 Conflict",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 122, 330-345; MK-98RD9023-17 pp. 31-32, 51-52, 87-91",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "GET",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/journals",
        "Request_Schema_Body": "None",
        "Response_Schema_Body": '{"data": [{"journalId": <int 0-255>, "attribute": "<Master|Restore|Initial>", "status": "<PJNN|SJNN|PJSN|SJSN|PJNF|SJNF|PJSF|SJSF|PJSE|SJSE|PJNS|SJNS|PJES|SJES>", "mirrorId": <int 0-3>, "pathGroupId": <int 0-255>, "numDataVols": <int>, "dataCapacityMb": <int>, "utilizationRate": <int 0-100>, "inflowControl": <boolean>, "dataOverflowWatch": <int 0-600>, "cacheMode": <boolean>, "pathWatchTime": <int>}]}',
        "Async_Behavior": "Synchronous: Returns HTTP 200 OK with array of journal objects.",
        "Documented_Errors": "401 Unauthorized, 404 Storage Not Found",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 122, 346-358; MK-98RD9023-17 pp. 154-156",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "GET",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "Request_Schema_Body": "None",
        "Response_Schema_Body": '{"journalId": <int 0-255>, "attribute": "<Master|Restore|Initial>", "status": "<PJNN|SJNN|...>", "mirrorId": <int 0-3>, "pathGroupId": <int 0-255>, "numDataVols": <int>, "dataCapacityMb": <int>, "utilizationRate": <int 0-100>, "activeLdevId": <int>, "reserveLdevId": <int>, "inflowControl": <boolean>, "dataOverflowWatch": <int>, "cacheMode": <boolean>, "pathWatchTime": <int>}',
        "Async_Behavior": "Synchronous: Returns HTTP 200 OK with single journal object.",
        "Documented_Errors": "404 Not Found (Journal does not exist)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 122, 359-370; MK-98RD9023-17 pp. 154-156",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "PATCH",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "Request_Schema_Body": '{"parameters": {"inflowControl": <boolean>, "dataOverflowWatch": <int 0-600>, "cacheMode": <boolean>, "pathWatchTime": <int 1-43200>, "pathWatchTimeTransfer": <boolean>, "copyPace": "<Slower|Medium|Faster>", "transferSpeed": <int 3|10|100|256>, "deltaResyncFailure": "<EntireCopy|NoCopy>"}}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/journals/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Poll Job object until configuration update completes.",
        "Documented_Errors": "400 Bad Request (Invalid option value / invalid mirror status), 409 Conflict (Lock error)",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 122, 371-389; MK-98RD9023-17 pp. 160-164, 357, 363",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "DELETE",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/journals/{object-ID}",
        "Request_Schema_Body": "None",
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/journals/{object-ID}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID. Deletes journal registration once all pairs are removed.",
        "Documented_Errors": "400 Bad Request (Journal has active pairs / mirror not in Initial status), 409 Conflict",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 122, 390-401; MK-98RD9023-17 pp. 104, 168",
        "Applicability": "FAMILY-5000"
    },
    {
        "HTTP_Method": "POST",
        "Endpoint_Path": "/v1/objects/storages/{storageDeviceId}/remote-storages",
        "Request_Schema_Body": '{"remoteStorageDeviceId": "<id>", "pathGroupId": <int 0-255>, "protocol": "<Fibre|iSCSI>", "paths": [{"localPortId": "<port>", "remotePortId": "<port>"}]}',
        "Response_Schema_Body": '{"jobId": <int>, "affectedResources": ["/v1/objects/storages/{storageDeviceId}/remote-storages/{remoteStorageId}"]}',
        "Async_Behavior": "Asynchronous: Returns HTTP 202 Accepted with Job ID.",
        "Documented_Errors": "400 Bad Request (Path limit exceeded / protocol mismatch within path group), 409 Conflict",
        "Source_Document_Page": "MK-26VSP1B027-04 pp. 123, 402-420; MK-98RD9023-17 pp. 28, 30, 76-81",
        "Applicability": "FAMILY-5000"
    }
]

with open('docs/inventory/rest_endpoints.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=[
        "HTTP_Method", "Endpoint_Path", "Request_Schema_Body", "Response_Schema_Body",
        "Async_Behavior", "Documented_Errors", "Source_Document_Page", "Applicability"
    ])
    writer.writeheader()
    for r in rest_rows:
        writer.writerow(r)

print("Generated docs/inventory/rest_endpoints.csv successfully.")
