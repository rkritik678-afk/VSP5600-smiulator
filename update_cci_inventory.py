import csv, os

os.makedirs('docs/inventory', exist_ok=True)

cci_inventory = [
    # TrueCopy Commands (REP-003)
    {
        "cmd_id": "CMD-TC-001", "feature_id": "REP-003", "command": "paircreate", "action_resource": "tc_pair",
        "options_syntax": "paircreate -g <grp> -d <dev> -vl [-f <fence: never|status|data>] [-c <copy_pace>] [-m <mirror>]",
        "required_params": "-g <grp> -d <dev> -vl", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 94; CCI Cmd Ref p. 110",
        "preconditions": "LDEVs formatted; remote paths established; TC license active", "state_effects": "P-VOL/S-VOL transition from SMPL to COPY then PAIR",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-TC-002", "feature_id": "REP-003", "command": "pairsplit", "action_resource": "tc_pair",
        "options_syntax": "pairsplit -g <grp> -d <dev> [-rw] [-m <mirror>]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 98; CCI Cmd Ref p. 126",
        "preconditions": "Pair in PAIR or COPY status", "state_effects": "P-VOL transitions to PSUS, S-VOL transitions to SSUS (or SSWS if -rw)",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-TC-003", "feature_id": "REP-003", "command": "pairsplit -S", "action_resource": "tc_pair",
        "options_syntax": "pairsplit -g <grp> -d <dev> -S [-f]",
        "required_params": "-g <grp> -d <dev> -S", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 104; CCI Cmd Ref p. 141",
        "preconditions": "Target pair exists", "state_effects": "Pair relationship deleted; volumes return to SMPL",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-TC-004", "feature_id": "REP-003", "command": "pairresync", "action_resource": "tc_pair",
        "options_syntax": "pairresync -g <grp> -d <dev> [-swaps] [-m <mirror>]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 100; CCI Cmd Ref p. 156",
        "preconditions": "Pair in PSUS, SSUS, or PSUE status", "state_effects": "Differential tracks copied; pair transitions to PAIR",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-TC-005", "feature_id": "REP-003", "command": "pairdisplay", "action_resource": "tc_pair",
        "options_syntax": "pairdisplay -g <grp> [-d <dev>] -fcxe",
        "required_params": "-g <grp>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 136; CCI Cmd Ref p. 176",
        "preconditions": "HORCM instance operational", "state_effects": "None (Read-only status query)",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-TC-006", "feature_id": "REP-003", "command": "horctakeover", "action_resource": "tc_pair",
        "options_syntax": "horctakeover -g <grp> -d <dev> [-s|-S]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9022-08 / MK-90RD7009-76", "source_page": "TC Guide p. 18; CCI Cmd Ref p. 220",
        "preconditions": "S-VOL side accessed; S-VOL in PSUS/SSUS/PSUE", "state_effects": "S-VOL transitions to SSWS; replication direction inverted",
        "status": "not_started", "gap_id": ""
    },
    # Universal Replicator Commands (REP-004)
    {
        "cmd_id": "CMD-UR-001", "feature_id": "REP-004", "command": "paircreate", "action_resource": "ur_pair",
        "options_syntax": "paircreate -g <grp> -d <dev> -vl -m <mirror> [-nocopy] [-f <fence>]",
        "required_params": "-g <grp> -d <dev> -vl -m <mirror>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 94; CCI Cmd Ref p. 110",
        "preconditions": "Master & Restore journals registered; remote paths active", "state_effects": "Base copy streams; pair reaches COPY -> PAIR; mirror becomes Active",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-002", "feature_id": "REP-004", "command": "pairsplit", "action_resource": "ur_pair",
        "options_syntax": "pairsplit -g <grp> -d <dev> [-m <mirror>] [-rw] [-P] [-t <sec>]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 98; CCI Cmd Ref p. 126",
        "preconditions": "Pair in PAIR, COPY, or PFUL", "state_effects": "Flush/Purge split: P-VOL transitions to PSUS, S-VOL to SSUS (or SSWS if -rw)",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-003", "feature_id": "REP-004", "command": "pairsplit -S", "action_resource": "ur_pair",
        "options_syntax": "pairsplit -g <grp> -d <dev> -S [-m <mirror>] [-f]",
        "required_params": "-g <grp> -d <dev> -S", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 104; CCI Cmd Ref p. 141",
        "preconditions": "Target pair exists", "state_effects": "Pair relationship deleted; volume returns to SMPL (5-min cooldown on -f)",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-004", "feature_id": "REP-004", "command": "pairresync", "action_resource": "ur_pair",
        "options_syntax": "pairresync -g <grp> -d <dev> [-m <mirror>] [-swaps]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 100; CCI Cmd Ref p. 156",
        "preconditions": "Pair in PSUS, SSUS, PSUE, or PFUS", "state_effects": "Merges differential bitmaps; copies changed tracks; restores PAIR / Active",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-005", "feature_id": "REP-004", "command": "horctakeover", "action_resource": "ur_pair",
        "options_syntax": "horctakeover -g <grp> -d <dev> [-swaps]",
        "required_params": "-g <grp> -d <dev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 18, 210; CCI Cmd Ref p. 220",
        "preconditions": "S-VOL side accessed; pair split/suspended", "state_effects": "S-VOL transitions to SSWS; restore journal converts to master journal",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-006", "feature_id": "REP-004", "command": "raidcom add journal", "action_resource": "journal",
        "options_syntax": "raidcom add journal -journal_id <jid 0-255> -ldev_id <ldev>",
        "required_params": "-journal_id <jid> -ldev_id <ldev>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 129; CCI Cmd Ref p. 340",
        "preconditions": "DP-VOL >= 10GB formatted", "state_effects": "DP-VOL bound to Journal ID as Active (1st) or Reserve (2nd) JNL-VOL",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-007", "feature_id": "REP-004", "command": "raidcom modify journal", "action_resource": "journal",
        "options_syntax": "raidcom modify journal -journal_id <jid> [-inflow_control <y/n>] [-data_overflow_watch <0-600>] [-cache_mode <e/d>]",
        "required_params": "-journal_id <jid>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 160, 319; CCI Cmd Ref p. 353",
        "preconditions": "Journal registered", "state_effects": "Updates Inflow Control, Overflow Watch, Cache Mode parameters",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-008", "feature_id": "REP-004", "command": "raidcom get journal", "action_resource": "journal",
        "options_syntax": "raidcom get journal [-journal_id <jid>]",
        "required_params": "none", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 129, 154; CCI Cmd Ref p. 366",
        "preconditions": "none", "state_effects": "None (Read-only journal status query: JNLS, MU, AP, U%, Q-Marker)",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-009", "feature_id": "REP-004", "command": "raidcom delete journal", "action_resource": "journal",
        "options_syntax": "raidcom delete journal -journal_id <jid>",
        "required_params": "-journal_id <jid>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 104, 168; CCI Cmd Ref p. 379",
        "preconditions": "All pairs in journal deleted (mirror status Initial)", "state_effects": "Journal un-registered; JNL-VOLs returned to pool",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-010", "feature_id": "REP-004", "command": "raidcom add rcu", "action_resource": "remote_connection",
        "options_syntax": "raidcom add rcu -cu_free <serial> <model> <pg_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
        "required_params": "-cu_free <serial> <model> <pg_id> -mcu_port <p> -rcu_port <p>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 139; CCI Cmd Ref p. 410",
        "preconditions": "Physical FC/10G-iSCSI link established", "state_effects": "Establishes remote array association and assigns path group ID",
        "status": "not_started", "gap_id": ""
    },
    {
        "cmd_id": "CMD-UR-011", "feature_id": "REP-004", "command": "raidcom add rcu_path", "action_resource": "remote_path",
        "options_syntax": "raidcom add rcu_path -cu_free <serial> <model> <pg_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
        "required_params": "-cu_free <serial> <model> <pg_id> -mcu_port <p> -rcu_port <p>", "output_format_documented": "yes", "error_codes_documented": "yes",
        "applicability_class": "FAMILY-5000", "evidence_page_naming_5600": "none found",
        "source_doc": "MK-98RD9023-17 / MK-90RD7009-76", "source_page": "UR Guide p. 140, 258; CCI Cmd Ref p. 426",
        "preconditions": "Path group exists; <= 8 paths per group", "state_effects": "Adds alternate physical remote path to existing path group",
        "status": "not_started", "gap_id": ""
    }
]

with open('docs/inventory/cci_commands.csv', 'w', newline='', encoding='utf-8') as f:
    fieldnames = [
        "cmd_id", "feature_id", "command", "action_resource", "options_syntax", "required_params",
        "output_format_documented", "error_codes_documented", "applicability_class",
        "evidence_page_naming_5600", "source_doc", "source_page", "preconditions",
        "state_effects", "status", "gap_id"
    ]
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in cci_inventory:
        writer.writerow(row)

print("docs/inventory/cci_commands.csv updated successfully.")
