// ─── Trainee UI Read Models (aligned with src/vsp5600/adapters/rest/trainee.py) ──

export interface OverviewSummary {
  model: string;
  serial: number;
  overall_status: string;
  clock_time: number;
  ldev_count: number;
  pool_count: number;
  port_count: number;
  active_alerts: number;
  subsystems: {
    hardware?: string;
    storage?: string;
    connectivity?: string;
    replication?: string;
    [key: string]: string | undefined;
  };
}

export interface ArrayInfo {
  model: string;
  serial: number;
  microcode: string;
  svp: string;
}

export interface HardwareNode {
  node_id: string;
  status: string;
  psu_count: number;
  fan_count: number;
}

export interface DriveBox {
  box_id: string;
  slot_count: number;
  drive_count: number;
  status: string;
}

export interface HardwareComponent {
  component_id: string;
  component_type: "CHASSIS" | "CONTROLLER_NODE" | "DRIVE_BOX" | "DRIVE" | string;
  parent_id: string | null;
  chassis_id: number;
  slot_id: string | null;
  status: string;
  led_state: string;
  is_fru: boolean;
  details?: {
    family?: string;
    capacity_bytes?: number;
    parity_group_id?: string | null;
    [key: string]: unknown;
  };
}

export interface HardwareComponentTree {
  chassis_count: number;
  nodes: HardwareNode[];
  drive_boxes: DriveBox[];
  components: HardwareComponent[];
}

export interface StoragePool {
  pool_id: number;
  pool_name: string;
  pool_type: string;
  total_capacity_bytes: number;
  used_capacity_bytes: number;
  usage_rate: number;
  warning_threshold: number;
  depletion_threshold: number;
  status: string;
  backing_parity_group_ids?: string[];
  bound_ldev_count?: number;
}

export interface ParityGroup {
  parity_group_id: string;
  raid_level: string;
  layout?: string;
  drive_type: string;
  total_capacity_bytes: number;
  available_capacity_bytes: number;
  drive_count: number;
  drive_ids?: string[];
  clpr_id?: number;
  resource_group_id?: number;
  bound_ldev_count?: number;
  status: string;
}

export interface PhysicalDriveRecord {
  drive_id: string;
  box_id: string;
  slot_number: number;
  family: string;
  capacity_bytes: number;
  status: string;
  parity_group_id: string | null;
  is_spare: boolean;
  is_available: boolean;
}

export interface DrivesResponse {
  drives: PhysicalDriveRecord[];
  raid_layouts: Record<string, Record<string, number>>;
  total: number;
  available: number;
}

export interface LdevRecord {
  ldev_id: number;
  ldev_name?: string;
  capacity_blocks: number;
  capacity_bytes: number;
  status: string;
  pool_id?: number | null;
  parity_group_id?: string | null;
  emulation_type: string;
  num_ports?: number;
  is_command_device?: boolean;
  is_pool_vol?: boolean;
  is_external?: boolean;
  external_mapping_id?: string | null;
  clpr_id?: number;
}

export interface ResourceGroupRecord {
  id: number;
  name: string;
  ldev_ids: number[];
}

export interface VsmInstanceRecord {
  vsm_id: number;
  vsm_name: string;
  serial: number;
}

export interface StorageTopology {
  pools: StoragePool[];
  parity_groups: ParityGroup[];
  ldevs: LdevRecord[];
  resource_groups: ResourceGroupRecord[];
  vsm_instances: VsmInstanceRecord[];
}

export interface PortItem {
  port_id: string;
  protocol: string;
  speed?: string;
  speed_gbps: number;
  status: string;
  wwn: string;
  port_attribute?: string;
  port_security_enabled?: boolean;
  fabric_mode?: boolean;
  connection_type?: string;
  host_group_count: number;
}

export interface InitiatorWwnStatus {
  wwn: string;
  status: "Logged In" | "Logged Out" | string;
  is_logged_in: boolean;
  connectivity_state: string;
  total_paths: number;
  connected_paths: number;
  reason: string;
}

export interface HostGroupItem {
  port_id: string;
  port_state?: string;
  host_group_id: number;
  host_group_name: string;
  host_mode: string;
  host_mode_options?: number[];
  initiator_wwns: string[];
  initiator_statuses?: InitiatorWwnStatus[];
  login_status?: "Logged In" | "Logged Out" | string;
  lun_mappings: Array<{ lun_id: number; ldev_id: number }>;
}

