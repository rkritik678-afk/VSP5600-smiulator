import { useOverviewQuery, useStorageQuery } from "@/api/queries";
import { formatLdevSn, nowTimeLabel } from "@/lib/format";
import { SectionHeader, StateMessage } from "@/components/sn/SectionLayout";
import { Network } from "lucide-react";

export function ResourceGroupsPage() {
  const overview = useOverviewQuery();
  const storage = useStorageQuery();

  if (storage.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Resource Groups & VSM" breadcrumbs={["VSP 5600", "Resource Groups"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }
  if (storage.isError || !storage.data) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Resource Groups & VSM" breadcrumbs={["VSP 5600", "Resource Groups"]} onRefresh={() => void storage.refetch()} />
        <StateMessage kind="error" onRetry={() => void storage.refetch()} />
      </div>
    );
  }

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Resource Groups & Virtual Storage Machines"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "Resource Groups"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => void storage.refetch()}
      />
      <div className="flex-1 overflow-y-auto sn-scrollbar p-2.5 space-y-3">
        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold">
            Resource Groups ({storage.data.resource_groups.length})
          </div>
          <table className="sn-table">
            <thead>
              <tr>
                <th className="w-20">RG ID</th>
                <th className="w-48">Name</th>
                <th>Assigned LDEVs</th>
              </tr>
            </thead>
            <tbody>
              {storage.data.resource_groups.length === 0 ? (
                <tr><td colSpan={3} className="text-center py-6 text-[#8d949e]">No Data</td></tr>
              ) : (
                storage.data.resource_groups.map((rg) => (
                  <tr key={rg.id}>
                    <td className="font-mono font-semibold">{rg.id}</td>
                    <td className="font-medium">{rg.name}</td>
                    <td className="font-mono text-[10px]">
                      {rg.ldev_ids.length === 0 ? "—" : rg.ldev_ids.map(formatLdevSn).join(", ")}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>

        <section className="border border-[#b9bec5] bg-white">
          <div className="sn-title-bar flex h-6 items-center px-2.5 text-white text-[11px] font-semibold">
            Virtual Storage Machines (VSM) ({storage.data.vsm_instances.length})
          </div>
          <table className="sn-table">
            <thead>
              <tr>
                <th className="w-20">VSM ID</th>
                <th>VSM Name</th>
                <th className="w-40">Virtual Serial</th>
              </tr>
            </thead>
            <tbody>
              {storage.data.vsm_instances.length === 0 ? (
                <tr><td colSpan={3} className="text-center py-6 text-[#8d949e]">No Data</td></tr>
              ) : (
                storage.data.vsm_instances.map((v) => (
                  <tr key={v.vsm_id}>
                    <td className="font-mono font-semibold">{v.vsm_id}</td>
                    <td className="font-medium">{v.vsm_name}</td>
                    <td className="font-mono">{v.serial}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </section>
      </div>
    </div>
  );
}

export function ExternalStoragePage() {
  const overview = useOverviewQuery();
  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="External Storage"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"} (S/N:${overview.data?.serial ?? 900001})`, "External Storage"]}
      />
      <div className="p-4">
        <div className="border border-[#c5c9cf] bg-white p-6 max-w-2xl space-y-2">
          <div className="flex items-center gap-2 text-[13px] font-semibold text-[#2d3238]">
            <Network className="size-4 text-[#8f6b32]" />
            External Storage Virtualization Not Populated
          </div>
          <p className="text-[12px] text-[#4e5560] leading-relaxed">
            The current VSP 5600 backend API does not expose external storage system discovery or volume virtualization endpoints. No simulated external arrays are invented or displayed here.
          </p>
        </div>
      </div>
    </div>
  );
}
