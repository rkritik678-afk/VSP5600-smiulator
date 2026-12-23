import { useQuery } from "@tanstack/react-query";
import { arrayRestApi, simApi, traineeApi } from "./client";
import { apiConfig } from "./config";
import type {
  AlertRecord,
  ArrayInfo,
  AuditRecord,
  ClockState,
  DrivesResponse,
  FaultRecord,
  HardwareComponentTree,
  HostGroupItem,
  HostModesCatalog,
  HostSimulatorState,
  JournalResponse,
  LocalCopyPairResponse,
  OperationalHealthReport,
  OverviewSummary,
  PerformanceSnapshot,
  PortItem,
  QuorumResponse,
  RemoteMirrorCopyPairResponse,
  ScenarioSummary,
  SimEventRecord,
  SnapshotResponse,
  StorageTopology,
  TrainingSession,
  UserRecord,
  UvmOverviewResponse,
  VolumeMigrationOverviewResponse,
} from "./types";

const sid = () => apiConfig.storageDeviceId;

export const qk = {
  overview: ["trainee", "overview"] as const,
  arrayInfo: ["trainee", "array-info"] as const,
  hardware: ["trainee", "hardware"] as const,
  storage: ["trainee", "storage"] as const,
  drives: ["trainee", "drives"] as const,
  ports: ["trainee", "ports"] as const,
  hosts: ["trainee", "hosts"] as const,
  hostModes: ["trainee", "host-modes"] as const,
  uvm: ["trainee", "uvm"] as const,
  migrations: ["trainee", "migrations"] as const,
  hostSim: ["trainee", "host-simulator"] as const,
  monitoring: ["trainee", "monitoring"] as const,
  performance: ["trainee", "performance"] as const,
  alerts: ["trainee", "alerts"] as const,
  sims: ["trainee", "sims"] as const,
  users: ["trainee", "users"] as const,
  audit: ["trainee", "audit"] as const,
  siPairs: ["replication", "si"] as const,
  tiSnaps: ["replication", "ti"] as const,
  remotePairs: ["replication", "remote"] as const,
  journals: ["replication", "journals"] as const,
  quorums: ["replication", "quorums"] as const,
  clock: ["sim", "clock"] as const,
  faults: (activeOnly: boolean) => ["sim", "faults", activeOnly] as const,
  scenarios: ["sim", "scenarios"] as const,
  scenarioDetail: (id: string) => ["sim", "scenarios", id] as const,
  trainingSessions: ["sim", "training"] as const,
};

export function useOverviewQuery() {
  return useQuery<OverviewSummary>({
    queryKey: qk.overview,
    queryFn: () => traineeApi.get("/api/v1/trainee/overview"),
    staleTime: 4000,
    refetchInterval: 8000,
  });
}

export function useArrayInfoQuery() {
  return useQuery<ArrayInfo>({
    queryKey: qk.arrayInfo,
    queryFn: () => traineeApi.get("/api/v1/trainee/array-info"),
    staleTime: 30000,
  });
}

export function useHardwareQuery() {
  return useQuery<HardwareComponentTree>({
    queryKey: qk.hardware,
    queryFn: () => traineeApi.get("/api/v1/trainee/hardware"),
    staleTime: 6000,
  });
}

export function useStorageQuery() {
  return useQuery<StorageTopology>({
    queryKey: qk.storage,
    queryFn: () => traineeApi.get("/api/v1/trainee/storage"),
    staleTime: 4000,
  });
}

export function usePortsQuery() {
  return useQuery<PortItem[]>({
    queryKey: qk.ports,
    queryFn: () => traineeApi.get("/api/v1/trainee/ports"),
    staleTime: 5000,
  });
}

export function useHostsQuery() {
  return useQuery<HostGroupItem[]>({
    queryKey: qk.hosts,
    queryFn: () => traineeApi.get("/api/v1/trainee/hosts"),
    staleTime: 5000,
  });
}

export function useDrivesQuery() {
  return useQuery<DrivesResponse>({
    queryKey: qk.drives,
    queryFn: () => traineeApi.get("/api/v1/trainee/drives"),
    staleTime: 4000,
  });
}

export function useHostModesQuery() {
  return useQuery<HostModesCatalog>({
    queryKey: qk.hostModes,
    queryFn: () => traineeApi.get("/api/v1/trainee/host-modes"),
    staleTime: 60000,
  });
}

export function useUvmQuery() {
  return useQuery<UvmOverviewResponse>({
    queryKey: qk.uvm,
    queryFn: () => traineeApi.get("/api/v1/trainee/uvm/overview"),
    staleTime: 4000,
  });
}