export interface HostModesCatalog {
  host_modes: Array<{ code: string; name: string; description: string; supported_hmos: number[] }>;
  host_mode_options: Array<{ hmo_id: number; name: string; description: string; applicable_modes: string[] }>;
  sop_presets: Array<{ label: string; sop_code: string; sim_mode: string; recommended_hmos: number[] }>;
  note: string;
}

// ─── Universal Volume Manager (UVM) Models (rd703312.pdf) ─────────────────────

export interface ExternalTargetPort {
  port_id: string;
  wwn: string;
  speed_gbps: number;
  discovered: boolean;
}

export interface ExternalStorageSystem {
  system_id: string;
  vendor: string;
  model: string;
  serial_number: string;
  display_name: string;
  path_mode: "Single" | "Multi" | "APLB" | string;
  status: string;
  target_ports: ExternalTargetPort[];
  is_generic: boolean;
  path_group_count: number;
  mapped_volume_count: number;
}

export interface ExternalPath {
  path_id: string;
  local_port_id: string;
  external_system_id: string;
  external_wwn: string;
  priority: number;
  status: string;
  q_depth: number;
  io_timeout_sec: number;
  path_blockade_watch_sec: number;
  path_group_id?: number;
  path_group_name?: string;
  external_display_name?: string;
}

export interface ExternalPathGroup {
  path_group_id: number;
  name: string;
  external_system_id: string;
  paths: ExternalPath[];
  status: string;
  top_path: string | null;
  path_count: number;
}

export interface ExternalVolumeSource {
  ext_vol_id: string;
  external_system_id: string;
  lun_id: number;
  name: string;
  capacity_bytes: number;
  capacity_blocks: number;
  wwn: string;
  is_mapped: boolean;
  mapped_ldev_id: number | null;
  is_command_device: boolean;
  is_management_lu: boolean;
}

export interface MappedExternalVolume {
  mapping_id: string;
  exg_id: string;
  ext_vol_id: string;
  external_system_id: string;
  path_group_id: number;
  ldev_id: number | null;
  ldev_hex: string | null;
  emulation_type: string;
  capacity_bytes: number;
  capacity_blocks: number;
  clpr_id: number;
  cache_mode_enabled: boolean;
  inflow_control_enabled: boolean;
  load_balance_mode: string;
  mp_blade: string;
  path_mode: string;
  status: string;
  is_command_device: boolean;
  write_mode_summary: string;
  host_lu_path_count: number;
  host_io_ready: boolean;
  mapped_at: number;
}

export interface UvmPolicies {
  allow_simultaneous_ldev_creation: boolean;
  use_external_system_config: boolean;
  base_emulation_type: string;
  num_ldevs_per_ext_vol: number;
  clpr_id: number;
  cache_mode_enabled: boolean;
  inflow_control_enabled: boolean;
  load_balance_mode: string;
  mp_blade: string;
}

export interface UvmOverviewResponse {
  summary: {
    external_system_count: number;
    external_volume_count: number;
    external_path_count: number;
    external_path_group_count: number;
    external_volume_capacity_bytes: number;
    local_external_port_count: number;
  };
  systems: ExternalStorageSystem[];
  path_groups: ExternalPathGroup[];
  paths: ExternalPath[];
  discovered_volumes: ExternalVolumeSource[];
  mapped_volumes: MappedExternalVolume[];
  default_policies: UvmPolicies;
  local_external_ports: PortItem[];
  allowed_emulations: string[];
  allowed_mp_blades: string[];
  simulation_notice: string;
}

// ─── Volume Migration Models (External -> Internal) ──────────────────────────

export interface MigrationSourceVolume {
  ldev_id: number;
  ldev_hex: string;
  ldev_name: string;
  mapping_id: string;
  ext_vol_id: string;
  external_system_id: string;
  external_system_name: string;
  system_status: string;
  capacity_bytes: number;
  status: string;
  ldev_status: string;
  host_lu_path_count: number;
  eligible: boolean;
  ineligible_reason: string | null;
}

export interface MigrationDestinationVolume {
  ldev_id: number;
  ldev_hex: string;
  ldev_name: string;
  capacity_bytes: number;
  pool_id: number | null;
  pool_name: string;
  parity_group_id: string | null;
  status: string;
  host_lu_path_count: number;
  eligible: boolean;
  ineligible_reason: string | null;
}

