import { useMemo, useState } from "react";
import { Eye, FileText, Search, ShieldAlert, ShieldCheck, X } from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function AuditLogs() {
  const {
    auditLogs,
    auditIntegrity,
    agents,
    globalSearch,
    authenticated,
    refreshAll,
    setAuthModalOpen,
  } = useSentinel();
  const [decisionFilter, setDecisionFilter] = useState("ALL");
  const [agentFilter, setAgentFilter] = useState("");
  const [localSearch, setLocalSearch] = useState("");
  const [detailEntry, setDetailEntry] = useState(null);
  const [verifying, setVerifying] = useState(false);

  const filtered = useMemo(() => {
    const q = (localSearch || globalSearch).trim().toLowerCase();
    return auditLogs.filter((row) => {
      const matchesDecision = decisionFilter === "ALL" || row.decision === decisionFilter;
      const matchesAgent = !agentFilter || row.agent_id === agentFilter;
      const matchesSearch =
        !q ||
        (row.agent_name || "").toLowerCase().includes(q) ||
        row.event_type.toLowerCase().includes(q) ||
        (row.resource || "").toLowerCase().includes(q) ||
        row.reason.toLowerCase().includes(q);
      return matchesDecision && matchesAgent && matchesSearch;
    });
  }, [auditLogs, decisionFilter, agentFilter, localSearch, globalSearch]);

  const handleVerifyNow = async () => {
    setVerifying(true);
    try {
      await sentinelApi.verifyAuditChain();
      await refreshAll();
    } finally {
      setVerifying(false);
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <FileText className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Inspect Audit Chain</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to inspect SHA-256 hash-chained records and run integrity verification.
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

  const tampered = Boolean(auditIntegrity?.tampering_detected);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Tamper-Evident Audit Logs</h1>
          <p className="mt-1 text-xs text-slate-400">
            SHA-256 hash-chained log entries guarded by SQLite append-only triggers and external HMAC checkpoints.
          </p>
        </div>

        <button
          type="button"
          disabled={verifying}
          onClick={handleVerifyNow}
          className="inline-flex items-center gap-2 rounded-xl border border-blue-500/40 bg-blue-500/15 px-4 py-2 text-xs font-semibold text-blue-200 hover:bg-blue-500/25 disabled:opacity-50"
        >
          <ShieldCheck className="h-4 w-4" />
          {verifying ? "Verifying Chain..." : "Verify Integrity"}
        </button>
      </div>

      {/* Integrity Banner */}
      {auditIntegrity && (
        <div
          className={`glass-card p-4 text-xs ${
            tampered
              ? "border-rose-500/50 bg-rose-500/15 text-rose-100"
              : "border-emerald-500/35 bg-emerald-500/10 text-emerald-100"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              {tampered ? (
                <ShieldAlert className="h-5 w-5 text-rose-400" />
              ) : (
                <ShieldCheck className="h-5 w-5 text-emerald-400" />
              )}
              <div>
                <p className="font-semibold">
                  {tampered
                    ? "TAMPERING DETECTED IN AUDIT CHAIN"
                    : "Audit Chain & External HMAC Checkpoint Verified"}
                </p>
                <p className="text-[11px] opacity-85">
                  Records verified: {auditIntegrity.verified_records}/{auditIntegrity.total_records} •
                  Triggers: {auditIntegrity.triggers_present ? "Active" : "Missing"} •
                  Checkpoint: {auditIntegrity.checkpoint_verified ? "Valid" : "Mismatch"}
                </p>
              </div>
            </div>
            <StatusBadge value={tampered ? "TAMPERED" : "INTACT"} />
          </div>

          {tampered && auditIntegrity.alerts?.length > 0 && (
            <ul className="mt-3 list-disc space-y-1 pl-5 text-rose-200">
              {auditIntegrity.alerts.map((msg, i) => (
                <li key={i}>{msg}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      {/* Search & Filters */}
      <div className="glass-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={localSearch}
            onChange={(e) => setLocalSearch(e.target.value)}
            placeholder="Search agent, event, resource, or reason..."
            className="w-full rounded-xl border border-slate-800 bg-[#080B14] py-2 pl-9 pr-3 text-xs text-white"
          />
        </div>

        <select
          value={agentFilter}
          onChange={(e) => setAgentFilter(e.target.value)}
          className="rounded-xl border border-slate-800 bg-[#080B14] px-3 py-2 text-xs text-white"
        >
          <option value="">All Agents</option>
          {agents.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>

        <div className="flex flex-wrap gap-1 rounded-xl border border-slate-800 bg-[#080B14] p-1 text-xs">
          {[
            { id: "ALL", label: "All" },
            { id: "ALLOW", label: "Allowed" },
            { id: "DENY", label: "Denied" },
            { id: "PENDING", label: "Approval Required" },
            { id: "INFO", label: "Info" },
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

      {/* Table */}
      <div className="glass-card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800/80 bg-slate-900/40 text-slate-400">
              <tr>
                <th className="px-5 py-3.5 font-medium">Seq</th>
                <th className="px-5 py-3.5 font-medium">Timestamp</th>
                <th className="px-5 py-3.5 font-medium">Agent</th>
                <th className="px-5 py-3.5 font-medium">Event / Action</th>
                <th className="px-5 py-3.5 font-medium">Resource</th>
                <th className="px-5 py-3.5 font-medium">Decision</th>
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
                    <td className="px-5 py-3.5 font-mono text-slate-500">#{row.seq}</td>
                    <td className="whitespace-nowrap px-5 py-3.5 font-mono text-slate-400">
                      {new Date(row.timestamp).toLocaleString()}
                    </td>
                    <td className="px-5 py-3.5 font-medium text-white">
                      {row.agent_name || "System"}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-violet-300">
                      {row.event_type}
                      {row.action ? ` (${row.action})` : ""}
                    </td>
                    <td className="px-5 py-3.5 font-mono text-slate-300">{row.resource || "—"}</td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={row.decision} />
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <button
                        type="button"
                        onClick={() => setDetailEntry(row)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900/70 px-2.5 py-1 text-[11px] font-medium text-slate-200 hover:border-blue-500/40"
                      >
                        <Eye className="h-3 w-3" />
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {detailEntry && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-lg border-slate-700 p-6">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-white">
                  Cryptographic Audit Record (seq #{detailEntry.seq})
                </h3>
                <p className="font-mono text-[11px] text-slate-400">{detailEntry.event_type}</p>
              </div>
              <button type="button" onClick={() => setDetailEntry(null)} className="text-slate-400">
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-4 space-y-3 text-xs">
              <StatusBadge value={detailEntry.decision} />
              <p className="text-slate-200">{detailEntry.reason}</p>
              <div className="rounded-xl border border-slate-800 bg-[#080B14] p-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Previous Hash</p>
                <p className="mt-1 break-all font-mono text-[11px] text-slate-400">
                  {detailEntry.prev_hash}
                </p>
                <p className="mt-2 text-[10px] uppercase tracking-wider text-slate-500">
                  Entry SHA-256 Hash
                </p>
                <p className="mt-1 break-all font-mono text-[11px] text-emerald-300">
                  {detailEntry.entry_hash}
                </p>
              </div>
              <div className="rounded-xl border border-slate-800 bg-[#080B14] p-3">
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Metadata</p>
                <pre className="mt-1 overflow-x-auto font-mono text-[11px] text-blue-300">
                  {detailEntry.metadata_json}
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
