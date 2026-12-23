import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Plus, Settings2, Trash2 } from "lucide-react";
import { useAuditQuery, useOverviewQuery, useUsersQuery } from "@/api/queries";
import { traineeApi } from "@/api/client";
import type { AuditRecord, UserRecord } from "@/api/types";
import { formatSimTime, nowTimeLabel } from "@/lib/format";
import { FolderTabs, SectionHeader, StateMessage } from "@/components/sn/SectionLayout";
import { DataGrid, type GridColumn } from "@/components/sn/DataGrid";
import { StatusPill } from "@/components/sn/StatusDot";
import { ConfirmDialog, WizardDialog } from "@/components/sn/WizardDialog";
import { useConsole, toBackendErrorInfo } from "@/state/console-context";

const BUILTIN_USERS = new Set(["admin", "storage_admin", "view_admin", "security_admin", "trainee"]);

export function UsersAuditPage() {
  const qc = useQueryClient();
  const { pushToast, recordTask } = useConsole();
  const overview = useOverviewQuery();
  const users = useUsersQuery();
  const audit = useAuditQuery();

  const [tab, setTab] = useState<"USERS" | "AUDIT">("USERS");
  const [createOpen, setCreateOpen] = useState(false);
  const [userId, setUserId] = useState("");
  const [role, setRole] = useState("Storage Administrator (Provisioning)");
  const [password, setPassword] = useState("");

  // Edit user dialog
  const [editUser, setEditUser] = useState<UserRecord | null>(null);
  const [editRole, setEditRole] = useState("Storage Operator");
  const [editLocked, setEditLocked] = useState(false);

  const [delUser, setDelUser] = useState<UserRecord | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ReturnType<typeof toBackendErrorInfo> | null>(null);

  if (users.isLoading || audit.isLoading) {
    return (
      <div className="flex flex-1 flex-col min-h-0">
        <SectionHeader title="Users & Audit Log" breadcrumbs={["VSP 5600", "Administration", "Users & Audit Log"]} />
        <StateMessage kind="loading" />
      </div>
    );
  }

  const userRows = users.data ?? [];
  const auditRows = audit.data ?? [];

  const userCols: GridColumn<UserRecord>[] = [
    { key: "user_id", header: "User ID", width: "160px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.user_id}</span> },
    { key: "role", header: "Role", sortable: true, render: (r) => <span>{r.role}</span> },
    { key: "status", header: "Status", width: "100px", render: (r) => <StatusPill status={r.status} /> },
    { key: "permissions", header: "Permissions", render: (r) => <span className="font-mono text-[10px]">{(r.permissions ?? []).join(", ") || "—"}</span> },
    {
      key: "action",
      header: "Actions",
      width: "155px",
      render: (r) => (
        <div className="flex items-center gap-1">
          <button
            type="button"
            className="sn-btn-light h-[19px] text-[10px]"
            onClick={() => {
              setErr(null);
              setEditUser(r);
              setEditRole(r.role);
              setEditLocked(r.status === "LOCKED");
            }}
          >
            <Settings2 className="size-3" /> Edit
          </button>
          {BUILTIN_USERS.has(r.user_id) ? (
            <span className="text-[9.5px] text-[#8d949e] px-1">Built-in</span>
          ) : (
            <button
              type="button"
              className="sn-btn-light h-[19px] text-[10px] text-[#a81c1c]"
              onClick={() => { setErr(null); setDelUser(r); }}
            >
              <Trash2 className="size-3" /> Delete
            </button>
          )}
        </div>
      ),
    },
  ];

  const auditCols: GridColumn<AuditRecord>[] = [
    { key: "timestamp", header: "Sim Time", width: "92px", sortable: true, render: (r) => <span className="font-mono">{formatSimTime(r.timestamp)}</span> },
    { key: "actor", header: "Actor", width: "105px", sortable: true, render: (r) => <span className="font-mono font-semibold">{r.actor}</span> },
    { key: "action", header: "Action / Operation", width: "185px", sortable: true, render: (r) => <span className="font-mono">{r.action ?? r.operation ?? "—"}</span> },
    { key: "result", header: "Result", width: "86px", render: (r) => <StatusPill status={r.result ?? "SUCCESS"} /> },
    { key: "details", header: "Details", render: (r) => <span>{r.details ?? r.resource ?? "—"}</span> },
  ];

  return (
    <div className="flex flex-1 flex-col min-h-0 overflow-hidden">
      <SectionHeader
        title="Users & Security Audit Log"
        breadcrumbs={[`${overview.data?.model ?? "VSP 5600"}`, "Administration", "Users & Audit Log"]}
        lastUpdated={nowTimeLabel()}
        onRefresh={() => { void users.refetch(); void audit.refetch(); }}
      />
      <FolderTabs
        activeId={tab}
        onChange={(id) => setTab(id as "USERS" | "AUDIT")}
        tabs={[
          { id: "USERS", label: "User Accounts", count: userRows.length },
          { id: "AUDIT", label: "Audit Log", count: auditRows.length },
        ]}
      />
      <div className="mx-2 mt-2 border border-[#c9b37e] bg-[#fdf9ef] px-2.5 py-1.5 text-[10.5px] text-[#594318]">
        <strong>Shared-Lab Architecture Notice:</strong> User accounts and roles are managed by the authoritative <code>AuthService</code> with PBKDF2 hashing and RBAC checks on protected mutations. All connected users currently operate on a single shared <code>CanonicalStateTree</code>. Do not treat default demo credentials as production-safe.
      </div>
      <div className="flex-1 min-h-0 flex flex-col p-2">
        {tab === "USERS" ? (
          <DataGrid
            data={userRows}
            columns={userCols}
            getRowId={(r) => r.user_id}
            filterText={(r) => `${r.user_id} ${r.role} ${r.status}`}
            toolbar={
              <button type="button" className="sn-btn sn-btn-primary" onClick={() => { setErr(null); setUserId(""); setPassword(""); setCreateOpen(true); }}>
                <Plus className="size-3" /> Create User
              </button>
            }
          />
        ) : (
          <DataGrid
            data={[...auditRows].reverse()}
            columns={auditCols}
            getRowId={(r) => `${r.timestamp}-${r.actor}-${r.action}-${r.details}`}
            filterText={(r) => `${r.actor} ${r.action ?? ""} ${r.details ?? ""} ${r.result ?? ""}`}
          />
        )}
      </div>

      {/* Create User */}
      <WizardDialog
        open={createOpen}
        title="Create User Account"
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setCreateOpen(false)}
        submitting={busy}
        error={err}
        widthClass="max-w-[440px]"
        finishLabel="Create User"
        onFinish={async () => {
          setBusy(true);
          setErr(null);
          try {
            const res = await traineeApi.post<{ success: boolean; error?: string }>("/api/v1/trainee/users", {
              user_id: userId.trim(),
              role,
              ...(password.trim() ? { password: password.trim() } : {}),
            });
            if (!res.success) {
              setErr({ status: 400, message: res.error || "Failed to create user." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Create User", target: userId.trim(), status: "Completed", message: `Role: ${role}` });
            pushToast("success", "User Created", userId.trim());
            await qc.invalidateQueries();
            setCreateOpen(false);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
        steps={[
          {
            label: "Account Details",
            canProceed: Boolean(userId.trim()),
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-32">User ID</th><td><input className="sn-input w-52 font-mono" value={userId} onChange={(e) => setUserId(e.target.value)} /></td></tr>
                  <tr>
                    <th>Role</th>
                    <td>
                      <select className="sn-select w-52" value={role} onChange={(e) => setRole(e.target.value)}>
                        <option value="Administrator">Administrator</option>
                        <option value="Storage Administrator (Provisioning)">Storage Administrator (Provisioning)</option>
                        <option value="Storage Administrator (View Only)">Storage Administrator (View Only)</option>
                        <option value="Security Administrator (View & Modify)">Security Administrator (View &amp; Modify)</option>
                      </select>
                    </td>
                  </tr>
                  <tr><th>Password (opt)</th><td><input className="sn-input w-52" type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Auto-generated if blank" /></td></tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      {/* Edit User / Role */}
      <WizardDialog
        open={Boolean(editUser)}
        title={`Edit User — ${editUser?.user_id ?? ""}`}
        currentStep={0}
        onStepChange={() => {}}
        onClose={() => setEditUser(null)}
        submitting={busy}
        error={err}
        widthClass="max-w-[440px]"
        finishLabel="Apply Changes"
        onFinish={async () => {
          if (!editUser) return;
          setBusy(true);
          setErr(null);
          try {
            const res = await traineeApi.put<{ success: boolean; error?: string }>(
              `/api/v1/trainee/users/${encodeURIComponent(editUser.user_id)}`,
              { role: editRole, is_locked: editLocked }
            );
            if (!res.success) {
              setErr({ status: 400, message: res.error || "Failed to update user." });
              return;
            }
            recordTask({ interface: "TRAINEE", operation: "Edit User", target: editUser.user_id, status: "Completed", message: `Role: ${editRole}, Locked: ${editLocked}` });
            pushToast("success", "User Updated", `${editUser.user_id} → ${editRole}`);
            await qc.invalidateQueries();
            setEditUser(null);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
        steps={[
          {
            label: "Role & Status",
            content: (
              <table className="sn-summary-table text-[11px]">
                <tbody>
                  <tr><th className="w-32">User ID</th><td className="font-mono font-semibold">{editUser?.user_id}</td></tr>
                  <tr>
                    <th>Role</th>
                    <td>
                      <select className="sn-select w-56" value={editRole} onChange={(e) => setEditRole(e.target.value)}>
                        <option value="Administrator">Administrator</option>
                        <option value="Storage Administrator (Provisioning)">Storage Administrator (Provisioning)</option>
                        <option value="Storage Administrator (View Only)">Storage Administrator (View Only)</option>
                        <option value="Security Administrator (View & Modify)">Security Administrator (View &amp; Modify)</option>
                      </select>
                    </td>
                  </tr>
                  <tr>
                    <th>Account Lock</th>
                    <td>
                      <label className="inline-flex items-center gap-2 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={editLocked}
                          disabled={editUser?.user_id === "admin"}
                          onChange={(e) => setEditLocked(e.target.checked)}
                        />
                        <span>Locked (prevents login)</span>
                      </label>
                    </td>
                  </tr>
                </tbody>
              </table>
            ),
          },
        ]}
      />

      <ConfirmDialog
        open={Boolean(delUser)}
        title="Delete User Account"
        description="Remove this account from the simulator user list."
        targetLabel={delUser?.user_id}
        confirmLabel="Delete User"
        submitting={busy}
        error={err}
        onCancel={() => { setDelUser(null); setErr(null); }}
        onConfirm={async () => {
          if (!delUser) return;
          setBusy(true);
          try {
            const res = await traineeApi.delete<{ success: boolean; error?: string }>(`/api/v1/trainee/users/${encodeURIComponent(delUser.user_id)}`);
            if (!res.success) {
              setErr({ status: 400, message: res.error || "Failed to delete user" });
              return;
            }
            pushToast("success", "User Removed", delUser.user_id);
            await qc.invalidateQueries();
            setDelUser(null);
          } catch (e) {
            setErr(toBackendErrorInfo(e));
          } finally {
            setBusy(false);
          }
        }}
      />
    </div>
  );
}
