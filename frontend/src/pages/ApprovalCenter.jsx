import { useState } from "react";
import { CheckCircle, Clock, FileWarning, Info, XCircle } from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function ApprovalCenter() {
  const { approvals, decideApproval } = useSentinel();
  const [filter, setFilter] = useState("PENDING");
  const [selectedId, setSelectedId] = useState(approvals[0]?.id || null);

  const visibleApprovals = approvals.filter((a) =>
    filter === "ALL" ? true : a.status === filter
  );
  const activeDetail =
    approvals.find((a) => a.id === selectedId) || visibleApprovals[0] || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Approval Center</h1>
          <p className="mt-1 text-xs text-slate-400">
            Sensitive agent mutations pause here until a human reviewer verifies intent.
          </p>
        </div>

        <div className="flex flex-wrap gap-1 rounded-xl border border-slate-800 bg-[#080B14] p-1 text-xs">
          {["PENDING", "ALL", "APPROVED", "REJECTED"].map((tab) => (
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

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Queue List */}
        <div className="space-y-4 xl:col-span-2">
          {visibleApprovals.length === 0 ? (
            <div className="glass-card flex flex-col items-center justify-center py-14 text-center">
              <Clock className="h-9 w-9 text-slate-600" />
              <p className="mt-3 text-sm font-medium text-slate-300">
                No {filter.toLowerCase()} approval requests.
              </p>
              <p className="mt-1 text-xs text-slate-500">
                All sensitive actions in this queue have been resolved.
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
                      <span className="text-sm font-semibold text-white">{item.agentName}</span>
                      <StatusBadge value={item.riskLevel} />
                      <StatusBadge value={item.status} />
                    </div>
                    <p className="mt-1.5 text-xs text-slate-300">
                      Action:{" "}
                      <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-violet-300">
                        {item.action}
                      </code>{" "}
                      on{" "}
                      <code className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-blue-300">
                        {item.resource}
                      </code>
                    </p>
                  </div>

                  <div className="text-right font-mono text-[11px] text-slate-400">
                    <div>{item.requestedAt}</div>
                    <div className="mt-0.5 text-amber-300">TTL: {item.expiresIn}</div>
                  </div>
                </div>

                {item.status === "PENDING" && (
                  <div
                    className="mt-4 flex flex-wrap justify-end gap-2.5 border-t border-slate-800/80 pt-3.5"
                    onClick={(e) => e.stopPropagation()}
                  >
                    <button
                      type="button"
                      onClick={() => decideApproval(item.id, false)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/15 px-3.5 py-2 text-xs font-semibold text-rose-200 hover:bg-rose-500/25"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                    <button
                      type="button"
                      onClick={() => decideApproval(item.id, true)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
                    >
                      <CheckCircle className="h-3.5 w-3.5" />
                      Approve
                    </button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Detailed Explanation Side Panel */}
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
                  Policy Explanation
                </div>
                <p className="mt-1.5 leading-relaxed text-slate-200">
                  {activeDetail.whyRequired}
                </p>
              </div>

              <div className="space-y-2 rounded-xl border border-slate-800 bg-[#080B14] p-3.5">
                <div className="flex justify-between">
                  <span className="text-slate-500">Approval ID</span>
                  <span className="font-mono text-slate-200">{activeDetail.id}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Agent</span>
                  <span className="font-medium text-white">{activeDetail.agentName}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Resource</span>
                  <span className="font-mono text-blue-300">{activeDetail.resource}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Risk Level</span>
                  <StatusBadge value={activeDetail.riskLevel} />
                </div>
              </div>

              <div>
                <p className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
                  Action Payload Preview
                </p>
                <pre className="mt-1.5 overflow-x-auto rounded-xl border border-slate-800 bg-[#080B14] p-3 font-mono text-[11px] text-slate-300">
                  {activeDetail.argumentsPreview}
                </pre>
              </div>
            </div>
          ) : (
            <p className="mt-4 text-xs text-slate-500">
              Select an approval request to inspect its risk rationale and bound payload.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
