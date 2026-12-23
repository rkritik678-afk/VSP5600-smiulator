import re

with open('docs/CAPABILITY_MATRIX.md', 'r', encoding='utf-8') as f:
    text = f.read()

# 1. Update Header Status & Add Approval Record
header_search = r"> \*\*Status\*\*:[^\n]+\n> \*\*Approved Sources Baseline\*\*:"
header_replace = """> **Status**: DRAFT. Approval is recorded in the Approval Record below.
> **Approval scope**: see "Approval Record" (section at end of this header).
> **Approved Sources Baseline**:"""

text = re.sub(header_search, header_replace, text, count=1)

approval_block = """
### Approval Record
| Item | Value |
|---|---|
| Matrix version | [USER INPUT NEEDED: version/date being approved] |
| Approved by | [USER INPUT NEEDED] |
| Approval date | [USER INPUT NEEDED] |
| Approval type | [USER INPUT NEEDED: Approved / Approved with Conditions / Not approved] |
| Sections covered | [USER INPUT NEEDED, e.g. 1-4, 5.1 (TrueCopy), 5.2 (Universal Replicator), 6-8] |
| Sections NOT covered | GAD, SI, TI product behavior (syntax only) unless the user states otherwise |

### Approval Conditions
| Condition ID | Condition | Applies to | Status (Open/Met) | Evidence |
|---|---|---|---|---|
| COND-001 | [USER INPUT NEEDED: restore from the TrueCopy review notes] | TrueCopy / Stage 5 | Open | |
| COND-002 | GAD, ShadowImage, and Thin Image state machines remain tracked in GAP-003 pending dedicated user guides. | Replication / Stage 6 | Open | GAPS.md (GAP-003) |
| COND-003 | Universal DKCMAIN array microcode and SVP firmware baselines remain TBD until microcode release notes are provided. | Baseline / Stage 6 | Open | GAPS.md (GAP-001) |

### Inventory Coverage Summary
| Domain | Total Items | EXPLICIT-5600 | FAMILY-5000 | CONDITIONAL | SIMULATOR-DEFINED | TBD | Not Started | Tested | Blocked |
|---|---|---|---|---|---|---|---|---|---|
| **CCI Commands** ([cci_commands.csv](file:///e:/VSP5600/docs/inventory/cci_commands.csv)) | 17 | 0 | 17 | 0 | 0 | 0 | 17 | 0 | 0 |
| **REST Endpoints** ([rest_endpoints.csv](file:///e:/VSP5600/docs/inventory/rest_endpoints.csv)) | 18 | 18 | 0 | 0 | 0 | 0 | 18 | 0 | 0 |
"""

# Insert approval block right after the header callouts (before Section 1)
pos_sec1 = text.find('## 1. Hardware Architecture')
if pos_sec1 != -1 and '### Approval Record' not in text:
    text = text[:pos_sec1] + approval_block + '\n---\n\n' + text[pos_sec1:]

# 2. Update Classification Definitions in Header
old_class_def = """> **Applicability Classification System**:
> - **VSP 5600 Explicitly Verified**: Explicitly confirmed for VSP 5600 / VSP 5600H in approved documentation.
> - **VSP 5000 Family Verified**: Confirmed for VSP 5000 Series family architecture; individual 5600 applicability unconfirmed.
> - **Conditional**: Requires prerequisite hardware, software licenses, or network topologies.
> - **TBD**: Behavior, state transition, or schema not yet confirmed by an approved source document."""

new_class_def = """> **Applicability Classification System**:
> - **EXPLICIT-5600**: A cited page names VSP 5600 and/or VSP 5600H for this exact feature, command, or value. The page must be cited in the `Evidence page naming 5600` column.
> - **FAMILY-5000**: Documented for the VSP 5000 series or the VSP family, but no cited page names the 5600 for this item.
> - **CONDITIONAL**: Depends on a license, hardware, firmware prerequisite, or topology. State the condition.
> - **SIMULATOR-DEFINED**: A simulator design element (fault injection, scenarios, training). Not a Hitachi feature. Its documented basis is listed by Feature ID.
> - **TBD**: Not confirmed by an approved source. The feature stays disabled until resolved."""

text = text.replace(old_class_def, new_class_def)

