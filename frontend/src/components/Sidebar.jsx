import { NavLink } from "react-router-dom";
import {
  Activity,
  Bot,
  CheckSquare,
  FileText,
  KeyRound,
  LayoutDashboard,
  Settings,
  Shield,
  Sparkles,
  Swords,
  X,
} from "lucide-react";

const NAV_ITEMS = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/ai-console", label: "AI Agent Console", icon: Sparkles },
  { to: "/agents", label: "AI Agents", icon: Bot },
  { to: "/permissions", label: "Permissions & Policies", icon: KeyRound },
  { to: "/approvals", label: "Approval Center", icon: CheckSquare },
  { to: "/monitoring", label: "Security Monitoring", icon: Activity },
  { to: "/audit", label: "Audit Logs", icon: FileText },
  { to: "/simulation", label: "Attack Simulation", icon: Swords },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function Sidebar({ pendingCount = 0, tamperAlert = false, mobileOpen = false, onClose }) {
  const navContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-blue-500/40 bg-gradient-to-br from-blue-600/30 to-violet-600/30 shadow-glow">
            <Shield className="h-4 w-4 text-blue-400" />
          </div>
          <div>
            <span className="block text-sm font-bold tracking-wider text-white">SENTINEL OS</span>
            <span className="block text-[11px] text-slate-400">Zero-Trust Agent OS</span>
          </div>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Close navigation menu"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto p-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            end={to === "/"}
            onClick={onClose}
            className={({ isActive }) =>
              `group flex items-center justify-between rounded-xl px-3 py-2.5 text-[13px] font-medium transition-all ${
                isActive
                  ? "border border-blue-500/35 bg-gradient-to-r from-blue-600/20 via-indigo-600/15 to-violet-600/15 text-white shadow-glow"
                  : "border border-transparent text-slate-400 hover:bg-slate-800/45 hover:text-slate-100"
              }`
            }
          >
            <span className="flex items-center gap-3">
              <Icon className="h-4 w-4 shrink-0" />
              <span>{label}</span>
            </span>
            {to === "/approvals" && pendingCount > 0 && (
              <span className="rounded-full border border-amber-500/30 bg-amber-500/20 px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-300">
                {pendingCount}
              </span>
            )}
            {to === "/audit" && tamperAlert && (
              <span className="rounded-full border border-rose-500/40 bg-rose-500/25 px-1.5 py-0.5 font-mono text-[10px] font-bold text-rose-300">
                !
              </span>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-slate-800/80 p-4">
        <div
          className={`rounded-xl border p-3 ${
            tamperAlert
              ? "border-rose-500/40 bg-rose-500/10"
              : "border-emerald-500/20 bg-emerald-500/5"
          }`}
        >
          <div
            className={`flex items-center gap-2 text-xs font-medium ${
              tamperAlert ? "text-rose-300" : "text-emerald-300"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                tamperAlert ? "bg-rose-400 animate-ping" : "bg-emerald-400"
              }`}
            />
            {tamperAlert ? "Audit Tampering Alert" : "PEP Gateway Enforced"}
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            {tamperAlert
              ? "Cryptographic audit integrity check failed. Inspect Audit Logs."
              : "Every AI tool call passes deterministic RBAC, Risk, and HITL checks."}
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-64 shrink-0 border-r border-slate-800/80 bg-[#070A13]/95 lg:block">
        {navContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70 backdrop-blur-sm"
            onClick={onClose}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-72 max-w-[85vw] border-r border-slate-800 bg-[#070A13]">
            {navContent}
          </aside>
        </div>
      )}
    </>
  );
}
