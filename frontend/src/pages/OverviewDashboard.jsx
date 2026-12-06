import { Link } from "react-router-dom";
import {
  Activity,
  ArrowUpRight,
  Bot,
  Clock,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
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
  const { agents, auditLogs, activitySeries, stats } = useSentinel();

  const activeAgents = agents.filter((a) => a.status === "Active");
  const idleAgents = agents.filter((a) => a.status === "Idle");
  const suspendedAgents = agents.filter(
    (a) => a.status === "Suspended" || a.status === "Revoked"
  );

  return (
    <div className="space-y-6">
      {/* Hero Header + Prominent Security Health Indicator */}
      <div className="glass-card relative overflow-hidden border-slate-800/90 p-6 sm:p-7">
        <div className="pointer-events-none absolute -right-20 -top-20 h-64 w-64 rounded-full bg-blue-600/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-20 left-1/3 h-56 w-56 rounded-full bg-violet-600/15 blur-3xl" />

        <div className="relative flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-[11px] font-medium text-blue-300">
              <Sparkles className="h-3 w-3" />
              SENTINEL OS SECURITY CONTROL PLANE
            </div>
            <h1 className="mt-3 bg-gradient-to-r from-white via-slate-100 to-slate-400 bg-clip-text text-2xl font-bold tracking-tight text-transparent sm:text-3xl">
              Your AI workforce, secured.
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Sentinel controls, evaluates, and monitors every autonomous agent action before it
              touches sensitive files, APIs, or production resources.
            </p>
          </div>

          {/* Prominent Security Health Indicator */}
          <div className="flex shrink-0 items-center gap-4 rounded-2xl border border-emerald-500/30 bg-emerald-500/10 px-5 py-4 shadow-glow-emerald">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-emerald-400/40 bg-emerald-500/20">
              <ShieldCheck className="h-6 w-6 text-emerald-300" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
                  Security Health: Optimal
                </span>
                <span className="h-2 w-2 rounded-full bg-emerald-400 animate-pulse" />
              </div>
              <p className="mt-0.5 font-mono text-2xl font-bold text-white">99.4%</p>
              <p className="text-[11px] text-emerald-200/80">
                Zero bypasses • Deterministic PEP active
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* 4 Statistic Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Total Agents"
          value={stats.totalAgents}
          trend={`${activeAgents.length} online`}
          subtitle="Registered autonomous identities"
          icon={Bot}
          accent="blue"
        />
        <StatCard
          title="Actions Today"
          value={stats.actionsToday.toLocaleString()}
          trend="+14%"
          subtitle="Mediated through security gateway"
          icon={Activity}
          accent="purple"
        />
        <StatCard
          title="Threats Blocked"
          value={stats.threatsBlocked}
          trend="100% caught"
          subtitle="Unauthorized or unsafe attempts"
          icon={ShieldAlert}
          accent="rose"
        />
        <StatCard
          title="Pending Approvals"
          value={stats.pendingApprovals}
          trend={stats.pendingApprovals > 0 ? "Review needed" : "Clear"}
          subtitle="Sensitive actions awaiting HITL"
          icon={Clock}
          accent="amber"
        />
      </div>

      {/* Security Activity Chart + Agent Status Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="glass-card p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Security Activity</h2>
              <p className="text-xs text-slate-400">
                Allowed executions vs. blocked threats across the last 6 hours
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

          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={activitySeries}>
                <defs>
                  <linearGradient id="gradAllowed" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#3B82F6" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#3B82F6" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="gradDenied" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F43F5E" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#F43F5E" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2942" vertical={false} />
                <XAxis dataKey="time" stroke="#64748B" fontSize={11} tickLine={false} />
                <YAxis stroke="#64748B" fontSize={11} tickLine={false} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0C1120",
                    borderColor: "#1E2942",
                    borderRadius: "12px",
                    fontSize: "12px",
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="allowed"
                  name="Allowed Actions"
                  stroke="#3B82F6"
                  strokeWidth={2}
                  fill="url(#gradAllowed)"
                />
                <Area
                  type="monotone"
                  dataKey="denied"
                  name="Threats Blocked"
                  stroke="#F43F5E"
                  strokeWidth={2}
                  fill="url(#gradDenied)"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Agent Status Section (Active / Idle / Suspended) */}
        <div className="glass-card flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">Agent Fleet Status</h2>
              <Link
                to="/agents"
                className="text-xs font-medium text-violet-400 hover:text-violet-300"
              >
                Manage →
              </Link>
            </div>
            <p className="mt-1 text-xs text-slate-400">Live operational breakdown</p>

            <div className="mt-4 grid grid-cols-3 gap-2">
              <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/10 p-3 text-center">
                <p className="font-mono text-xl font-bold text-emerald-300">
                  {activeAgents.length}
                </p>
                <p className="mt-0.5 text-[11px] font-medium text-emerald-200/80">Active</p>
              </div>
              <div className="rounded-xl border border-amber-500/25 bg-amber-500/10 p-3 text-center">
                <p className="font-mono text-xl font-bold text-amber-300">{idleAgents.length}</p>
                <p className="mt-0.5 text-[11px] font-medium text-amber-200/80">Idle</p>
              </div>
              <div className="rounded-xl border border-rose-500/25 bg-rose-500/10 p-3 text-center">
                <p className="font-mono text-xl font-bold text-rose-300">
                  {suspendedAgents.length}
                </p>
                <p className="mt-0.5 text-[11px] font-medium text-rose-200/80">Suspended</p>
              </div>
            </div>

            <div className="mt-4 space-y-2.5">
              {agents.slice(0, 4).map((ag) => (
                <div
                  key={ag.id}
                  className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-[#080B14]/80 px-3 py-2.5"
                >
                  <div className="min-w-0">
                    <p className="truncate text-xs font-medium text-slate-100">{ag.name}</p>
                    <p className="truncate text-[11px] text-slate-400">{ag.permissionSummary}</p>
                  </div>
                  <StatusBadge value={ag.status} />
                </div>
              ))}
            </div>
          </div>

          <Link
            to="/simulation"
            className="mt-4 flex items-center justify-center gap-2 rounded-xl border border-violet-500/35 bg-gradient-to-r from-blue-600/15 to-violet-600/20 px-4 py-2.5 text-xs font-semibold text-white transition hover:border-violet-400/50"
          >
            Launch Attack Simulation Lab →
          </Link>
        </div>
      </div>

      {/* Recent Agent Activity Table + Security Events Timeline */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="glass-card overflow-hidden xl:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Recent Agent Activity</h2>
              <p className="text-xs text-slate-400">Latest tool invocations mediated by Sentinel</p>
            </div>
            <Link to="/audit" className="text-xs font-medium text-blue-400 hover:text-blue-300">
              All Logs →
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800/80 bg-slate-900/40 text-slate-400">
                <tr>
                  <th className="px-5 py-3 font-medium">Agent</th>
                  <th className="px-5 py-3 font-medium">Action</th>
                  <th className="px-5 py-3 font-medium">Resource</th>
                  <th className="px-5 py-3 font-medium">Risk</th>
                  <th className="px-5 py-3 font-medium">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {auditLogs.slice(0, 5).map((item) => (
                  <tr key={item.id} className="hover:bg-slate-800/25">
                    <td className="px-5 py-3.5 font-medium text-white">{item.agent}</td>
                    <td className="px-5 py-3.5 font-mono text-violet-300">{item.action}</td>
                    <td className="px-5 py-3.5 font-mono text-slate-300">{item.resource}</td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={item.riskLevel} />
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge value={item.decision} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Security Events Timeline */}
        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">Security Events Timeline</h2>
          <p className="mt-1 text-xs text-slate-400">Chronological gateway enforcement feed</p>

          <div className="mt-5 space-y-4 border-l border-slate-800 pl-4">
            {auditLogs.slice(0, 5).map((ev) => (
              <div key={ev.id} className="relative">
                <span
                  className={`absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full ring-4 ring-[#0D1323] ${
                    ev.decision === "DENIED"
                      ? "bg-rose-400"
                      : ev.decision === "APPROVAL_REQUIRED"
                      ? "bg-amber-400"
                      : "bg-emerald-400"
                  }`}
                />
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-white">{ev.agent}</span>
                  <span className="font-mono text-[10px] text-slate-500">
                    {ev.timestamp.split(" ")[1] || ev.timestamp}
                  </span>
                </div>
                <p className="mt-0.5 text-xs text-slate-400">{ev.reason}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