export interface VolumeMigrationTask {
  task_id: string;
  source_ldev_id: number;
  source_ldev_hex: string;
  source_mapping_id: string;
  source_ext_vol_id: string;
  source_external_system_id: string;
  source_external_system_name: string;
  dest_ldev_id: number;
  dest_ldev_hex: string;
  dest_pool_id: number | null;
  dest_pool_name: string;
  dest_parity_group_id: string | null;
  capacity_bytes: number;
  status: "Pending" | "In Progress" | "Completed" | "Failed" | string;
  progress_pct: number;
  start_time: number;
  completion_time: number | null;
  result_summary: string;
  error_message: string | null;
}

export interface VolumeMigrationOverviewResponse {
  source_volumes: MigrationSourceVolume[];
  destination_volumes: MigrationDestinationVolume[];
  migrations: VolumeMigrationTask[];
  summary: {
    eligible_sources: number;
    total_sources: number;
    eligible_destinations: number;
    total_destinations: number;
    active_count: number;
    completed_count: number;
    failed_count: number;
  };
  simulation_notice: string;
}

export interface HostSimulatorHost {
  host_id: string;
  host_name: string;
  os_type: string;
  hbas: Array<{
    hba_id: string;
    port_wwn: string;
    wwn?: string;
    status: string;
    login_status?: string;
    connectivity_state?: string;
    reason?: string;
  }>;
  paths: Array<{
    path_id: string;
    port_id: string;
    ldev_id: number;
    status: string;
    is_preferred: boolean;
  }>;
  multipath_status: string;
  login_status?: string;
  visible_devices_count: number;
}

export interface HostSimulatorState {
  hosts: HostSimulatorHost[];
}

export interface AlertRecord {
  alert_id: string;
  alert_type: string;
  severity: "INFO" | "WARNING" | "CRITICAL" | string;
  resource_type: string;
  resource_id: string;
  message: string;
  triggered_at: number;
  cleared_at?: number | null;
  is_active: boolean;
  is_acknowledged: boolean;
  source_sim_code?: string | null;
  metadata?: Record<string, unknown>;
}

export interface ComponentHealthSummary {
  subsystem: string;
  status: string;
  total_resources: number;
  healthy_resources: number;
  degraded_resources: number;
  failed_resources: number;
  issues: string[];
}

export interface OperationalHealthReport {
  system_status: string;
  simulation_time: number;
  hardware: ComponentHealthSummary;
  storage: ComponentHealthSummary;
  connectivity: ComponentHealthSummary;
  replication: ComponentHealthSummary;
  active_faults_count: number;
  active_alerts_count: number;
  active_alerts: AlertRecord[];
  recent_events_count: number;
}

export interface PerformanceSample {
  simulation_time: number;
  workload_profile: string;
  read_iops: number;
  write_iops: number;
  total_iops: number;
  read_throughput_mbps: number;
  write_throughput_mbps: number;
  total_throughput_mbps: number;
  avg_latency_ms: number;
  cache_utilization_pct: number;
  pool_utilization_pct: number;
  active_queue_depth: number;
  online_ports: number;
  mapped_luns: number;
  degradation_factors: string[];
}

export interface PerformanceSnapshot {
  classification: string;
  disclaimer: string;
  workload: {
    profile: string;
    read_ratio: number;
    block_size_kb: number;
    queue_depth: number;
    base_iops_per_lun: number;
    description: string;
  };
  current: PerformanceSample;
  history: PerformanceSample[];
  history_capacity: number;
  supported_profiles: string[];
}

export interface SimEventRecord {
  event_id?: string;
  event_type?: string;
  severity?: string;
  simulation_time?: number;
  timestamp?: number;
  source_component?: string;
  resource_id?: string;
  sim_code?: string | null;
  refcode?: string;
  message?: string;
  description?: string;
  [key: string]: unknown;
}

export interface UserRecord {
  user_id: string;
  role: string;
  status: string;
  permissions?: string[];
}

export interface AuditRecord {
  timestamp: number;
  actor: string;
  action?: string;
  operation?: string;
  details?: string;
  resource?: string;
  result?: string;
}

export interface CciExecResponse {
  exit_code: number;
  stdout: string;
  stderr: string;
  success: boolean;
}

// ─── Array REST Models (aligned with src/vsp5600/adapters/rest/app.py) ──────────

export interface JobResponse {
  jobId: number;
  status: string;
  affectedResources?: string[];
  error?: Record<string, unknown> | null;
}

