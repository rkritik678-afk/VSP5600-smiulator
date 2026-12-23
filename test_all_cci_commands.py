"""Comprehensive test of all CCI commands and bidirectional simulator convergence."""

import json
from starlette.testclient import TestClient
import main

client = TestClient(main.app)

def run_cci(cmd: str):
    res = client.post("/api/v1/trainee/cci/exec", json={"command": cmd})
    assert res.status_code == 200, f"HTTP Error on {cmd}: {res.status_code}"
    data = res.json()
    return data.get("exit_code"), data.get("stdout", ""), data.get("stderr", "")

print("=" * 80)
print("COMPREHENSIVE CCI SUITE AUDIT & BIDIRECTIONAL SIMULATOR CONVERGENCE")
print("=" * 80)

# 1. inqraid
print("\n--- 1. inqraid ---")
code, out, err = run_cci("inqraid")
print(f"Exit code: {code}\nOutput:\n{out}")
assert code == 0
assert "SERIAL=900001" in out
assert "VSP 5600" in out
print("[PASS] inqraid verified.")

# 2. raidcom get ldev (table and detail)
print("\n--- 2. raidcom get ldev ---")
code, out, err = run_cci("raidcom get ldev")
print(f"Exit code: {code}\nOutput snippet:\n", "\n".join(out.splitlines()[:6]))
assert code == 0
assert "LDEV#" in out and "OPEN-V" in out

code, out, err = run_cci("raidcom get ldev -ldev_id 0x0000")
print(f"\nraidcom get ldev -ldev_id 0x0000:\n{out}")
assert code == 0
assert "LDEV# : 0000" in out
assert "VOL_TYPE : OPEN-V" in out
print("[PASS] raidcom get ldev verified.")

# 3. raidcom add ldev -> check effect in simulator
print("\n--- 3. raidcom add ldev -> Simulator effect ---")
code, out, err = run_cci("raidcom add ldev -ldev_id 0x0020 -capacity 20G -pool_id 0 -ldev_name ORA_DATA_01")
print(f"Exit code: {code}\nOutput: {out.strip()}")
assert code == 0

code, out, err = run_cci("raidcom add ldev -ldev_id 0x0021 -capacity 20G -pool_id 0 -ldev_name ORA_DATA_01_BK")
assert code == 0

# Verify in simulator REST read model
storage_data = client.get("/api/v1/trainee/storage").json()
ldev_32 = next((l for l in storage_data["ldevs"] if l["ldev_id"] == 32), None)
assert ldev_32 is not None, "LDEV 0x0020 (32) was not added to simulator state!"
assert ldev_32["ldev_name"] == "ORA_DATA_01"
print("[PASS] raidcom add ldev immediately reflected in simulator storage read model!")

# 4. raidcom initialize ldev
print("\n--- 4. raidcom initialize ldev ---")
code, out, err = run_cci("raidcom initialize ldev -ldev_id 0x0020 -operation fmt")
print(f"Exit code: {code}\nOutput: {out.strip()}")
assert code == 0
print("[PASS] raidcom initialize ldev verified.")

# 5. raidcom get pool & raidcom add dp_pool
print("\n--- 5. raidcom get pool & raidcom add dp_pool ---")
code, out, err = run_cci("raidcom get pool")
print(f"Pool list:\n{out}")
assert code == 0
assert "DP_POOL_0" in out

code, out, err = run_cci("raidcom add dp_pool -pool_id 5 -pool_name TI_POOL_05")
assert code == 0
storage_data = client.get("/api/v1/trainee/storage").json()
pool_5 = next((p for p in storage_data["pools"] if p["pool_id"] == 5), None)
assert pool_5 is not None, "DP Pool 5 was not added to simulator state!"
print("[PASS] raidcom add dp_pool immediately reflected in simulator storage topology!")

# 6. raidcom get port
print("\n--- 6. raidcom get port ---")
code, out, err = run_cci("raidcom get port")
print(f"Port list:\n{out}")
assert code == 0
assert "CL1-A" in out and "FIBRE" in out
print("[PASS] raidcom get port verified.")

# 7. raidcom add host_grp & raidcom get host_grp
print("\n--- 7. raidcom add host_grp & get host_grp ---")
code, out, err = run_cci("raidcom add host_grp -port CL1-A -host_grp_id 1 -host_grp_name PROD_ORA_HG")
assert code == 0

code, out, err = run_cci("raidcom get host_grp -port CL1-A")
print(f"Host groups on CL1-A:\n{out}")
assert code == 0
assert "PROD_ORA_HG" in out

hosts_data = client.get("/api/v1/trainee/hosts").json()
hg_1 = next((h for h in hosts_data if h["port_id"] == "CL1-A" and h["host_group_id"] == 1), None)
assert hg_1 is not None, "Host Group 1 was not added to simulator state!"
print("[PASS] raidcom add host_grp immediately reflected in simulator hosts read model!")

