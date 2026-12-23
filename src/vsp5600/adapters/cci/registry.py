"""Formal CCI Command Registry for VSP 5600 Simulator.

Maintains the authoritative registry of all 51 documented CCI commands,
their syntax, required options, applicability classes, and source documentation.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class CciCommandDefinition:
    """Formal definition of a documented CCI command."""
    cmd_id: str
    feature_id: str
    command_name: str
    action_resource: str
    syntax: str
    required_params: str
    applicability_class: str
    source_doc: str
    source_page: str
    preconditions: str
    state_effects: str
    status: str = "IMPLEMENTED"
    gap_id: Optional[str] = None


class CciCommandRegistry:
    """Authoritative registry for all 51 documented CCI commands."""

    def __init__(self):
        self._commands: Dict[str, CciCommandDefinition] = {}
        self._init_registry()

    def _init_registry(self):
        # ---------------------------------------------------------------------
        # TrueCopy Commands (6 rows: CMD-TC-001 .. CMD-TC-006)
        # ---------------------------------------------------------------------
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-001",
            feature_id="REP-003",
            command_name="paircreate",
            action_resource="tc_pair",
            syntax="paircreate -g <grp> -d <dev> -vl [-f <fence: never|status|data>] [-c <copy_pace>] [-m <mirror>]",
            required_params="-g <grp> -d <dev> -vl",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 94; CCI Cmd Ref p. 110",
            preconditions="LDEVs formatted; remote paths established; TC license active",
            state_effects="P-VOL/S-VOL transition from SMPL to COPY then PAIR",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-002",
            feature_id="REP-003",
            command_name="pairsplit",
            action_resource="tc_pair",
            syntax="pairsplit -g <grp> -d <dev> [-rw] [-m <mirror>]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 98; CCI Cmd Ref p. 126",
            preconditions="Pair in PAIR or COPY status",
            state_effects="P-VOL transitions to PSUS, S-VOL transitions to SSUS (or SSWS if -rw)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-003",
            feature_id="REP-003",
            command_name="pairsplit -S",
            action_resource="tc_pair",
            syntax="pairsplit -g <grp> -d <dev> -S [-f]",
            required_params="-g <grp> -d <dev> -S",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 104; CCI Cmd Ref p. 141",
            preconditions="Target pair exists",
            state_effects="Pair relationship deleted; volumes return to SMPL",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-004",
            feature_id="REP-003",
            command_name="pairresync",
            action_resource="tc_pair",
            syntax="pairresync -g <grp> -d <dev> [-swaps] [-m <mirror>]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 100; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS, SSUS, or PSUE status",
            state_effects="Differential tracks copied; pair transitions to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-005",
            feature_id="REP-003",
            command_name="pairdisplay",
            action_resource="tc_pair",
            syntax="pairdisplay -g <grp> [-d <dev>] -fcxe",
            required_params="-g <grp>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 136; CCI Cmd Ref p. 176",
            preconditions="HORCM instance operational",
            state_effects="None (Read-only status query)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TC-006",
            feature_id="REP-003",
            command_name="horctakeover",
            action_resource="tc_pair",
            syntax="horctakeover -g <grp> -d <dev> [-s|-S]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9022-08 / MK-90RD7009-76",
            source_page="TC Guide p. 18; CCI Cmd Ref p. 220",
            preconditions="S-VOL side accessed; S-VOL in PSUS/SSUS/PSUE",
            state_effects="S-VOL transitions to SSWS; replication direction inverted",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Universal Replicator Commands (11 rows: CMD-UR-001 .. CMD-UR-011)
        # ---------------------------------------------------------------------
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-001",
            feature_id="REP-004",
            command_name="paircreate",
            action_resource="ur_pair",
            syntax="paircreate -g <grp> -d <dev> -vl -m <mirror> [-nocopy] [-f <fence>]",
            required_params="-g <grp> -d <dev> -vl -m <mirror>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 94; CCI Cmd Ref p. 110",
            preconditions="Master & Restore journals registered; remote paths active",
            state_effects="Base copy streams; pair reaches COPY -> PAIR; mirror becomes Active",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-002",
            feature_id="REP-004",
            command_name="pairsplit",
            action_resource="ur_pair",
            syntax="pairsplit -g <grp> -d <dev> [-m <mirror>] [-rw] [-P] [-t <sec>]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 98; CCI Cmd Ref p. 126",
            preconditions="Pair in PAIR, COPY, or PFUL",
            state_effects="Flush/Purge split: P-VOL transitions to PSUS, S-VOL to SSUS (or SSWS if -rw)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-003",
            feature_id="REP-004",
            command_name="pairsplit -S",
            action_resource="ur_pair",
            syntax="pairsplit -g <grp> -d <dev> -S [-m <mirror>] [-f]",
            required_params="-g <grp> -d <dev> -S",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 104; CCI Cmd Ref p. 141",
            preconditions="Target pair exists",
            state_effects="Pair relationship deleted; volume returns to SMPL (5-min cooldown on -f)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-004",
            feature_id="REP-004",
            command_name="pairresync",
            action_resource="ur_pair",
            syntax="pairresync -g <grp> -d <dev> [-m <mirror>] [-swaps]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 100; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS, SSUS, PSUE, or PFUS",
            state_effects="Merges differential bitmaps; copies changed tracks; restores PAIR / Active",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-005",
            feature_id="REP-004",
            command_name="horctakeover",
            action_resource="ur_pair",
            syntax="horctakeover -g <grp> -d <dev> [-swaps]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 18, 210; CCI Cmd Ref p. 220",
            preconditions="S-VOL side accessed; pair split/suspended",
            state_effects="S-VOL transitions to SSWS; restore journal converts to master journal",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-006",
            feature_id="REP-004",
            command_name="raidcom add journal",
            action_resource="journal",
            syntax="raidcom add journal -journal_id <jid 0-255> -ldev_id <ldev>",
            required_params="-journal_id <jid> -ldev_id <ldev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 129; CCI Cmd Ref p. 340",
            preconditions="DP-VOL >= 10GB formatted",
            state_effects="DP-VOL bound to Journal ID as Active (1st) or Reserve (2nd) JNL-VOL",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-007",
            feature_id="REP-004",
            command_name="raidcom modify journal",
            action_resource="journal",
            syntax="raidcom modify journal -journal_id <jid> [-inflow_control <y/n>] [-data_overflow_watch <0-600>] [-cache_mode <e/d>]",
            required_params="-journal_id <jid>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 160, 319; CCI Cmd Ref p. 353",
            preconditions="Journal registered",
            state_effects="Updates Inflow Control, Overflow Watch, Cache Mode parameters",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-008",
            feature_id="REP-004",
            command_name="raidcom get journal",
            action_resource="journal",
            syntax="raidcom get journal [-journal_id <jid>]",
            required_params="none",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 129, 154; CCI Cmd Ref p. 366",
            preconditions="none",
            state_effects="None (Read-only journal status query: JNLS, MU, AP, U%, Q-Marker)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-009",
            feature_id="REP-004",
            command_name="raidcom delete journal",
            action_resource="journal",
            syntax="raidcom delete journal -journal_id <jid>",
            required_params="-journal_id <jid>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 104, 168; CCI Cmd Ref p. 379",
            preconditions="All pairs in journal deleted (mirror status Initial)",
            state_effects="Journal un-registered; JNL-VOLs returned to pool",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-010",
            feature_id="REP-004",
            command_name="raidcom add rcu",
            action_resource="remote_connection",
            syntax="raidcom add rcu -cu_free <serial> <model> <pg_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
            required_params="-cu_free <serial> <model> <pg_id> -mcu_port <p> -rcu_port <p>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 139; CCI Cmd Ref p. 410",
            preconditions="Physical FC/10G-iSCSI link established",
            state_effects="Establishes remote array association and assigns path group ID",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-UR-011",
            feature_id="REP-004",
            command_name="raidcom add rcu_path",
            action_resource="remote_path",
            syntax="raidcom add rcu_path -cu_free <serial> <model> <pg_id> -mcu_port <mcu_port> -rcu_port <rcu_port>",
            required_params="-cu_free <serial> <model> <pg_id> -mcu_port <p> -rcu_port <p>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9023-17 / MK-90RD7009-76",
            source_page="UR Guide p. 140, 258; CCI Cmd Ref p. 426",
            preconditions="Path group exists; <= 8 paths per group",
            state_effects="Adds alternate physical remote path to existing path group",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Global-Active Device Commands (17 rows: CMD-GAD-001 .. CMD-GAD-017)
        # ---------------------------------------------------------------------
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-001",
            feature_id="REP-005",
            command_name="paircreate",
            action_resource="gad_pair",
            syntax="paircreate -g <grp> -d <dev> -vl -jq <qid> [-fg never <ctg_id>] [-f never] [-c <size>]",
            required_params="-g <grp> -d <dev> -vl -jq <qid>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 180-182, 608; CCI Cmd Ref p. 110",
            preconditions="LDEVs formatted; VSM created; remote paths established; Quorum configured",
            state_effects="Creates GAD pair in COPY then PAIR (Mirror RL); host I/O active-active",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-002",
            feature_id="REP-005",
            command_name="pairsplit -r",
            action_resource="gad_pair",
            syntax="pairsplit -g <grp> -d <dev> -r",
            required_params="-g <grp> -d <dev> -r",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 610; CCI Cmd Ref p. 126",
            preconditions="Pair in PAIR status",
            state_effects="Suspends pair from primary site; P-VOL: PSUS/Local, S-VOL: SSUS/Block",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-003",
            feature_id="REP-005",
            command_name="pairsplit -RS",
            action_resource="gad_pair",
            syntax="pairsplit -g <grp> -d <dev> -RS",
            required_params="-g <grp> -d <dev> -RS",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 610; CCI Cmd Ref p. 126",
            preconditions="Pair in PAIR status",
            state_effects="Suspends pair from secondary site; S-VOL: SSWS/Local, P-VOL: PSUS/Block",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-004",
            feature_id="REP-005",
            command_name="pairsplit -S",
            action_resource="gad_pair",
            syntax="pairsplit -g <grp> -d <dev> -S",
            required_params="-g <grp> -d <dev> -S",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 611; CCI Cmd Ref p. 141",
            preconditions="Target GAD pair exists",
            state_effects="Deletes GAD pair; volumes return to SMPL",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-005",
            feature_id="REP-005",
            command_name="pairsplit -SF/-RF",
            action_resource="gad_pair",
            syntax="pairsplit -g <grp> -d <dev> {-SF|-SFV|-RF|-RFV}",
            required_params="-g <grp> -d <dev> {-SF|-RF}",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 611, 614; CCI Cmd Ref p. 141",
            preconditions="Emergency / communication failure",
            state_effects="Forcibly deletes GAD pair on local side (-V enables host access)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-006",
            feature_id="REP-005",
            command_name="pairsplit -iomd",
            action_resource="gad_pair",
            syntax="pairsplit -g <grp> -d <dev> -iomd {local|block}",
            required_params="-g <grp> -d <dev> -iomd <mode>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 615; CCI Cmd Ref p. 126",
            preconditions="Pair in PSUS or PSUE status",
            state_effects="Forcibly modifies volume I/O mode to Local or Block",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-007",
            feature_id="REP-005",
            command_name="pairresync",
            action_resource="gad_pair",
            syntax="pairresync -g <grp> -d <dev> [-fg never <ctg_id>]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 610; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS, SSUS, or PSUE status",
            state_effects="Resynchronizes differential data P-VOL to S-VOL; transitions to PAIR (Mirror RL)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-008",
            feature_id="REP-005",
            command_name="pairresync -swaps",
            action_resource="gad_pair",
            syntax="pairresync -g <grp> -d <dev> -swaps",
            required_params="-g <grp> -d <dev> -swaps",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 610; CCI Cmd Ref p. 156",
            preconditions="Pair in SSWS status",
            state_effects="Resynchronizes differential data S-VOL to P-VOL and swaps roles to PAIR",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-009",
            feature_id="REP-005",
            command_name="pairdisplay",
            action_resource="gad_pair",
            syntax="pairdisplay -g <grp> [-d <dev>] -fxce -CLI",
            required_params="-g <grp>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 608; CCI Cmd Ref p. 176",
            preconditions="HORCM instance operational",
            state_effects="None (Read-only query: returns GAD status / I/O mode L/M L/L B/B / CTG ID)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-010",
            feature_id="REP-005",
            command_name="horctakeover",
            action_resource="gad_pair",
            syntax="horctakeover -g <grp> -d <dev>",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 135; CCI Cmd Ref p. 220",
            preconditions="Secondary site accessed; pair suspended",
            state_effects="Converts S-VOL to SSWS (Local) and assumes primary role",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-011",
            feature_id="REP-005",
            command_name="raidcom add quorum",
            action_resource="quorum",
            syntax="raidcom add quorum -quorum_id <qid> [-ldev_id <ldev>]",
            required_params="-quorum_id <qid>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143, 608; CCI Cmd Ref p. 450",
            preconditions="External storage configured or virtual quorum mode",
            state_effects="Registers Quorum Disk ID (0..31) in storage array",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-012",
            feature_id="REP-005",
            command_name="raidcom modify ldev -quorum_enable",
            action_resource="quorum",
            syntax="raidcom modify ldev -ldev_id <ldev> -quorum_enable <serial> <model> -quorum_id <qid>",
            required_params="-ldev_id <ldev> -quorum_enable <serial> <model> -quorum_id <qid>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143; CCI Cmd Ref p. 460",
            preconditions="External LDEV mapped",
            state_effects="Enables quorum disk witness function on specified external LDEV",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-013",
            feature_id="REP-005",
            command_name="raidcom get quorum",
            action_resource="quorum",
            syntax="raidcom get quorum [-quorum_id <qid>]",
            required_params="none",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143; CCI Cmd Ref p. 465",
            preconditions="none",
            state_effects="None (Read-only query of quorum disk status and timeout)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-014",
            feature_id="REP-005",
            command_name="raidcom modify quorum",
            action_resource="quorum",
            syntax="raidcom modify quorum -quorum_id <qid> -timeout <sec>",
            required_params="-quorum_id <qid> -timeout <sec>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 28, 614; CCI Cmd Ref p. 460",
            preconditions="Quorum disk registered (timeout 2..45s)",
            state_effects="Updates Read Response Guaranteed Time When Quorum Monitoring Stopped",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-015",
            feature_id="REP-005",
            command_name="raidcom map resource",
            action_resource="vsm_resource",
            syntax="raidcom map resource -resource_name <name> -virtual_ldev_id <ldev>",
            required_params="-resource_name <name> -virtual_ldev_id <ldev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143; CCI Cmd Ref p. 480",
            preconditions="VSM resource group exists",
            state_effects="Maps virtual LDEV ID to Virtual Storage Machine",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-016",
            feature_id="REP-005",
            command_name="raidcom unmap resource",
            action_resource="vsm_resource",
            syntax="raidcom unmap resource -resource_name <name> -virtual_ldev_id <ldev>",
            required_params="-resource_name <name> -virtual_ldev_id <ldev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143; CCI Cmd Ref p. 480",
            preconditions="Virtual LDEV mapped to VSM",
            state_effects="Unmaps virtual LDEV ID / releases GAD reserve attribute",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-GAD-017",
            feature_id="REP-005",
            command_name="raidcom modify ldev -alua",
            action_resource="ldev_config",
            syntax="raidcom modify ldev -ldev_id <ldev> -alua {enable|disable}",
            required_params="-ldev_id <ldev> -alua <mode>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9024-19 / MK-90RD7009-76",
            source_page="GAD Guide p. 143; CCI Cmd Ref p. 460",
            preconditions="LDEV exists; host multipathing supports ALUA",
            state_effects="Enables or disables ALUA asymmetrical port states on GAD volume",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # Thin Image Commands (8 rows: CMD-TI-001 .. CMD-TI-008)
        # ---------------------------------------------------------------------
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-001",
            feature_id="REP-002",
            command_name="raidcom add snapshot",
            action_resource="snapshot",
            syntax="raidcom add snapshot -ldev_id <pvol> <svol> -pool <pool_id> [-snapshotgroup <name>] [-snap_mode <mode>]",
            required_params="-ldev_id <pvol> <svol> -pool <pool_id>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 104; CCI Cmd Ref p. 568",
            preconditions="Pool created; LDEVs formatted; TI license active",
            state_effects="Creates snapshot pair in PAIR status; allocates cache mgmt devices",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-002",
            feature_id="REP-002",
            command_name="raidcom modify snapshot",
            action_resource="snapshot",
            syntax="raidcom modify snapshot -snapshotgroup <name> -snapshot_data {create|split|clone|resync|restore}",
            required_params="-snapshotgroup <name> -snapshot_data <action>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 107; CCI Cmd Ref p. 574",
            preconditions="Snapshot pair in valid status",
            state_effects="Splits to PSUS, initiates clone to PSUS(SP), or restores to COPY(RS-R)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-003",
            feature_id="REP-002",
            command_name="raidcom delete snapshot",
            action_resource="snapshot",
            syntax="raidcom delete snapshot -snapshotgroup <name> [-ldev_id <pvol> <svol>]",
            required_params="-snapshotgroup <name>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 116; CCI Cmd Ref p. 580",
            preconditions="Snapshot pair exists",
            state_effects="Deletes snapshot pair; frees unshared pool pages; returns to SMPL",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-004",
            feature_id="REP-002",
            command_name="raidcom map snapshot",
            action_resource="snapshot",
            syntax="raidcom map snapshot -ldev_id <pvol> <svol> [-snapshotgroup <name>]",
            required_params="-ldev_id <pvol> <svol>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 110; CCI Cmd Ref p. 572",
            preconditions="Snapshot data exists in pool",
            state_effects="Assigns S-VOL to unassigned snapshot data",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-005",
            feature_id="REP-002",
            command_name="raidcom unmap snapshot",
            action_resource="snapshot",
            syntax="raidcom unmap snapshot -ldev_id <pvol> <svol>",
            required_params="-ldev_id <pvol> <svol>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 113; CCI Cmd Ref p. 582",
            preconditions="Snapshot pair has assigned S-VOL",
            state_effects="Releases S-VOL assignment while preserving snapshot data in pool",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-006",
            feature_id="REP-002",
            command_name="raidcom get snapshot",
            action_resource="snapshot",
            syntax="raidcom get snapshot [-ldev_id <ldev#> | -snapshotgroup <name>] [-key opt]",
            required_params="none",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 60, 176; CCI Cmd Ref p. 584",
            preconditions="none",
            state_effects="None (Returns snapshot pair list / tree status / pool usage)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-007",
            feature_id="REP-002",
            command_name="paircreate -snapshot",
            action_resource="snapshot",
            syntax="paircreate -g <grp> -d <dev> -snapshot [-split]",
            required_params="-g <grp> -d <dev> -snapshot",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 176; CCI Cmd Ref p. 110",
            preconditions="V-VOL mapped as S-VOL",
            state_effects="Creates TI pair via in-band command device",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-TI-008",
            feature_id="REP-002",
            command_name="pairresync -restore",
            action_resource="snapshot",
            syntax="pairresync -g <grp> -d <dev> -restore",
            required_params="-g <grp> -d <dev> -restore",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9020-16 / MK-90RD7009-76",
            source_page="TI Guide p. 176; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS status",
            state_effects="Restores snapshot data from S-VOL to P-VOL (COPY RS-R -> PAIR)",
            status="IMPLEMENTED"
        ))

        # ---------------------------------------------------------------------
        # ShadowImage Commands (9 rows: CMD-SI-001 .. CMD-SI-009)
        # ---------------------------------------------------------------------
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-001",
            feature_id="REP-001",
            command_name="paircreate",
            action_resource="si_pair",
            syntax="paircreate -g <grp> -d <dev> -m grp|dontcare|manual [<MU#>] [-c <pace>] [-split] [-fq normal|quick]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110-111; CCI Cmd Ref p. 110",
            preconditions="Volumes unassigned (SMPL); matching capacity/emulation",
            state_effects="SMPL -> COPY(PD)/COPY -> PAIR (or PSUS if -split)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-002",
            feature_id="REP-001",
            command_name="pairsplit",
            action_resource="si_pair",
            syntax="pairsplit -g <grp> -d <dev> [-m <MU#>] [-C <pace>] [-fq normal|quick]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110-111; CCI Cmd Ref p. 126",
            preconditions="Pair in PAIR status",
            state_effects="Steady: COPY(SP) -> PSUS; Quick: PSUS(SP) -> PSUS",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-003",
            feature_id="REP-001",
            command_name="pairsplit -E",
            action_resource="si_pair",
            syntax="pairsplit -g <grp> -d <dev> [-m <MU#>] -E",
            required_params="-g <grp> -d <dev> -E",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110; CCI Cmd Ref p. 126",
            preconditions="Pair in COPY, PAIR, or PSUS status",
            state_effects="Transitions to PSUE status; differential tracking active",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-004",
            feature_id="REP-001",
            command_name="pairsplit -S",
            action_resource="si_pair",
            syntax="pairsplit -g <grp> -d <dev> [-m <MU#>] -S",
            required_params="-g <grp> -d <dev> -S",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110; CCI Cmd Ref p. 141",
            preconditions="Pair in PAIR, PSUS, or PSUE status (not PSUS(SP))",
            state_effects="SMPL(PD) -> SMPL; deallocates pair and differential tables",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-005",
            feature_id="REP-001",
            command_name="pairresync",
            action_resource="si_pair",
            syntax="pairresync -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-fq normal|quick]",
            required_params="-g <grp> -d <dev>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110-111; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS or PSUE status",
            state_effects="Normal: COPY(RS) -> PAIR; Quick: PAIR (background delta)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-006",
            feature_id="REP-001",
            command_name="pairresync -restore",
            action_resource="si_pair",
            syntax="pairresync -g <grp> -d <dev> [-m <MU#>] [-c <pace>] [-fq normal|quick] -restore",
            required_params="-g <grp> -d <dev> -restore",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110-111; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS or PSUE status; P-VOL offline; L1 pair only",
            state_effects="Steady: COPY(RS-R) -> PAIR; Quick: PAIR (background reverse)",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-007",
            feature_id="REP-001",
            command_name="pairresync -swaps",
            action_resource="si_pair",
            syntax="pairresync -g <grp> -d <dev> [-m <MU#>] -swaps",
            required_params="-g <grp> -d <dev> -swaps",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 110, 178; CCI Cmd Ref p. 156",
            preconditions="Pair in PSUS or PSUE status; SOM 1 enabled",
            state_effects="Swaps P-VOL and S-VOL volume roles; pair remains in PSUS/PSUE",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-008",
            feature_id="REP-001",
            command_name="pairdisplay",
            action_resource="si_pair",
            syntax="pairdisplay -g <grp> -d <dev> [-m <MU#>] -fc",
            required_params="-g <grp>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 76, 82; CCI Cmd Ref p. 176",
            preconditions="HORCM instance running with valid configuration",
            state_effects="Returns pair state (PAIR, PSUS, COPY, RCPY, PSUE), sync rate, MU#",
            status="IMPLEMENTED"
        ))
        self._register(CciCommandDefinition(
            cmd_id="CMD-SI-009",
            feature_id="REP-001",
            command_name="pairevtwait",
            action_resource="si_pair",
            syntax="pairevtwait -g <grp> -d <dev> -s <status> -t <sec>",
            required_params="-g <grp> -d <dev> -s <status> -t <sec>",
            applicability_class="FAMILY-5000",
            source_doc="MK-98RD9021-16 / MK-90RD7009-76",
            source_page="SI Guide p. 96; CCI Cmd Ref p. 195",
            preconditions="HORCM instance operational",
            state_effects="Blocks script execution until pair reaches specified status or timeout",
            status="IMPLEMENTED"
        ))

    def _register(self, cmd: CciCommandDefinition):
        self._commands[cmd.cmd_id] = cmd

    def get_command(self, cmd_id: str) -> Optional[CciCommandDefinition]:
        return self._commands.get(cmd_id)

    def list_commands(self) -> List[CciCommandDefinition]:
        return list(self._commands.values())

    @property
    def total_count(self) -> int:
        return len(self._commands)
