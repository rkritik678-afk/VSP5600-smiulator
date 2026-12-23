import { X, Server, Terminal, ShieldAlert, Database } from "lucide-react";
import { useConsole } from "@/state/console-context";

export function HelpDialog() {
  const { helpOpen, setHelpOpen } = useConsole();
  if (!helpOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/45 p-4">
      <div className="w-full max-w-[600px] border border-[#25282c] bg-white shadow-2xl">
        <div className="sn-title-bar flex h-8 items-center justify-between px-3 text-white">
          <span className="text-[12px] font-semibold">VSP 5600 Storage Navigator Simulator — Help</span>
          <button
            type="button"
            onClick={() => setHelpOpen(false)}
            className="grid size-5 place-items-center border border-[#5c6169] bg-[#3a3d42] hover:bg-[#b91c1c] cursor-pointer"
          >
            <X className="size-3.5" />
          </button>
        </div>
        <div className="p-4 space-y-3 text-[12px] text-[#22262b] max-h-[75vh] overflow-y-auto sn-scrollbar">
          <p>
            This console is a pure client of the authoritative <strong>Hitachi VSP 5600 Python FastAPI backend</strong>.
            No storage state, metrics, or command responses are simulated in the browser.
          </p>
          <div className="grid gap-2 sm:grid-cols-2">
            <div className="border border-[#d0d5dc] bg-[#f6f7f9] p-2.5">
              <div className="flex items-center gap-1.5 font-semibold mb-1"><Server className="size-3.5 text-[#1f5fb8]" /> Read Models</div>
              <p className="text-[11px] text-[#4e5560]"><code>/api/v1/trainee/*</code> serves overview, hardware, storage, ports, hosts, monitoring, alerts, SIMs, users, and audit logs.</p>
            </div>
            <div className="border border-[#d0d5dc] bg-[#f6f7f9] p-2.5">
              <div className="flex items-center gap-1.5 font-semibold mb-1"><Database className="size-3.5 text-[#1f5fb8]" /> Replication REST</div>
              <p className="text-[11px] text-[#4e5560]"><code>/v1/objects/storages/900001/*</code> manages ShadowImage, Thin Image, TrueCopy, UR, Journals, GAD, and Quorums.</p>
            </div>
            <div className="border border-[#d0d5dc] bg-[#f6f7f9] p-2.5">
              <div className="flex items-center gap-1.5 font-semibold mb-1"><Terminal className="size-3.5 text-[#1f5fb8]" /> CCI &amp; Provisioning</div>
              <p className="text-[11px] text-[#4e5560]"><code>/ws/cci</code> and <code>/api/v1/trainee/cci/exec</code> execute HORCM, <code>raidcom</code>, and Brocade FOS commands.</p>
            </div>
            <div className="border border-[#d0d5dc] bg-[#f6f7f9] p-2.5">
              <div className="flex items-center gap-1.5 font-semibold mb-1"><ShieldAlert className="size-3.5 text-[#b45309]" /> Instructor Mode</div>
              <p className="text-[11px] text-[#4e5560]">Toggle <strong>Instructor</strong> in the top bar to reveal Fault Injection under Simulation &amp; Training.</p>
            </div>
          </div>
          <p className="text-[11px] text-[#5b626c]">
            Tip: Use <strong>General Tasks → Load Practice Lab</strong> in the left rail to seed sample hosts, LUN mappings, SI/TI/TC/UR/GAD pairs, journals, and quorum disks.
          </p>
        </div>
        <div className="flex justify-end border-t border-[#c9cdd3] bg-[#e9ecef] px-3 py-2">
          <button type="button" onClick={() => setHelpOpen(false)} className="sn-btn sn-btn-primary">
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
