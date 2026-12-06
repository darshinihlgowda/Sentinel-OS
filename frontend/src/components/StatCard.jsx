export default function StatCard({ title, value, subtitle, trend, icon: Icon, accent = "blue" }) {
  const accentMap = {
    blue: "from-blue-500/20 to-indigo-500/5 border-blue-500/25 text-blue-400",
    purple: "from-violet-500/20 to-fuchsia-500/5 border-violet-500/25 text-violet-400",
    emerald: "from-emerald-500/20 to-teal-500/5 border-emerald-500/25 text-emerald-400",
    rose: "from-rose-500/20 to-pink-500/5 border-rose-500/25 text-rose-400",
    amber: "from-amber-500/20 to-orange-500/5 border-amber-500/25 text-amber-400",
  };

  return (
    <div className="glass-card-hover relative overflow-hidden p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-400">{title}</p>
          <div className="mt-2 flex items-baseline gap-2.5">
            <p className="font-mono text-3xl font-semibold tracking-tight text-white">{value}</p>
            {trend && (
              <span className="rounded-full bg-slate-800/80 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                {trend}
              </span>
            )}
          </div>
          {subtitle && <p className="mt-1.5 text-xs text-slate-400">{subtitle}</p>}
        </div>
        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border bg-gradient-to-br ${accentMap[accent]}`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>
    </div>
  );
}