# 3. Add TrueCopy State Glossary to Section 5.1
tc_glossary = """
#### State Glossary (TrueCopy Replication Pair States per MK-98RD9022-08)

| State Name (HDvM - SN / CCI) | Volume Showing State | Operational Meaning & Access Permissions | Source / Page |
|---|---|---|---|
| **SMPL** (Unpaired) | P-VOL, S-VOL | Volume is not assigned to a replication pair. P-VOL: Read/Write; S-VOL: Read/Write. | p. 14 |
| **COPY** | P-VOL, S-VOL | Initial copy or resynchronization in progress. P-VOL: Read/Write; S-VOL: Read-Only. | p. 14 |
| **PAIR** | P-VOL, S-VOL | Pair is synchronized. Updates to P-VOL duplicated synchronously to S-VOL. P-VOL: Read/Write; S-VOL: Read-Only. | p. 14 |
| **PSUS** (P-VOL Split/Suspended) | P-VOL, S-VOL | Pair split by operator or suspended. Primary tracks changed tracks in bitmap. P-VOL: Read/Write; S-VOL: Read-Only (or Read/Write if Secondary Volume Write enabled). | p. 14-15 |
| **SSUS** (S-VOL Split) | S-VOL (CCI) | S-VOL side status name when split by operator in CCI. S-VOL: Read-Only (Read/Write if S-VOL Write enabled). | p. 15 |
| **PSUE** (Error Suspended) | P-VOL, S-VOL | Pair suspended by system due to communication error, path loss, or disk fault. P-VOL: Read/Write (if no local fault); S-VOL: Read-Only. | p. 15, 21-22 |
| **SSWS** (Takeover Swapped) | S-VOL | S-VOL status following `horctakeover` / `pairsplit -RS` (or split with S-VOL write). S-VOL becomes Read/Write; P-VOL becomes Read-Only. | p. 15, 18 |
| **Suspending** | P-VOL, S-VOL | Transient transition state from PAIR/COPY to PSUS/PSUE. | p. 15 |
| **Deleting** | P-VOL, S-VOL | Transient transition state while pair relationship is being removed. | p. 16 |
| **HOLD** (Delta Resync Standby) | S-VOL (TC side) / P-VOL (UR side) | Standby UR Delta Resync pair in 3DC configuration. (Note: HOLD is a UR Delta Resync pair state; TrueCopy pair remains PAIR). | UR Guide p. 16, 18 |
"""

pos_sec51_a = text.find('#### A. Rule Classification & Source-Page Evidence')
if pos_sec51_a != -1 and 'State Glossary (TrueCopy' not in text:
    text = text[:pos_sec51_a] + tc_glossary + '\n' + text[pos_sec51_a:]

# 4. Correct specific row labels
# MON-002: TBD for counters, sampling, schemas
text = re.sub(r'\| MON-002 \| Performance Telemetry Collection Baseline \| [^\|]+ \|', r'| MON-002 | Performance Telemetry Collection Baseline | TBD (Counters, sampling rates & schemas pending GAP-007) |', text)

# SEC-002: FAMILY-5000 marked partial
text = re.sub(r'\| SEC-002 \| Role-Based Access Control \(RBAC\) & Built-in User Groups \| [^\|]+ \|', r'| SEC-002 | Role-Based Access Control (RBAC) & Built-in User Groups | FAMILY-5000 (Partial: 5 roles verified in GAP-005; rest TBD) |', text)

# FLT-001 to FLT-006: SIMULATOR-DEFINED
text = re.sub(r'\| FLT-001 \| Drive Failure \(Single / Multi-drive\) \| [^\|]+ \|', r'| FLT-001 | Drive Failure (Single / Multi-drive) | SIMULATOR-DEFINED (Basis: HW-004, PRV-001) |', text)
text = re.sub(r'\| FLT-002 \| Port / Link Failure & SFP Fault \| [^\|]+ \|', r'| FLT-002 | Port / Link Failure & SFP Fault | SIMULATOR-DEFINED (Basis: HW-002, NET-001) |', text)
text = re.sub(r'\| FLT-003 \| Power Supply / AC Power Loss & Battery Discharge \| [^\|]+ \|', r'| FLT-003 | Power Supply / AC Power Loss & Battery Discharge | SIMULATOR-DEFINED (Basis: HW-005, HW-006) |', text)
text = re.sub(r'\| FLT-004 \| Controller Board / Node Failure \| [^\|]+ \|', r'| FLT-004 | Controller Board / Node Failure | SIMULATOR-DEFINED (Basis: HW-001) |', text)
text = re.sub(r'\| FLT-005 \| Pool Depletion / Pool Blocked Fault \| [^\|]+ \|', r'| FLT-005 | Pool Depletion / Pool Blocked Fault | SIMULATOR-DEFINED (Basis: PRV-003, PRV-004) |', text)
text = re.sub(r'\| FLT-006 \| Command Device Failure / Blocked Device \| [^\|]+ \|', r'| FLT-006 | Command Device Failure / Blocked Device | SIMULATOR-DEFINED (Basis: CCI-001, CCI-002) |', text)

# REP-003 TrueCopy: FAMILY-5000
text = re.sub(r'\| REP-003 \| TrueCopy \(TC\) Replication Lifecycle & State Machine \| [^\|]+ \|', r'| REP-003 | TrueCopy (TC) Replication Lifecycle & State Machine | FAMILY-5000 (Evidence page naming 5600: none found; covers VSP 5000 family) |', text)

with open('docs/CAPABILITY_MATRIX.md', 'w', encoding='utf-8') as f:
    f.write(text)

print("docs/CAPABILITY_MATRIX.md updated successfully with Addendum 01 requirements.")
