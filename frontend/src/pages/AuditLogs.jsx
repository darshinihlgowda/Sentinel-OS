import { useMemo, useState } from "react";
import { Eye, Search, X } from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function AuditLogs() {
  const { auditLogs, globalSearch } = useSentinel();
  const [decisionFilter, setDecisionFilter] = useState("ALL");
  const [localSearch, setLocalSearch] = useState("");
  const [detailEntry, setDetailEntry] = useState(null);

  const filtered = useMemo(() => {
    const q = (localSearch || globalSearch).trim().toLowerCase();
    return auditLogs.filter((row) => {
      const matchesDecision =
        decisionFilter === "ALL" || row.decision === decisionFilter;
      const matchesSearch =
        !q ||
        row.agent.toLowerCase().includes(q) ||
        row.action.toLowerCase().includes(q) ||
        row.resource.toLowerCase().includes(q) ||
        row.reason.toLowerCase().includes(q);
      return matchesDecision && matchesSearch;
    });
  }, [auditLogs, decisionFilter, localSearch, globalSearch]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-white">Audit Logs</h1>
        <p className="mt-1 text-xs text-slate-400">
          Immutable, searchable history of every autonomous agent request and security verdict.
        </p>
      </div>

      {/* Filters & Search */}
      <div className="glass-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={localSearch}
            onChange={(e) => setLocalSearch(e.target.value)}
            placeholder="Search timestamp, agent, action, resource..."
            className="w-full rounded-xl border border-slate-800 bg-[#080B14] py-2 pl-9 pr-3 text-xs text-white focus:border-blue-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap gap-1 rounded-xl border border-slate-800 bg-[#080B14] p-1 text-xs">
          {[
            { id: "ALL", label: "All" },
            { id: "ALLOWED", label: "Allowed" },
            { id: "DENIED", label: "Denied" },
            { id: "APPROVAL_REQUIRED", label: "Approval Required" },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              onClick={() => setDecisionFilter(tab.id)}
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                decisionFilter === tab.id
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
      </div>

      {/* Audit Table */}
      <div className="glass-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800/80 bg-slate-900/40 text-slate-400">
              <tr>
                <th className="px-5 py-3.5 font-medium">Timestamp</th>
                <th className="px-5 py-3.5 font-medium">Agent</th>
                <th className="px-5 py-3.5 font-medium">Action</th>
                <th className="px-5 py-3.5 font-medium">Resource</th>
                <th className="px-5 py-3.5 font-medium">Decision</th>
                <th className="px-5 py-3.5 font-medium">Risk Level</th>
                <th className="px-5 py-3.5 text-right font-medium">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-10 text-center text-slate-500">
                    No audit records match your filter.
                  </td>
                </tr>
              ) : (
                filtered.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-800/25">
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-slate-400">
                      {row.timestamp}
                    </td>
                    <td className="px-5 py-3.5 font-medium text-white">{row.agent}</td>
                    <td className="px-5 py-3.5 font-mono text-violet-300">{row.action}</td>
                    <td className="px-5 py-3.5 font-mono text-slate-300">{row.resource}</td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={row.decision} />
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={row.riskLevel} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setDetailEntry(row)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900/70 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-blue-500/40"
                      >
                        <Eye className="h-3 w-3" />
                        Details
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Details Modal */}
      {detailEntry && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-lg border-slate-700 p-6">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-white">Audit Event Inspector</h3>
                <p className="font-mono text-[11px] text-slate-400">{detailEntry.id}</p>
              </div>
              <button
                type="button"
                onClick={() => setDetailEntry(null)}
                className="text-slate-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3 text-xs">
              <div className="flex flex-wrap gap-2">
                <StatusBadge value={detailEntry.decision} />
                <StatusBadge value={detailEntry.riskLevel} />
              </div>
              <p className="text-slate-200">{detailEntry.reason}</p>
              <div className="rounded-xl border border-slate-800 bg-[#080B14] p-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Metadata</p>
                <pre className="mt-1 overflow-x-auto font-mono text-[11px] text-blue-300">
                  {JSON.stringify(detailEntry.metadata || {}, null, 2)}
                </pre>
              </div>
            </div>

            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setDetailEntry(null)}
                className="rounded-xl bg-slate-800 px-4 py-2 text-xs font-medium text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
