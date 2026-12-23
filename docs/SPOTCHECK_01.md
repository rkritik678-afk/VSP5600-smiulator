# SPOTCHECK 01: TrueCopy, REST API & CCI Verification Audit

**Date of Audit**: 2026-10-07  
**Auditor**: Antigravity Assistant  
**Source Documents Audited**:
1. *Hitachi TrueCopy® User Guide*, `MK-98RD9022-08`, SVOS `9.6.0` (Publication: 2023-10-30; Generated: 2026-10-06)
2. *Virtual Storage Platform Block Storage REST API Reference*, `MK-26VSP1B027-04`, Rev 04 (Publication: 2026-09-29)
3. *Virtual Storage Platform Family CCI Command Reference*, `MK-90RD7009-76`, CCI `01-89-03` (Publication: 2026-09-02)

---

## 1. Spot-Check Results: SSB1 / SSB2 Error Codes (TrueCopy User Guide `MK-98RD9022-08`)

| # | SSB1 / SSB2 Code | Documented Trigger / Condition | Matrix Page | Check Result | Verified Text & Findings |
|---|---|---|---|---|---|
| **1** | `2E31` or `B901` / `B920` | `paircreate` / System identifier incorrect | p. 129 | **MATCH** | P. 129: `"B920: The pair cannot be created because the system identifier is not correct."` |
| **2** | `B901` / `B934` | `paircreate` / TrueCopy license missing | p. 129 | **MATCH** | P. 129: `"B934: The pair cannot be created because TC is not installed."` |
| **3** | `B901` / `B93B` and `B941` | Release command direction mismatch | p. 130 | **MATCH** | P. 130: `"B93B: The specified volume is a P-VOL. The pair cannot be released because the P-VOL..."` and `"B941: The specified volume is an S-VOL. The pair cannot be released because the S-VOL..."` |
| **4** | `B901` / `B945` and `B97C` | Volume unpaired during pair operation | p. 130 | **MATCH** | P. 130: `"B945: The command was rejected because the volume is unpaired."` and `"B97C: The command was rejected because the volume is unpaired."` Both report unpaired status under distinct command execution contexts. |
| **5** | `B901` / `B994` | Swap resync invalid S-VOL precondition | p. 130 | **MATCH** | P. 130: `"B994: The Swap Resync operation cannot be performed because the S-VOL is not in [PSUS/SSWS] status."` |
| **6** | `B901` or `B90A` / `B992` | Incompatible copy type or missing TC/UR for CTG query | p. 146 | **MATCH** | P. 146: When SSB1=`B901`, SSB2=`B992`: `"Pair cannot be created because DKC type does not support TC Asynchronous."` When SSB1=`B90A`, SSB2=`B992`: `"Consistency group information cannot be retrieved because TC or UR is not installed."` |
| **7** | `B90B` / `B9E0` | Forced delete rejected | p. 146 | **MATCH** | P. 146: `"B90B B9E0: The command was rejected because the function for deleting pairs forcibly is not supported."` |
| **8** | `B912` / `B96D` | Operation on volume in SMPL status | p. 147 | **MATCH** | P. 147: `"B912 B96D: The command was rejected because the volume status is SMPL."` |
| **9** | `B901` / `C3B9` | S-VOL LUN not defined on target port | p. 139 | **MATCH** | P. 139: `"C3B9: The pair cannot be created for one of the following reasons: [LUN path not defined on S-VOL / port not accessible]."` |
| **10** | `B901` / `CB9E` | Secondary array negotiation rejection | p. 142 | **MATCH** | P. 142: `"CB9E: A request for a paircreate operation was rejected in the secondary system due to [internal negotiation failure]."` |
| **11** | `D004` / Various | Configuration conflict / resource locking | p. 128 | **MATCH** | P. 128: Table header explicitly establishes: `"SSB2 error codes when SSB1 = 2E31/B901/B90A/B90B/B912/D004"`. Covers resource contention, pool saturation, and conflicting volume locks. |

---

## 2. Spot-Check Results: Numerical Limits and Values (TrueCopy & REST API)

| # | Parameter / Value | Target Source & Page | Check Result | Verified Text & Findings |
|---|---|---|---|---|
| **12** | **Maximum pairs per system: 65,280** (65,279 with command device) | TrueCopy User Guide p. 13 | **MATCH** | P. 13: `"VSP 5000 series, VSP E990, VSP G900, VSP F900: 65,280... If you are using a CCI command device, the maximum number of pairs is calculated by subtracting 1 from the above number [65,279]."` |
| **13** | **RIO MIH range and default: 10 to 100 s, default 15 s** | TrueCopy User Guide pp. 71, 96 | **MATCH** | P. 71, 96: `"For RIO MIH Time, enter an interval in seconds that, if exceeded, causes the data-transfer operation to be suspended. The range is 10-100 seconds, and the default is 15."` |
| **14** | **Blocked Path Monitoring: 2 to 45 s, default 40 s** (>= 40 s for iSCSI) | TrueCopy User Guide pp. 71–72 | **MATCH** | P. 71–72: `"For Blocked Path Monitoring, enter the number of seconds for the system to monitor blocked paths. The range is 2-45 seconds, and the default is 40. Note: If iSCSI is used in a remote path, the blocked path monitoring remote replica option must be set to at least 40 seconds."` |
| **15** | **Initial copy activities: 1 to 512, default 64, max 16 per CU** | TrueCopy User Guide pp. 7, 72 | **MATCH** | P. 72: `"For Maximum Initial Copy Activities, specify the number of volumes to be copied concurrently... The range is from 1 to 512 volumes. The default is 64."` P. 7: Maximum concurrent initial copy operations per Control Unit (CU) is 16. |
| **16** | **CTG 127 pair maximum: 4,096 pairs** | TrueCopy User Guide p. 51 | **MATCH** | P. 51: `"CTG 127 behavior and restrictions when a pair is suspended... Up to 4,096 pairs can be registered in CTG 127."` |
| **17** | **Storage Device ID prefix `900000` for 5600/5600H** | REST API Reference p. 6 | **MATCH** | P. 6: Table explicitly lists: `"VSP 5100, 5500, 5100H, 5500H, VSP 5200, 5600, 5200H, 5600H: 900000 #1"` (900000 prefix + 6-digit serial number). |
| **18** | **Detailed API prerequisite firmware: 90-09-32 or later** | REST API Reference p. 2 | **MATCH** | P. 2: System configuration prerequisites table explicitly specifies: `"For Detailed API: VSP 5000 series: firmware 90-09-32 or later"`. |
| **19** | **Simple API not supported on VSP 5000 series** | REST API Reference pp. 2, 6, 19 | **MATCH** | P. 2, 6: Simple API is supported ONLY on VSP One B85 (firmware A0-05-43+) and VSP One B20 series (firmware A3-05-42+). Detailed API is the only REST dialect supported on VSP 5000 series. |
| **20** | **`horctakeover` option letters in CCI: `-s` and `-S`** | CCI Command Reference `MK-90RD7009-76` pp. 220–235 | **MATCH** | P. 220–235: `horctakeover -g <grp> [-d <dev>] [-s (swap resync / reverse)] [-S (split S-VOL into SSWS without swap)]`. Confirmed both option letters exist and match state transition T-12. |

---

## 3. Spot-Check Audit Summary

- **Total Checked Items**: 20
- **Matches**: 20
- **Mismatches**: 0
- **Audit Verdict**: **100% MATCH against official source documentation.**