export interface LocalCopyPairResponse {
  localCopyPairId: string;
  pvolLdevId: number;
  svolLdevId: number;
  muNumber: number;
  status: string;
  copyOperation: string;
  syncRate: number;
  consistencyGroupId?: number | null;
}

export interface SnapshotResponse {
  snapshotId: number;
  pvolLdevId: number;
  svolLdevId: number | null;
  poolId: number;
  status: string;
  snapshotGroupName?: string | null;
  muNumber: number;
  pairType: string;
  concordanceRate: number;
}

export interface RemoteMirrorCopyPairResponse {
  remoteMirrorCopyPairId: string;
  copyType: "TC" | "UR" | "GAD" | string;
  pvolLdevId: number;
  remoteStorageDeviceId: string;
  svolLdevId: number;
  status: string;
  syncRate?: number;
  fenceLevel?: string | null;
  journalId?: number | null;
  quorumId?: number | null;
  ioMode?: string | null;
}

export interface JournalResponse {
  journalId: number;
  status: string;
  inflowControl: boolean;
  dataOverflowWatch: number;
  journalVolumeCount: number;
  utilizationRate: number;
}

export interface QuorumResponse {
  quorumId: number;
  status: string;
  timeoutSeconds: number;
  externalLdevId?: number | null;
}

// ─── Simulation Control Models (aligned with /sim/v1/*) ─────────────────────────

export interface ClockState {
  current_time: number;
  step_count: number;
}

export interface AdvanceClockResponse {
  current_time: number;
  step_count: number;
  executed_tasks_count: number;
}

export interface FaultRecord {
  fault_id: string;
  fault_type: string;
  domain: string;
  target_type: string;
  target_id: string;
  severity: string;
  state: string;
  trigger_time: number;
  duration?: number | null;
  cleared_at?: number | null;
  recovery_type?: string;
  propagated_effects?: string[];
  description?: string;
  scenario_id?: string | null;
}

export interface ScenarioObjective {
  objective_id: string;
  title: string;
  description: string;
  evaluation_type: string;
  target_resource?: string | null;
  points: number;
  is_critical: boolean;
  completed: boolean;
  evaluation_notes?: string | null;
}

export interface ScenarioSummary {
  scenario_id: string;
  version?: string;
  title?: string;
  name?: string;
  description: string;
  difficulty?: string;
  documentation_reference?: string;
  classification?: string;
  objectives?: ScenarioObjective[];
  timeline?: Array<{
    time_offset_seconds: number;
    action_type: string;
    payload: Record<string, unknown>;
    executed?: boolean;
  }>;
  allowed_actions?: string[];
  forbidden_actions?: string[];
}

export interface TrainingScoreBreakdown {
  objective_score: number;
  max_objective_score: number;
  recovery_score: number;
  diagnostic_accuracy_score: number;
  action_penalty: number;
  time_bonus: number;
  total_score: number;
  explanation: string[];
}

export interface TrainingSession {
  session_id: string;
  scenario_id: string;
  trainee_id: string;
  status: string;
  start_sim_time: number;
  end_sim_time?: number | null;
  initial_state_hash?: string;
  final_state_hash?: string | null;
  action_count: number;
  violations_count: number;
  evidence_count?: number;
  score?: TrainingScoreBreakdown | null;
}

export interface SimSnapshotPayload {
  snapshot_id?: string;
  schema_version?: string | number;
  timestamp?: number;
  description?: string;
  state_hash?: string;
  [key: string]: unknown;
}

// ─── WebSocket Event Envelope ───────────────────────────────────────────────────

export type WsConnectionStatus =
  | "CONNECTED"
  | "CONNECTING"
  | "RESYNCHRONIZING"
  | "DISCONNECTED"
  | "VERSION_MISMATCH";

export interface WsEventEnvelope {
  version?: number;
  topic: string;
  event_type: string;
  timestamp: number;
  payload: Record<string, unknown>;
}

// ─── Client Session Task History Entry ──────────────────────────────────────────

export interface ConsoleTaskEntry {
  id: string;
  timestamp: string;
  interface: "REST" | "CCI" | "SIM" | "TRAINEE";
  operation: string;
  target: string;
  status: "Completed" | "Failed" | "Running";
  jobId?: number;
  message: string;
  error?: BackendErrorInfo;
}

export interface BackendErrorInfo {
  status: number;
  message: string;
  errorType?: string;
  ssb1?: string;
  ssb2?: string;
  detailCode?: string;
  resource?: string;
  operation?: string;
  rawBody?: string;
}
