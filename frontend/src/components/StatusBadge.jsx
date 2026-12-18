const STYLES = {
  ACTIVE: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  EXECUTED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  COMPLETED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ALLOW: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  ALLOWED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  APPROVED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  PROTECTED: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  INTACT: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  CONSUMED: "bg-sky-500/15 text-sky-300 border-sky-500/30",

  RUNNING: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  INFO: "bg-blue-500/15 text-blue-300 border-blue-500/30",
  LOW: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",

  PENDING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  PENDING_APPROVAL: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  REQUIRE_APPROVAL: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  APPROVAL_REQUIRED: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  MEDIUM: "bg-amber-500/15 text-amber-300 border-amber-500/30",

  REVOKED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  DENIED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  DENY: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  REJECTED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  FAILED: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  HIGH: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  CRITICAL: "bg-rose-500/20 text-rose-200 border-rose-500/50",
  TAMPERED: "bg-rose-500/20 text-rose-200 border-rose-500/50",

  EXPIRED: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  ERROR: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

export default function StatusBadge({ value }) {
  const key = String(value || "").toUpperCase();
  const cls = STYLES[key] || "bg-slate-700/30 text-slate-300 border-slate-600/40";
  const label = key.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium tracking-wide ${cls}`}
    >
      {label}
    </span>
  );
}
