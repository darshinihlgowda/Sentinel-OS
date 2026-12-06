import { useState } from "react";
import { Link } from "react-router-dom";
import { Bell, Lock, Menu, Search, Shield, ShieldCheck, User, X } from "lucide-react";
import { useSentinel } from "../context/SentinelContext";

export default function TopBar({ onOpenMenu }) {
  const {
    globalSearch,
    setGlobalSearch,
    approvals,
    auditLogs,
    liveAuthActive,
    setAuthModalOpen,
  } = useSentinel();
  const [notifOpen, setNotifOpen] = useState(false);

  const pendingApprovals = approvals.filter((a) => a.status === "PENDING");
  const recentAlerts = auditLogs.filter((l) => l.decision === "DENIED").slice(0, 3);
  const badgeCount = pendingApprovals.length + recentAlerts.length;

  return (
    <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-slate-800/80 bg-[#080B14]/85 px-4 py-3 backdrop-blur-xl sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMenu}
          aria-label="Open navigation menu"
          className="rounded-lg border border-slate-800 bg-slate-900/70 p-2 text-slate-300 hover:text-white lg:hidden"
        >
          <Menu className="h-4 w-4" />
        </button>

        <Link to="/" className="flex items-center gap-2 lg:hidden">
          <Shield className="h-4 w-4 text-blue-400" />
          <span className="text-sm font-bold tracking-wider text-white">SENTINEL OS</span>
        </Link>

        {/* Global Search */}
        <div className="relative hidden w-64 md:block lg:w-80">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
          <input
            type="text"
            value={globalSearch}
            onChange={(e) => setGlobalSearch(e.target.value)}
            placeholder="Search agents, logs, policies..."
            className="w-full rounded-xl border border-slate-800 bg-[#0D1323] py-2 pl-9 pr-8 text-xs text-slate-100 placeholder:text-slate-500 focus:border-blue-500/60 focus:outline-none"
          />
          {globalSearch && (
            <button
              type="button"
              onClick={() => setGlobalSearch("")}
              className="absolute right-2.5 top-2 text-slate-500 hover:text-slate-300"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2.5 sm:gap-3">
        {/* PROTECTED Status Indicator */}
        <div className="flex items-center gap-2 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-3 py-1.5 text-[11px] font-semibold tracking-wider text-emerald-300 shadow-glow-emerald">
          <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
          <span>PROTECTED</span>
        </div>

        {/* Optional Live Kernel Auth button (never blocks UI) */}
        <button
          type="button"
          onClick={() => setAuthModalOpen(true)}
          title="Connect to live FastAPI backend with Admin Token"
          className={`hidden items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-medium transition sm:inline-flex ${
            liveAuthActive
              ? "border-blue-500/35 bg-blue-500/10 text-blue-200 hover:bg-blue-500/20"
              : "border-slate-800 bg-[#0D1323] text-slate-300 hover:border-violet-500/40 hover:text-white"
          }`}
        >
          <Lock className="h-3.5 w-3.5" />
          <span>{liveAuthActive ? "Live Kernel" : "Connect API"}</span>
        </button>

        {/* Notifications Popover */}
        <div className="relative">
          <button
            type="button"
            onClick={() => setNotifOpen((v) => !v)}
            aria-label="Security notifications"
            className="relative rounded-xl border border-slate-800 bg-[#0D1323] p-2 text-slate-300 transition hover:border-slate-700 hover:text-white"
          >
            <Bell className="h-4 w-4" />
            {badgeCount > 0 && (
              <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-violet-600 font-mono text-[10px] font-bold text-white">
                {badgeCount}
              </span>
            )}
          </button>

          {notifOpen && (
            <div className="glass-card absolute right-0 mt-2 w-80 border-slate-700/80 p-3 shadow-2xl">
              <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                <span className="text-xs font-semibold text-white">Security Notifications</span>
                <button
                  type="button"
                  onClick={() => setNotifOpen(false)}
                  className="text-slate-400 hover:text-white"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="mt-2 max-h-64 space-y-2 overflow-y-auto text-xs">
                {pendingApprovals.map((ap) => (
                  <Link
                    key={ap.id}
                    to="/approvals"
                    onClick={() => setNotifOpen(false)}
                    className="block rounded-lg border border-amber-500/25 bg-amber-500/10 p-2.5 hover:bg-amber-500/15"
                  >
                    <p className="font-medium text-amber-200">
                      Approval needed: {ap.agentName}
                    </p>
                    <p className="mt-0.5 truncate font-mono text-[11px] text-slate-300">
                      {ap.action} → {ap.resource}
                    </p>
                  </Link>
                ))}
                {recentAlerts.map((ev) => (
                  <Link
                    key={ev.id}
                    to="/audit"
                    onClick={() => setNotifOpen(false)}
                    className="block rounded-lg border border-rose-500/25 bg-rose-500/10 p-2.5 hover:bg-rose-500/15"
                  >
                    <p className="font-medium text-rose-200">Blocked: {ev.agent}</p>
                    <p className="mt-0.5 truncate text-[11px] text-slate-300">{ev.reason}</p>
                  </Link>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* User Profile */}
        <div className="flex items-center gap-2 rounded-xl border border-slate-800 bg-[#0D1323] px-2.5 py-1.5">
          <div className="flex h-6 w-6 items-center justify-center rounded-lg bg-gradient-to-br from-blue-500 to-violet-600 text-white">
            <User className="h-3.5 w-3.5" />
          </div>
          <div className="hidden text-left sm:block">
            <p className="text-xs font-medium leading-none text-white">SecOps Admin</p>
            <p className="mt-0.5 text-[10px] leading-none text-slate-400">Workspace Owner</p>
          </div>
        </div>
      </div>
    </header>
  );
}
