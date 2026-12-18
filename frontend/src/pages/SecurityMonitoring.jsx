import { Activity, AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

const RISK_COLORS = {
  LOW: "#10B981",
  MEDIUM: "#F59E0B",
  HIGH: "#F43F5E",
};

export default function SecurityMonitoring() {
  const {
    stats,
    monitoring,
    toolRequests,
    securityAlerts,
    authenticated,
    setAuthModalOpen,
  } = useSentinel();

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <Activity className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to View Live Monitoring</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to stream real-time PEP executions, risk splits, and security alerts.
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

  const riskDist = (monitoring?.risk_distribution || []).filter((d) => d.value > 0);
  const byAgent = monitoring?.by_agent || [];
  const timeline = monitoring?.timeline || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-white">Security Monitoring</h1>
        <p className="mt-1 text-xs text-slate-400">
          Live telemetry directly from SQLite tool_requests and audit_logs.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          title="Allowed Executions"
          value={stats.allowed_requests}
          subtitle="Verified and completed via PEP"
          icon={CheckCircle2}
          accent="emerald"
        />
        <StatCard
          title="Blocked Threats"
          value={stats.blocked_requests}
          subtitle="Rejected by RBAC, Risk, or Jail"
          icon={ShieldAlert}
          accent="rose"
        />
        <StatCard
          title="Pending Approvals"
          value={stats.pending_approvals}
          subtitle="Paused awaiting human sign-off"
          icon={AlertTriangle}
          accent="amber"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">Risk Distribution</h2>
          <p className="text-xs text-slate-400">Deterministic LOW / MEDIUM / HIGH split</p>
          {riskDist.length === 0 ? (
            <div className="flex h-60 items-center justify-center text-xs text-slate-500">
              No tool requests recorded yet.
            </div>
          ) : (
            <div className="h-60 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={riskDist}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={52}
                    outerRadius={82}
                    paddingAngle={4}
                  >
                    {riskDist.map((entry) => (
                      <Cell key={entry.name} fill={RISK_COLORS[entry.name] || "#3B82F6"} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0C1120",
                      borderColor: "#1E2942",
                      borderRadius: "12px",
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
          <div className="mt-2 flex justify-center gap-4 text-xs">
            {(monitoring?.risk_distribution || []).map((r) => (
              <span key={r.name} className="flex items-center gap-1.5 text-slate-300">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: RISK_COLORS[r.name] }}
                />
                {r.name} ({r.value})
              </span>
            ))}
          </div>
        </div>

        <div className="glass-card p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold text-white">Activity by Agent</h2>
          <p className="text-xs text-slate-400">Allowed vs. blocked calls per agent</p>
          {byAgent.length === 0 ? (
            <div className="flex h-64 items-center justify-center text-xs text-slate-500">
              No agent traffic recorded yet.
            </div>
          ) : (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={byAgent}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1E2942" vertical={false} />
                  <XAxis dataKey="agent_name" stroke="#94A3B8" fontSize={11} />
                  <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0C1120",
                      borderColor: "#1E2942",
                      borderRadius: "12px",
                    }}
                  />
                  <Bar dataKey="allowed" name="Allowed" fill="#3B82F6" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="denied" name="Blocked" fill="#F43F5E" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {timeline.length > 0 && (
        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">Threat &amp; Execution Timeline (UTC HH:MM)</h2>
          <div className="mt-4 h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2942" vertical={false} />
                <XAxis dataKey="bucket" stroke="#94A3B8" fontSize={11} />
                <YAxis stroke="#94A3B8" fontSize={11} allowDecimals={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0C1120",
                    borderColor: "#1E2942",
                    borderRadius: "12px",
                  }}
                />
                <Bar dataKey="allowed" name="Executed" stackId="a" fill="#10B981" />
                <Bar dataKey="pending" name="Pending HITL" stackId="a" fill="#F59E0B" />
                <Bar dataKey="denied" name="Blocked" stackId="a" fill="#F43F5E" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Live Security Alerts Cards */}
      {securityAlerts.length > 0 && (
        <div>
          <h2 className="mb-3 text-sm font-semibold text-white">Live Security Alert Cards</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {securityAlerts.slice(0, 6).map((al) => (
              <div key={al.id} className="glass-card-hover p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-semibold text-white">{al.agent_name}</span>
                    <StatusBadge value={al.severity} />
                    <span className="font-mono text-[10px] text-violet-300">{al.category}</span>
                  </div>
                  <span className="font-mono text-[11px] text-slate-500">
                    {new Date(al.timestamp).toLocaleTimeString()}
                  </span>
                </div>
                <p className="mt-2 text-xs text-slate-300">{al.message}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* PEP Execution Stream */}
      <div className="glass-card overflow-hidden">
        <div className="border-b border-slate-800/80 px-5 py-4">
          <h2 className="text-sm font-semibold text-white">Real-Time PEP Execution Stream</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800/80 bg-slate-900/40 text-slate-400">
              <tr>
                <th className="px-5 py-3 font-medium">Time</th>
                <th className="px-5 py-3 font-medium">Agent</th>
                <th className="px-5 py-3 font-medium">Tool</th>
                <th className="px-5 py-3 font-medium">Resource</th>
                <th className="px-5 py-3 font-medium">Risk</th>
                <th className="px-5 py-3 font-medium">Outcome</th>
                <th className="px-5 py-3 font-medium">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {toolRequests.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-5 py-8 text-center text-slate-500">
                    No PEP executions recorded yet.
                  </td>
                </tr>
              ) : (
                toolRequests.map((req) => (
                  <tr key={req.id} className="hover:bg-slate-800/25">
                    <td className="whitespace-nowrap px-5 py-3 font-mono text-slate-400">
                      {new Date(req.created_at).toLocaleTimeString()}
                    </td>
                    <td className="px-5 py-3 font-medium text-white">{req.agent_name}</td>
                    <td className="px-5 py-3 font-mono text-violet-300">{req.tool_name}</td>
                    <td className="px-5 py-3 font-mono text-slate-300">{req.resource || "—"}</td>
                    <td className="px-5 py-3">
                      <StatusBadge value={req.risk_level} />
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge value={req.execution_status} />
                    </td>
                    <td className="max-w-md truncate px-5 py-3 text-slate-300">{req.reason}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
