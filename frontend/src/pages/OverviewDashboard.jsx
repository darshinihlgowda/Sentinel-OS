import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Bot,
  Clock,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function OverviewDashboard() {
  const {
    stats,
    agents,
    auditLogs,
    auditIntegrity,
    securityAlerts,
    monitoring,
    authenticated,
    backendReachable,
    setAuthModalOpen,
  } = useSentinel();

  const activeAgents = agents.filter((a) => a.status === "ACTIVE");
  const revokedAgents = agents.filter((a) => a.status === "REVOKED");
  const byTool = monitoring?.by_tool || [];
  const tampered = Boolean(auditIntegrity?.tampering_detected);

  return (
    <div className="space-y-6">
      {/* Tampering Alert Banner */}
      {tampered && (
        <div className="glass-card flex flex-wrap items-center justify-between gap-4 border-rose-500/50 bg-rose-500/15 p-4 text-xs text-rose-100">
          <div className="flex items-start gap-3">
            <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
            <div>
              <p className="font-bold text-rose-200">SECURITY ALERT: Audit Log Tampering Detected</p>
              <p className="mt-0.5 text-rose-100/90">
                {auditIntegrity.alerts?.[0] || "Cryptographic hash chain or HMAC checkpoint verification failed."}
              </p>
            </div>
          </div>
          <Link
            to="/audit"
            className="rounded-xl border border-rose-400/50 bg-rose-500/20 px-3.5 py-2 font-semibold text-white hover:bg-rose-500/30"
          >
            Inspect Tampered Records →
          </Link>
        </div>
      )}

      {/* Hero Header + Real Security Health Indicator */}
      <div className="glass-card relative overflow-hidden border-slate-800/90 p-6 sm:p-7">
        <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-blue-600/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 left-1/3 h-56 w-56 rounded-full bg-violet-600/15 blur-3xl" />

        <div className="relative flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-[11px] font-medium text-blue-300">
              <Sparkles className="h-3 w-3" />
              SENTINEL OS • ZERO-TRUST AGENT SECURITY LAYER
            </div>
            <h1 className="mt-3 bg-gradient-to-r from-white via-slate-100 to-slate-400 bg-clip-text text-2xl font-bold tracking-tight text-transparent sm:text-3xl">
              Your AI workforce, secured.
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Sentinel controls, risk-scores, and audits every autonomous AI agent tool call
              through a deterministic Policy Enforcement Point (PEP).
            </p>
            <div className="mt-4 flex flex-wrap gap-2.5">
              <Link
                to="/ai-console"
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-glow hover:from-blue-500 hover:to-violet-500"
              >
                <Sparkles className="h-3.5 w-3.5" />
                Launch AI Agent Console
              </Link>
              {!authenticated && (
                <button
                  type="button"
                  onClick={() => setAuthModalOpen(true)}
                  className="inline-flex items-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 px-4 py-2 text-xs font-semibold text-amber-200 hover:bg-amber-500/25"
                >
                  <Lock className="h-3.5 w-3.5" />
                  Connect Admin Token
                </button>
              )}
            </div>
          </div>

          {/* Live Security Health Indicator derived from backend */}
          <div
            className={`flex shrink-0 items-center gap-4 rounded-2xl border px-5 py-4 ${
              tampered
                ? "border-rose-500/40 bg-rose-500/10"
                : backendReachable
                ? "border-emerald-500/30 bg-emerald-500/10 shadow-glow-emerald"
                : "border-slate-700 bg-slate-900/60"
            }`}
          >
            <div
              className={`flex h-12 w-12 items-center justify-center rounded-xl border ${
                tampered
                  ? "border-rose-400/40 bg-rose-500/20"
                  : "border-emerald-400/40 bg-emerald-500/20"
              }`}
            >
              {tampered ? (
                <ShieldAlert className="h-6 w-6 text-rose-300" />
              ) : (
                <ShieldCheck className="h-6 w-6 text-emerald-300" />
              )}
            </div>
            <div>
              <span
                className={`text-xs font-semibold uppercase tracking-wider ${
                  tampered ? "text-rose-300" : "text-emerald-300"
                }`}
              >
                {tampered
                  ? "Integrity Compromised"
                  : authenticated
                  ? "Audit Chain Intact"
                  : backendReachable
                  ? "Kernel Online"
                  : "Backend Offline"}
              </span>
              <p className="mt-0.5 font-mono text-xl font-bold text-white">
                {authenticated
                  ? `${auditIntegrity?.verified_records ?? 0} / ${auditIntegrity?.total_records ?? 0} Verified`
                  : backendReachable
                  ? "Auth Required"
                  : "Unreachable"}
              </p>
              <p className="text-[11px] text-slate-300/80">
                {authenticated
                  ? `HMAC Checkpoint: ${auditIntegrity?.checkpoint_verified ? "Valid" : "Mismatch"}`
                  : "Authenticate to stream live metrics"}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 4 Real Statistic Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Registered Agents"
          value={authenticated ? stats.registered_agents : "—"}
          subtitle={`${stats.active_agents} active • ${revokedAgents.length} revoked`}
          icon={Bot}
          accent="blue"
        />
        <StatCard
          title="Total Tool Requests"
          value={authenticated ? stats.total_tool_requests : "—"}
          subtitle={`${stats.allowed_requests} executed via PEP`}
          icon={Activity}
          accent="purple"
        />
        <StatCard
          title="Threats Blocked"
          value={authenticated ? stats.blocked_requests : "—"}
          subtitle="Denied by RBAC / Risk Engine"
          icon={ShieldAlert}
          accent="rose"
        />
        <StatCard
          title="Pending Approvals"
          value={authenticated ? stats.pending_approvals : "—"}
          subtitle="Awaiting human review"
          icon={Clock}
          accent="amber"
        />
      </div>

      {/* Real Chart + Fleet Status */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="glass-card p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Gateway Decisions by Tool</h2>
              <p className="text-xs text-slate-400">
                Real-time SQLite counts across executed, blocked, and pending calls
              </p>
            </div>
            <Link
              to="/monitoring"
              className="inline-flex items-center gap-1 text-xs font-medium text-blue-400 hover:text-blue-300"
            >
              Monitoring
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {byTool.length === 0 ? (
            <div className="flex h-64 flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 text-center">
              <Activity className="h-8 w-8 text-slate-600" />
              <p className="mt-2 text-sm text-slate-300">
                {authenticated ? "No tool calls recorded yet." : "Connect Admin Token to load live charts."}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Run an AI Agent task or Attack Simulation to populate real gateway telemetry.
              </p>
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byTool}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2942" vertical={false} />
                  <XAxis dataKey="tool_name" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0C1120",
                      borderColor: "#1E2942",
                      borderRadius: "12px",
                      fontSize: "12px",
                    }}
                  />
                  <Bar dataKey="allowed" name="Allowed" fill="#10B981" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="denied" name="Blocked" fill="#F43F5E" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="pending" name="Pending HITL" fill="#F59E0B" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Agent Fleet Status */}
        <div className="glass-card flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Agent Fleet Status</h2>
              <Link to="/agents" className="text-xs font-medium text-violet-400 hover:text-violet-300">
                Manage →
              </Link>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-2">
              <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3 text-center">
                <p className="font-mono text-xl font-bold text-emerald-300">{activeAgents.length}</p>
                <p className="mt-0.5 text-[11px] font-medium text-emerald-200/80">Active</p>
              </div>
              <div className="rounded-xl border border-rose-500/25 bg-rose-500/10 p-3 text-center">
                <p className="font-mono text-xl font-bold text-rose-300">{revokedAgents.length}</p>
                <p className="mt-0.5 text-[11px] font-medium text-rose-200/80">Revoked</p>
              </div>
            </div>

            <div className="mt-4 space-y-2">
              {agents.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-500">
                  No registered agents yet.
                </p>
              ) : (
                agents.slice(0, 4).map((ag) => (
                  <div
                    key={ag.id}
                    className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-[#080B14]/80 px-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-xs font-medium text-slate-100">{ag.name}</p>
                      <p className="truncate font-mono text-[10px] uppercase text-slate-400">
                        {ag.role} • {ag.api_key_prefix}…
                      </p>
                    </div>
                    <StatusBadge value={ag.status} />
                  </div>
                ))
              )}
            </div>
          </div>

          <Link
            to="/simulation"
            className="mt-4 flex items-center justify-center gap-2 rounded-xl border border-violet-500/35 bg-gradient-to-r from-blue-600/15 to-violet-600/20 px-4 py-2.5 text-xs font-semibold text-white transition hover:border-violet-400/50"
          >
            Run Attack Simulation Lab →
          </Link>
        </div>
      </div>

      {/* Recent Audit Activity + Live Security Alerts */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="glass-card overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Recent Audit Trail</h2>
              <p className="text-xs text-slate-400">Hash-chained entries from SQLite audit_logs</p>
            </div>
            <Link to="/audit" className="text-xs font-medium text-blue-400 hover:text-blue-300">
              Verify &amp; View All →
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800/80 bg-slate-900/40 text-slate-400">
                <tr>
                  <th className="px-5 py-3 font-medium">Seq</th>
                  <th className="px-5 py-3 font-medium">Agent</th>
                  <th className="px-5 py-3 font-medium">Event</th>
                  <th className="px-5 py-3 font-medium">Resource</th>
                  <th className="px-5 py-3 font-medium">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {auditLogs.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-5 py-8 text-center text-slate-500">
                      No audit events recorded yet.
                    </td>
                  </tr>
                ) : (
                  auditLogs.slice(0, 6).map((item) => (
                    <tr key={item.id} className="hover:bg-slate-800/25">
                      <td className="px-5 py-3 font-mono text-slate-500">#{item.seq}</td>
                      <td className="px-5 py-3 font-medium text-white">
                        {item.agent_name || "System"}
                      </td>
                      <td className="px-5 py-3 font-mono text-violet-300">{item.event_type}</td>
                      <td className="px-5 py-3 font-mono text-slate-300">{item.resource || "—"}</td>
                      <td className="px-5 py-3">
                        <StatusBadge value={item.decision} />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>

        {/* Security Alerts Panel */}
        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">Security Alerts</h2>
          <p className="mt-1 text-xs text-slate-400">Real-time denials, blocks &amp; integrity alerts</p>

          <div className="mt-4 space-y-2.5">
            {securityAlerts.length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-500">No security alerts triggered.</p>
            ) : (
              securityAlerts.slice(0, 5).map((al) => (
                <div
                  key={al.id}
                  className="rounded-xl border border-slate-800 bg-[#080B14] p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-white">{al.agent_name}</span>
                    <StatusBadge value={al.severity} />
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400">{al.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
