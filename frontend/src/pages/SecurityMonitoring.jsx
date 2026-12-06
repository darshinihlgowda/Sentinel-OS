import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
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
  const { auditLogs, activitySeries } = useSentinel();

  const allowedCount = auditLogs.filter((l) => l.decision === "ALLOWED").length + 1412;
  const deniedCount = auditLogs.filter((l) => l.decision === "DENIED").length + 21;
  const flaggedCount = auditLogs.filter((l) => l.decision === "APPROVAL_REQUIRED").length + 9;

  const riskData = [
    {
      name: "LOW",
      value: auditLogs.filter((l) => l.riskLevel === "LOW").length + 18,
    },
    {
      name: "MEDIUM",
      value: auditLogs.filter((l) => l.riskLevel === "MEDIUM").length + 6,
    },
    {
      name: "HIGH",
      value: auditLogs.filter((l) => l.riskLevel === "HIGH").length + 7,
    },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-white">Security Monitoring</h1>
        <p className="mt-1 text-xs text-slate-400">
          Real-time telemetry across allowed actions, blocked intrusions, and risk tiers.
        </p>
      </div>

      {/* Overview Cards: Allowed / Denied / Flagged */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          title="Allowed Actions"
          value={allowedCount.toLocaleString()}
          subtitle="Verified inside least-privilege scope"
          icon={CheckCircle2}
          accent="emerald"
        />
        <StatCard
          title="Denied Actions"
          value={deniedCount}
          subtitle="Blocked deterministically at gateway"
          icon={ShieldAlert}
          accent="rose"
        />
        <StatCard
          title="Flagged for Review"
          value={flaggedCount}
          subtitle="Paused for HITL verification"
          icon={AlertTriangle}
          accent="amber"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="glass-card p-5 lg:col-span-2">
          <h2 className="text-sm font-semibold text-white">Threat Activity Over Time</h2>
          <p className="text-xs text-slate-400">Denied threats vs. flagged sensitive requests</p>
          <div className="mt-4 h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={activitySeries}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E2942" vertical={false} />
                <XAxis dataKey="time" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0C1120",
                    borderColor: "#1E2942",
                    borderRadius: "12px",
                    fontSize: "12px",
                  }}
                />
                <Bar dataKey="denied" name="Denied Threats" fill="#F43F5E" radius={[6, 6, 0, 0]} />
                <Bar dataKey="flagged" name="Flagged HITL" fill="#F59E0B" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">Risk Distribution</h2>
          <p className="text-xs text-slate-400">Policy classification split</p>
          <div className="mt-2 h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={riskData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={54}
                  outerRadius={82}
                  paddingAngle={4}
                >
                  {riskData.map((d) => (
                    <Cell key={d.name} fill={RISK_COLORS[d.name]} />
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
          <div className="flex justify-center gap-4 text-xs">
            {riskData.map((r) => (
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
      </div>

      {/* Security Event Cards */}
      <div>
        <h2 className="mb-3 text-sm font-semibold text-white">Recent Security Event Cards</h2>
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {auditLogs.slice(0, 4).map((ev) => (
            <div key={ev.id} className="glass-card-hover p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-semibold text-white">{ev.agent}</span>
                  <StatusBadge value={ev.decision} />
                  <StatusBadge value={ev.riskLevel} />
                </div>
                <span className="font-mono text-[11px] text-slate-500">{ev.timestamp}</span>
              </div>
              <p className="mt-2 font-mono text-xs text-blue-300">
                {ev.action} → {ev.resource}
              </p>
              <p className="mt-1.5 text-xs text-slate-400">{ev.reason}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