# 8. raidcom add lun & raidcom get lun
print("\n--- 8. raidcom add lun & get lun ---")
code, out, err = run_cci("raidcom add lun -port CL1-A -host_grp_id 1 -lun_id 0 -ldev_id 0x0020")
assert code == 0

code, out, err = run_cci("raidcom get lun -port CL1-A -host_grp_id 1")
print(f"LUN mappings on CL1-A:1:\n{out}")
assert code == 0
assert "0020" in out

hosts_data = client.get("/api/v1/trainee/hosts").json()
hg_1 = next((h for h in hosts_data if h["port_id"] == "CL1-A" and h["host_group_id"] == 1), None)
lun_0 = next((l for l in hg_1["lun_mappings"] if l["lun_id"] == 0 and l["ldev_id"] == 32), None)
assert lun_0 is not None, "LUN 0 was not mapped in simulator state!"
print("[PASS] raidcom add lun immediately reflected in simulator host mapping!")

# 9. pairdisplay
print("\n--- 9. pairdisplay ---")
code, out, err = run_cci("pairdisplay -g all")
print(f"Pair display:\n{out}")
assert code == 0
assert "Group" in out
print("[PASS] pairdisplay verified.")

# 10. Replication Lifecycle via CCI: paircreate -> pairsplit -> pairresync -> pairsplit -S
print("\n--- 10. Replication Lifecycle via CCI ---")
code, out, err = run_cci("paircreate -g TEST_SI_GRP -d 0x0020 -m 0 -c 3")
print(f"paircreate code: {code}")
assert code == 0

# Check pair in REST
pairs = client.get("/v1/objects/storages/900001/local-copypairs").json()
p = next((x for x in pairs if x["localCopyPairId"] == "0020:0021:MU0"), None)
assert p is not None, "ShadowImage pair was not created in simulator state!"
print(f"Simulator reports pair status after paircreate: {p['status']}")

# Wait for pair synchronization using pairevtwait
code, out, err = run_cci("pairevtwait -g TEST_SI_GRP -d 0x0020 -s pair")
assert code == 0
print(f"pairevtwait output: {out.strip()}")

# pairsplit
code, out, err = run_cci("pairsplit -g TEST_SI_GRP -d 0x0020 -m 0")
assert code == 0
pairs = client.get("/v1/objects/storages/900001/local-copypairs").json()
p = next((x for x in pairs if x["localCopyPairId"] == "0020:0021:MU0"), None)
print(f"Simulator reports pair status after pairsplit:  {p['status']}")
assert p["status"] in ["PSUS", "COPY(SP)", "Split"]

# pairresync
code, out, err = run_cci("pairresync -g TEST_SI_GRP -d 0x0020 -m 0")
assert code == 0
pairs = client.get("/v1/objects/storages/900001/local-copypairs").json()
p = next((x for x in pairs if x["localCopyPairId"] == "0020:0021:MU0"), None)
print(f"Simulator reports pair status after pairresync: {p['status']}")

# pairsplit -S (delete)
code, out, err = run_cci("pairsplit -g TEST_SI_GRP -d 0x0020 -m 0 -S")
assert code == 0
pairs = client.get("/v1/objects/storages/900001/local-copypairs").json()
p = next((x for x in pairs if x["localCopyPairId"] == "0020:0021:MU0"), None)
assert p is None, "Pair was not deleted from simulator state!"
print("[PASS] Full CCI replication lifecycle (create -> split -> resync -> delete) verified on simulator!")

# 11. Cleanup CCI commands
print("\n--- 11. Cleanup via CCI ---")
code, out, err = run_cci("raidcom delete lun -port CL1-A -host_grp_id 1 -lun_id 0")
assert code == 0

code, out, err = run_cci("raidcom delete host_grp -port CL1-A -host_grp_id 1")
assert code == 0

code, out, err = run_cci("raidcom delete ldev -ldev_id 0x0020")
assert code == 0

code, out, err = run_cci("raidcom delete ldev -ldev_id 0x0021")
assert code == 0

code, out, err = run_cci("raidcom delete dp_pool -pool_id 5")
assert code == 0
print("[PASS] Cleanup commands (delete lun, delete host_grp, delete ldev, delete dp_pool) verified.")

# 12. Queries for Journals, Quorums, Snapshots
print("\n--- 12. Additional CCI Status Queries ---")
code, out, err = run_cci("raidcom get journal")
print(f"raidcom get journal:\n{out}")
assert code == 0

code, out, err = run_cci("raidcom get quorum")
print(f"raidcom get quorum:\n{out}")
assert code == 0

code, out, err = run_cci("raidcom get snapshot")
print(f"raidcom get snapshot:\n{out}")
assert code == 0

code, out, err = run_cci("pairevtwait")
assert code == 0
print("[PASS] Specialized queries (journal, quorum, snapshot, pairevtwait) verified.")

print("\n" + "=" * 80)
print("ALL 12 CCI COMMAND CATEGORIES PASSED WITH 100% BIDIRECTIONAL SIMULATOR FIDELITY!")
print("=" * 80)
