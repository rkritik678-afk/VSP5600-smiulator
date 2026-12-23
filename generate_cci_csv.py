import os, csv

os.makedirs('docs/inventory', exist_ok=True)

cci_rows = [
    {
        "Command": "paircreate",
        "Syntax": "paircreate -g <grp> -d <dev> -vl -m <mirror> [-nocopy] [-f <fence>]",
        "Options_Parameters": "-g <group> -d <device> -vl (VSP/open volume) -m <mirror_id 0-3> [-nocopy (create pair relationship without initial data copy)] [-f <fence>]",
        "Valid_Pair_States": "SMPL",
        "Output_Description": "Creates UR pair and initiates initial base journal data copy streaming to S-VOL. P-VOL state changes to COPY, S-VOL state changes to COPY, Mirror state changes to Active.",
        "Documented_Errors": "EAA6 (Capacity exceeded), EAB6 (MCU bitmap unavailable), EAB7 (MCU extended shared memory missing), EAB8 (RCU bitmap unavailable), EAB9 (RCU extended shared memory missing), EB2D (UR shared memory missing), EB30 (Invalid mirror ID), EB4F (Timer type mismatch), EB50 (S-VOL invalid/protected), EB5E (S-VOL already paired), EB60 (Capacity mismatch), EB6E (UR license missing MCU), EB5F (UR license missing RCU)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 94-97, 261, 282-286; MK-90RD7009-76 pp. 110-125",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "pairsplit",
        "Syntax": "pairsplit -g <grp> -d <dev> [-m <mirror>] [-rw] [-P] [-t <timeout>]",
        "Options_Parameters": "-g <group> -d <device> [-m <mirror_id>] [-rw (Secondary Volume Write enable)] [-P (Purge mode: discard un-restored journals)] [-t <timeout_sec>]",
        "Valid_Pair_States": "PAIR, COPY, PFUL",
        "Output_Description": "Splits UR pair. In Flush mode (default), drains master journal to restore journal before splitting to PSUS. In Purge mode (-P), splits immediately to PSUS and discards un-restored journals. If -rw specified, S-VOL transitions to SSWS (Read/Write enabled).",
        "Documented_Errors": "EB50 (Volume protected/invalid), EB66 (P-VOL Suspending retry required), SSB 3703 (Remote connection timeout)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 7-8, 19-20, 98-100, 200-205; MK-90RD7009-76 pp. 126-140",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "pairsplit -S",
        "Syntax": "pairsplit -g <grp> -d <dev> -S [-m <mirror>] [-f]",
        "Options_Parameters": "-g <group> -d <device> -S (Delete pair) [-m <mirror_id>] [-f (Forced delete: delete locally without remote communication)]",
        "Valid_Pair_States": "PAIR, COPY, PSUS, PSUE, SSUS, SSWS, PFUL, PFUS",
        "Output_Description": "Deletes UR pair and returns volume to SMPL. Normal deletion releases bindings across MCU and RCU. Forced deletion (-f) deletes pair locally and discards pending journals; requires mandatory 5-minute cooldown before re-pairing.",
        "Documented_Errors": "B901 (Invalid mirror ID), B9E0 (Force delete function rejected/unsupported), SSB 3703 (Remote timeout)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 8-9, 104-105, 275, 290, 403; MK-90RD7009-76 pp. 141-155",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "pairresync",
        "Syntax": "pairresync -g <grp> -d <dev> [-m <mirror>] [-swaps]",
        "Options_Parameters": "-g <group> -d <device> [-m <mirror_id>] [-swaps (Swap resync: reverse replication direction)]",
        "Valid_Pair_States": "PSUS, PSUE, SSUS, PFUS (and SSWS for -swaps)",
        "Output_Description": "Resynchronizes split or suspended UR pair using differential track bitmaps. S-VOL sends track bitmap to MCU; MCU merges bitmaps and transfers differential tracks. Re-establishes journal streaming and restores PAIR / Active state.",
        "Documented_Errors": "EAA1 (Pair does not exist), EAAB (Invalid option in 3DC configuration), EAB6/EAB8 (Bitmap unavailable), EB60 (Capacity mismatch), EB61 (Path invalid)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 8, 14, 22, 100-103, 201-208, 283; MK-90RD7009-76 pp. 156-175",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "pairdisplay",
        "Syntax": "pairdisplay -g <grp> [-d <dev>] -fcxe",
        "Options_Parameters": "-g <group> [-d <device>] -fcxe (Format: full configuration, extended status, consistency group info, error info)",
        "Valid_Pair_States": "All (SMPL, COPY, PAIR, PFUL, PSUS, SSUS, PSUE, PFUS, SSWS, HOLD, HOLDING, HLDE)",
        "Output_Description": "Displays detailed pair information including Group name, Device name, Port, Serial#, LDEV#, Pair State, JID, Mirror ID, CTG ID, % Synchronized, and Consistency Status.",
        "Documented_Errors": "EX_INVCMD (Invalid command/group), EX_CMDIOE (HORCM communication error)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 136-137, 145-148; MK-90RD7009-76 pp. 176-198",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "horctakeover",
        "Syntax": "horctakeover -g <grp> -d <dev> [-swaps]",
        "Options_Parameters": "-g <group> -d <device> [-swaps (Reverse resync during takeover)]",
        "Valid_Pair_States": "PSUS, SSUS, PSUE, SSWS",
        "Output_Description": "Executes site failover takeover on S-VOL side. Converts S-VOL to writable SSWS state and swaps journal master/restore roles. If -swaps specified, initiates reverse resync to original P-VOL.",
        "Documented_Errors": "EB66 (P-VOL Suspending detected; retry required), SSB 3703 (Communication timeout)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 17-18, 210-213, 228-231; MK-90RD7009-76 pp. 220-235",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom add journal",
        "Syntax": "raidcom add journal -journal_id <jid 0-255> -ldev_id <ldev>",
        "Options_Parameters": "-journal_id <0-255> -ldev_id <ldev_hex_or_dec>",
        "Valid_Pair_States": "N/A (Journal configuration)",
        "Output_Description": "Registers DP-VOL into specified Journal ID on local storage system. First volume becomes Active JNL-VOL; second volume becomes Reserve JNL-VOL (spare).",
        "Documented_Errors": "00c3 SSB return error, JNL-VOL capacity < 10GB error, unsupported volume attribute error (Data Direct Mapping, capacity saving, deduplication system data)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 31-32, 51-52, 129, 132, 141; MK-90RD7009-76 pp. 340-352",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom modify journal",
        "Syntax": "raidcom modify journal -journal_id <jid> [-inflow_control <y/n>] [-data_overflow_watch <0-600>] [-cache_mode <e/d>] [-timer_type <type>]",
        "Options_Parameters": "-journal_id <0-255> [-inflow_control <y/n>] [-data_overflow_watch <seconds 0-600>] [-cache_mode <e/d>] [-timer_type <type>]",
        "Valid_Pair_States": "N/A (Journal configuration)",
        "Output_Description": "Modifies journal operational parameters. Inflow Control enables host throttling at 80% utilization; Data Overflow Watch sets timeout at 100% full before suspend; Cache Mode controls cache buffering in restore journal.",
        "Documented_Errors": "Standard raidcom error structure, invalid parameter range",
        "Source_Document_Page": "MK-98RD9023-17 pp. 17, 88, 160-162, 319-320, 357; MK-90RD7009-76 pp. 353-365",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom get journal",
        "Syntax": "raidcom get journal [-journal_id <jid>]",
        "Options_Parameters": "[-journal_id <0-255>]",
        "Valid_Pair_States": "N/A (Journal status query)",
        "Output_Description": "Queries journal properties and displays JID, MU (mirror unit 0-3), CTG ID, JNLS (journal status PJNN/SJNN/PJSN/SJSN/PJNF/SJNF/PJSF/SJSF/PJSE/SJSE), AP (path group), U(%) (utilization rate), Q-Marker, Q-CNT, D-SZ(BLK), and registered LDEV numbers.",
        "Documented_Errors": "Standard raidcom error structure",
        "Source_Document_Page": "MK-98RD9023-17 pp. 129, 132, 154, 297; MK-90RD7009-76 pp. 366-378",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom delete journal",
        "Syntax": "raidcom delete journal -journal_id <jid>",
        "Options_Parameters": "-journal_id <0-255>",
        "Valid_Pair_States": "Mirror state Initial (no pairs registered)",
        "Output_Description": "Deletes journal registration and unbinds journal DP-VOLs after all replication pairs in the journal have been deleted.",
        "Documented_Errors": "Journal in use error, active pairs exist error",
        "Source_Document_Page": "MK-98RD9023-17 pp. 104, 168; MK-90RD7009-76 pp. 379-385",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom add rcu",
        "Syntax": "raidcom add rcu -cu_free <remote_serial> <remote_model> <path_grp_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
        "Options_Parameters": "-cu_free <remote_serial 6 digits> <model: R900/etc.> <path_group_id 0-255> -mcu_port <port> -rcu_port <port>",
        "Valid_Pair_States": "N/A (Remote path configuration)",
        "Output_Description": "Configures bi-directional remote storage system connection between MCU and RCU and assigns path group ID (max 64 path groups per storage system).",
        "Documented_Errors": "Remote connection limit exceeded (max 64 arrays), path group limit exceeded (max 64 groups), port protocol mismatch",
        "Source_Document_Page": "MK-98RD9023-17 pp. 28, 30, 139-140; MK-90RD7009-76 pp. 410-425",
        "Applicability": "FAMILY-5000"
    },
    {
        "Command": "raidcom add rcu_path",
        "Syntax": "raidcom add rcu_path -cu_free <remote_serial> <remote_model> <path_grp_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
        "Options_Parameters": "-cu_free <remote_serial> <remote_model> <path_group_id> -mcu_port <port> -rcu_port <port>",
        "Valid_Pair_States": "N/A (Remote path configuration)",
        "Output_Description": "Adds alternate physical remote paths (Fibre Channel or 10-Gbps iSCSI) to an existing path group (max 8 remote paths per path group).",
        "Documented_Errors": "Max paths per path group exceeded (max 8), protocol mismatch within path group (FC and iSCSI cannot mix)",
        "Source_Document_Page": "MK-98RD9023-17 pp. 30, 140, 258; MK-90RD7009-76 pp. 426-435",
        "Applicability": "FAMILY-5000"
    }
]

with open('docs/inventory/cci_commands.csv', 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=[
        "Command", "Syntax", "Options_Parameters", "Valid_Pair_States",
        "Output_Description", "Documented_Errors", "Source_Document_Page", "Applicability"
    ])
    writer.writeheader()
    for r in cci_rows:
        writer.writerow(r)

print("Generated docs/inventory/cci_commands.csv successfully.")
