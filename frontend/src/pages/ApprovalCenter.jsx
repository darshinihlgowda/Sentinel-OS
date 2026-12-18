import { useEffect, useState } from "react";
import { CheckCircle, CheckSquare, Clock, FileWarning, Info, ShieldAlert, XCircle } from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

function formatRemaining(expiresAt) {
  const diffSec = Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000);
  if (diffSec <= 0) return "Expired";
  const mins = Math.floor(diffSec / 60);
  const secs = diffSec % 60;
  return `${mins}m ${secs}s`;
}

export default function ApprovalCenter() {
  const { approvals, authenticated, refreshAll, setAuthModalOpen } = useSentinel();
  const [filter, setFilter] = useState("PENDING");
  const [selectedId, setSelectedId] = useState(null);
  const [notes, setNotes] = useState({});
  const [error, setError] = useState("");
  const [, setTick] = useState(0);

  useEffect(() => {
    const timer = setInterval(() => setTick((t) => t + 1), 1000);
    return () => clearInterval(timer);
  }, []);

  const visibleApprovals = approvals.filter((a) =>
    filter === "ALL" ? true : a.status === filter
  );
  const activeDetail =
    approvals.find((a) => a.id === selectedId) || visibleApprovals[0] || null;

  const handleDecision = async (id, approve) => {
    setError("");
    try {
      if (approve) {
        await sentinelApi.approveRequest(id, notes[id] || "");
      } else {
        await sentinelApi.rejectRequest(id, notes[id] || "");
      }
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <CheckSquare className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Review Approvals</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to approve or reject sensitive agent operations.
        </p>
        <button
          type="button"
          onClick={() => setAuthModalOpen(true)}
          className="mt-4 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow"
        >
          Authenticate Control Plane
        </button>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Human Approval Center</h1>
          <p className="mt-1 text-xs text-slate-400">
            Single-use, action-hash-bound approvals with strict TTL expiration and replay protection.
          </p>
        </div>

        <div className="flex flex-wrap gap-1 rounded-xl border border-slate-800 bg-[#080B14] p-1 text-xs">
          {["PENDING", "ALL", "APPROVED", "CONSUMED", "REJECTED", "EXPIRED"].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setFilter(tab)}
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                filter === tab
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          <ShieldAlert className="h-4 w-4 text-rose-400" />
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          {visibleApprovals.length === 0 ? (
            <div className="glass-card flex flex-col items-center justify-center py-14 text-center">
              <Clock className="h-9 w-9 text-slate-600" />
              <p className="mt-3 text-sm font-medium text-slate-300">
                No {filter === "ALL" ? "" : filter.toLowerCase()} approval requests.
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Sensitive writes or deletes requested by agents pause here automatically.
              </p>
            </div>
          ) : (
            visibleApprovals.map((item) => (
              <div
                key={item.id}
                onClick={() => setSelectedId(item.id)}
                className={`glass-card-hover cursor-pointer p-5 ${
                  activeDetail?.id === item.id ? "border-blue-500/45 shadow-glow" : ""
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-slate-400">{item.id}</span>
                      <span className="text-sm font-semibold text-white">{item.agent_name}</span>
                      <StatusBadge value={item.risk_level} />
                      <StatusBadge value={item.status} />
                    </div>
                    <p className="mt-1.5 text-xs text-slate-300">
                      Action:{" "}
                      <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-violet-300">
                        {item.tool_name}
                      </code>{" "}
                      on{" "}
                      <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-blue-300">
                        {item.resource}
                      </code>
                    </p>
                  </div>

                  <div className="text-right font-mono text-[11px] text-slate-400">
                    <div>{new Date(item.created_at).toLocaleTimeString()}</div>
                    {item.status === "PENDING" && (
                      <div className="mt-0.5 text-amber-300">
                        Expires in: {formatRemaining(item.expires_at)}
                      </div>
                    )}
                  </div>
                </div>

                {item.status === "PENDING" && (
                  <div
                    className="mt-4 flex flex-wrap items-center justify-end gap-2.5 border-t border-slate-800/80 pt-3.5"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <input
                      value={notes[item.id] || ""}
                      onChange={(e) => setNotes({ ...notes, [item.id]: e.target.value })}
                      placeholder="Optional reviewer note..."
                      className="min-w-[200px] flex-1 rounded-xl border border-slate-700 bg-[#080B14] px-3 py-1.5 text-xs text-white"
                    />
                    <button
                      type="button"
                      onClick={() => handleDecision(item.id, false)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3.5 py-2 text-xs font-semibold text-rose-200 hover:bg-rose-500/25"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDecision(item.id, true)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
                    >
                      <CheckCircle className="h-3.5 w-3.5" />
                      Approve Once
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <div className="glass-card h-fit p-5">
          <div className="flex items-center gap-2 border-b border-slate-800/80 pb-3">
            <FileWarning className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold text-white">Why Approval Is Required</h2>
          </div>

          {activeDetail ? (
            <div className="mt-4 space-y-4 text-xs">
              <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3.5">
                <div className="flex items-center gap-1.5 font-semibold text-amber-200">
                  <Info className="h-3.5 w-3.5" />
                  Risk &amp; Policy Rationale
                </div>
                <p className="mt-1.5 leading-relaxed text-slate-200">{activeDetail.reason}</p>
              </div>

              <div>
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                  Bound Arguments
                </p>
                <pre className="mt-1.5 overflow-x-auto rounded-xl border border-slate-800 bg-[#080B14] p-3 font-mono text-[11px] text-slate-300">
                  {activeDetail.arguments_json}
                </pre>
              </div>

              <div>
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                  SHA-256 Action Hash (Anti-Tamper)
                </p>
                <p className="mt-1 break-all rounded-xl border border-slate-800 bg-[#080B14] p-3 font-mono text-[11px] text-blue-300">
                  {activeDetail.action_hash}
                </p>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-xs text-slate-500">
              Select an approval request to inspect its cryptographic action hash and rationale.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