export function useVolumeMigrationsQuery() {
  return useQuery<VolumeMigrationOverviewResponse>({
    queryKey: qk.migrations,
    queryFn: () => traineeApi.get("/api/v1/trainee/uvm/migrations"),
    staleTime: 3000,
  });
}

export function useHostSimulatorQuery() {
  return useQuery<HostSimulatorState>({
    queryKey: qk.hostSim,
    queryFn: () => traineeApi.get("/api/v1/trainee/host-simulator"),
    staleTime: 5000,
  });
}

export function useMonitoringQuery() {
  return useQuery<OperationalHealthReport>({
    queryKey: qk.monitoring,
    queryFn: () => traineeApi.get("/api/v1/trainee/monitoring"),
    staleTime: 4000,
    refetchInterval: 8000,
  });
}

export function usePerformanceQuery() {
  return useQuery<PerformanceSnapshot>({
    queryKey: qk.performance,
    queryFn: () => traineeApi.get("/api/v1/trainee/performance"),
    staleTime: 4000,
    refetchInterval: 8000,
  });
}

export function useAlertsQuery() {
  return useQuery<AlertRecord[]>({
    queryKey: qk.alerts,
    queryFn: () => traineeApi.get("/api/v1/trainee/alerts"),
    staleTime: 4000,
    refetchInterval: 8000,
  });
}

export function useSimsQuery() {
  return useQuery<SimEventRecord[]>({
    queryKey: qk.sims,
    queryFn: () => traineeApi.get("/api/v1/trainee/sims"),
    staleTime: 6000,
  });
}

export function useUsersQuery() {
  return useQuery<UserRecord[]>({
    queryKey: qk.users,
    queryFn: () => traineeApi.get("/api/v1/trainee/users"),
    staleTime: 10000,
  });
}

export function useAuditQuery() {
  return useQuery<AuditRecord[]>({
    queryKey: qk.audit,
    queryFn: () => traineeApi.get("/api/v1/trainee/audit"),
    staleTime: 5000,
  });
}

export function useSiPairsQuery() {
  return useQuery<LocalCopyPairResponse[]>({
    queryKey: qk.siPairs,
    queryFn: () => arrayRestApi.get(`/v1/objects/storages/${sid()}/local-copypairs`),
    staleTime: 4000,
  });
}

export function useSnapshotsQuery() {
  return useQuery<SnapshotResponse[]>({
    queryKey: qk.tiSnaps,
    queryFn: () => arrayRestApi.get(`/v1/objects/storages/${sid()}/snapshots`),
    staleTime: 4000,
  });
}

export function useRemotePairsQuery() {
  return useQuery<RemoteMirrorCopyPairResponse[]>({
    queryKey: qk.remotePairs,
    queryFn: () => arrayRestApi.get(`/v1/objects/storages/${sid()}/remote-mirror-copypairs`),
    staleTime: 4000,
  });
}

export function useJournalsQuery() {
  return useQuery<JournalResponse[]>({
    queryKey: qk.journals,
    queryFn: () => arrayRestApi.get(`/v1/objects/storages/${sid()}/journals`),
    staleTime: 5000,
  });
}

export function useQuorumsQuery() {
  return useQuery<QuorumResponse[]>({
    queryKey: qk.quorums,
    queryFn: () => arrayRestApi.get(`/v1/objects/storages/${sid()}/quorums`),
    staleTime: 5000,
  });
}

export function useClockQuery() {
  return useQuery<ClockState>({
    queryKey: qk.clock,
    queryFn: () => simApi.get("/sim/v1/clock"),
    staleTime: 2000,
    refetchInterval: 3000,
  });
}

export function useFaultsQuery(activeOnly = true) {
  return useQuery<FaultRecord[]>({
    queryKey: qk.faults(activeOnly),
    queryFn: () => simApi.get(`/sim/v1/faults?active_only=${activeOnly}`),
    staleTime: 3000,
  });
}

export function useScenariosQuery() {
  return useQuery<ScenarioSummary[]>({
    queryKey: qk.scenarios,
    queryFn: () => simApi.get("/sim/v1/scenarios"),
    staleTime: 20000,
  });
}

export function useTrainingSessionsQuery() {
  return useQuery<TrainingSession[]>({
    queryKey: qk.trainingSessions,
    queryFn: () => simApi.get("/sim/v1/training/sessions"),
    staleTime: 5000,
  });
}
