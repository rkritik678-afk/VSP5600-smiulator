"""Verification test for all commands in the Hitachi CCI Command Reference document."""

from vsp5600.core.state import CanonicalStateTree
from vsp5600.core.transaction import TransactionEngine
from vsp5600.adapters.cci.parser import CciAdapter

def test_all_cci_reference_commands():
    from vsp5600.core.clock import SimulationClock
    from vsp5600.core.locking import ResourceLockManager

    state = CanonicalStateTree.create_default()
    clock = SimulationClock(start_time=1700000000.0)
    lock_mgr = ResourceLockManager()
    txn = TransactionEngine(state=state, clock=clock, lock_manager=lock_mgr)
    cci = CciAdapter(txn)

    commands_to_test = [
        # Startup & Shutdown
        ("horcmstart.sh 0", 0, "HORCM inst(0) starts successfully"),
        ("horcmshutdown.sh 0", 0, "HORCM inst(0) stopped"),
        ("svcexe /S=HORCM0", 0, "Registered"),

        # Control & Array Info
        ("horcctl -D", 0, "CMD DEV"),
        ("horcctl -DI", 0, "HORCM Instances"),
        ("horcctl -C", 0, "alternate CMD DEV"),
        ("horcctl -NC TEST_GRP", 0, "TEST_GRP"),
        ("raidqry -l", 0, "VSP 5600"),
        ("raidqry -h", 0, "DKC910I"),
        ("raidqry -r ORA_GRP", 0, "ORA_GRP"),
        ("inqraid", 0, "HORCMINST=0"),

        # Query & Utilities
        ("raidscan -p CL1-A", 0, "CL1-A"),
        ("raidscan -find", 0, "DEVICE FILE"),
        ("raidscan -find inst", 0, "registered with HORCM"),
        ("raidscan -find verify", 0, "ORA_GRP"),
        ("raidscan -pdg /dev/rdsk/c1t0d0", 0, "CL1-A"),
        ("raidar -p CL1-A", 0, "IOPS"),
        ("raidvchkscan -p CL1-A", 0, "PORT"),
        ("raidvchkdsp -g ORA_GRP", 0, "GROUP"),
        ("raidvchkset -g ORA_GRP -vt ORACLE_DBV -vs 512", 0, "protection parameters"),
        ("mkconf", 0, "HORCM_MON"),
        ("rmawk", 0, "Hitachi"),
        ("raidcfg", 0, "confirmed"),

        # Replication Commands
        ("paircreate -g SI_GRP -d dev0 -m 0 -c 15", 0, ""),
        ("pairdisplay -g SI_GRP", 0, "SI_GRP"),
        ("pairvolchk -g SI_GRP", 23, "Volstat is [COPY]"),
        ("pairevtwait -g SI_GRP -s pair -t 30", 0, "Event wait completed"),
        ("pairvolchk -g SI_GRP", 22, "Volstat is [PAIR]"),
        ("paircurchk -g SI_GRP", 0, "CONSISTENT"),
        ("pairmon", 0, "HORCM Pair Monitor"),
        ("pairsyncwait -g SI_GRP -d dev0 -t 30", 0, "synchronization verified"),
        ("pairsplit -g SI_GRP -d dev0", 0, ""),
        ("pairvolchk -g SI_GRP", 32, "Volstat is [PSUS]"),
        ("pairresync -g SI_GRP -d dev0", 0, ""),
        ("pairsplit -g SI_GRP -d dev0 -S", 0, ""),
        ("horctakeover -g GAD_GRP -d dev0", 0, "takeover"),
        ("horctakeoff -g GAD_GRP", 0, "completed"),

        # RAIDCOM Session & Locking
        ("raidcom -login admin password", 0, "Login successful"),
        ("raidcom lock resource -resource_name meta_resource", 0, "locked successfully"),
        ("raidcom get resource", 0, "meta_resource"),
        ("raidcom unlock resource -resource_name meta_resource", 0, "unlocked successfully"),
        ("raidcom -logout", 0, "Logout successful"),

        # RAIDCOM Async Status
        ("raidcom reset command_status", 0, "command status reset"),
        ("raidcom get command_status", 0, "SUCCESS"),
        ("raidcom get error_message", 0, "SSB 0x0000,0x0000"),

        # RAIDCOM Ports & Hosts
        ("raidcom get port", 0, "CL1-A"),
        ("raidcom modify port -port CL1-A -port_speed 32G", 0, "modified successfully"),
        ("raidcom send ping -port CL1-A", 0, "Ping from port"),
        ("raidcom add host_grp -port CL1-A -host_grp_name TEST_HOST_GRP", 0, "created successfully"),
        ("raidcom modify host_grp -port CL1-A 0 -host_mode VMWARE", 0, "host_mode set to VMWARE"),
        ("raidcom get host_grp -port CL1-A", 0, "TEST_HOST_GRP"),
        ("raidcom add hba_wwn -port CL1-A 0 -hba_wwn 10:00:00:00:c9:20:dc:99", 0, "registered to"),
        ("raidcom set hba_wwn -hba_wwn 10:00:00:00:c9:20:dc:99 -wwn_nickname ESXi_Host1", 0, "Nickname"),
        ("raidcom get hba_wwn", 0, "10:00:00:00:c9:20:dc:99"),
        ("raidcom delete hba_wwn -port CL1-A 0 -hba_wwn 10:00:00:00:c9:20:dc:99", 0, "deleted"),
        ("raidcom delete host_grp -port CL1-A -host_grp_id 1", 0, "deleted"),

        # RAIDCOM LDEVs & Parity Groups
        ("raidcom add ldev -ldev_id 0x0100 -pool_id 0 -capacity 50G -ldev_name VOL_ORA_0100", 0, "successfully added"),
        ("raidcom modify ldev -ldev_id 0x0100 -status nml -ldev_name VOL_ORA_0100_RENAMED", 0, "modified successfully"),
        ("raidcom extend ldev -ldev_id 0x0100 -capacity 10G", 0, "extended to"),
        ("raidcom initialize ldev -ldev_id 0x0100 -operation fmt", 0, "formatted/initialized successfully"),
        ("raidcom get ldev -ldev_id 0x0100", 0, "VOL_ORA_0100_RENAMED"),
        ("raidcom get parity_grp", 0, "1-1"),
        ("raidcom add lun -port CL1-A 0 -ldev_id 0x0100 -lun_id 10", 0, "mapped on"),
        ("raidcom get lun -port CL1-A", 0, "0100"),
        ("raidcom delete lun -port CL1-A 0 -lun_id 10", 0, "unmapped from"),
        ("raidcom delete ldev -ldev_id 0x0100", 0, "deleted successfully"),

        # RAIDCOM Pools
        ("raidcom add dp_pool -pool_id 5 -pool_name HDP_POOL_05", 0, "created successfully"),
        ("raidcom add snap_pool -pool_id 6 -pool_name TI_POOL_06", 0, "created successfully"),
        ("raidcom modify pool -pool 5 -user_threshold 75", 0, "modified successfully"),
        ("raidcom rename pool -pool 5 -pool_name HDP_PROD_POOL", 0, "renamed to 'HDP_PROD_POOL'"),
        ("raidcom get pool", 0, "HDP_PROD_POOL"),
        ("raidcom delete pool -pool 5", 0, "deleted successfully"),
        ("raidcom delete pool -pool 6", 0, "deleted successfully"),

        # RAIDCOM Device & Copy Groups
        ("raidcom add device_grp -device_grp_name DG_ORA dev0 -ldev_id 0", 0, "added with"),
        ("raidcom get device_grp", 0, "DG_ORA"),
        ("raidcom add copy_grp -copy_grp_name CG_ORA DG_ORA DG_REMOTE", 0, "registered"),
        ("raidcom get copy_grp", 0, "CG_ORA"),
        ("raidcom delete copy_grp -copy_grp_name CG_ORA", 0, "deleted"),
        ("raidcom delete device_grp -device_grp_name DG_ORA", 0, "deleted"),

        # RAIDCOM Replication & Remote Copy
        ("raidcom add journal -journal_id 10 -ldev_id 0", 0, "configured with"),
        ("raidcom modify journal -journal_id 10 -inflow_control y", 0, "thresholds updated"),
        ("raidcom get journal", 0, "10"),
        ("raidcom delete journal -journal_id 10", 0, "deleted"),
        ("raidcom add quorum -quorum_id 5 -ldev_id 0", 0, "created successfully"),
        ("raidcom get quorum", 0, "5"),
        ("raidcom delete quorum -quorum_id 5", 0, "deleted"),
        ("raidcom add snapshot -ldev_id 0 1 -pool 0 -snapshotgroup TI_BACKUP", 0, "created in pool"),
        ("raidcom modify snapshot -snapshotgroup TI_BACKUP -operation split", 0, "completed"),
        ("raidcom get snapshot", 0, "TI_BACKUP"),
        ("raidcom delete snapshot -snapshotgroup TI_BACKUP", 0, "deleted"),
        ("raidcom add rcu -cu_free 900003 1 1 -mcu_port CL1-A -rcu_port CL2-A", 0, "added successfully"),
        ("raidcom get rcu", 0, "900003"),

        # External Storage, CLPR, Licenses
        ("raidcom discover external_storage -port CL1-A", 0, "Discovered external storage"),
        ("raidcom discover lun -port CL1-A -external_wwn 50060E8012345678", 0, "Discovered 4 external LUNs"),
        ("raidcom get clpr", 0, "CLPR_GLOBAL"),
        ("raidcom get license", 0, "ShadowImage"),

        # Brocade switch diagnostics
        ("switchshow", 0, "Brocade_G620_SAN_A"),
        ("chassisshow", 0, "Chassis Name"),
        ("islshow", 0, "Brocade_G620_SAN_B"),
        ("fabricshow", 0, "The Fabric has 2 switches"),
        ("porterrshow", 0, "frames"),
        ("mapsdb", 0, "Dashboard Information"),
        ("zoneshow", 0, "Production_Fabric_Active"),
        ("version", 0, "Fabric OS"),
        ("uptime", 0, "Up 145 days"),
        ("sensorshow", 0, "Temperature"),
        ("portshow 0", 0, "portIndex: 0"),
        ("nsshow", 0, "The Name Server has"),
    ]

    passed = 0
    for cmd, expected_code, expected_snippet in commands_to_test:
        rc, stdout, stderr = cci.execute_command(cmd)
        combined = stdout + stderr
        assert rc == expected_code, f"Command '{cmd}' expected exit code {expected_code}, got {rc}. Output: {combined}"
        if expected_snippet:
            assert expected_snippet in combined, f"Command '{cmd}' output missing snippet '{expected_snippet}'. Got: {combined}"
        passed += 1

    print(f"\nALL {passed} CCI REFERENCE COMMANDS PASSED WITH 100% ACCURACY!")

if __name__ == "__main__":
    test_all_cci_reference_commands()
