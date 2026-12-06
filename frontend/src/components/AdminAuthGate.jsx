import { useState } from "react";
import { KeyRound, ShieldAlert, X } from "lucide-react";
import { getAdminToken } from "../api/client";
import { useSentinel } from "../context/SentinelContext";

export default function AdminAuthGate() {
  const { authModalOpen, setAuthModalOpen, authError, connectLiveToken } = useSentinel();
  const [token, setToken] = useState(getAdminToken());
  const [connecting, setConnecting] = useState(false);

  if (!authModalOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setConnecting(true);
    try {
      await connectLiveToken(token);
      setAuthModalOpen(false);
    } finally {
      setConnecting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="glass-card w-full max-w-md border-violet-500/40 p-6 shadow-glow-purple">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-violet-500/40 bg-violet-500/15">
              <KeyRound className="h-5 w-5 text-violet-300" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-white">Connect Live Backend</h3>
              <p className="text-xs text-slate-400">
                Optional: authenticate with your <code className="text-violet-300">X-Admin-Token</code>.
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setAuthModalOpen(false)}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {authError && (
          <div className="mt-4 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
            <span>{authError}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300">Administrator Token</label>
            <input
              type="password"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder="Enter SENTINEL_ADMIN_TOKEN from .env"
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-obsidian px-3 py-2.5 font-mono text-sm text-white focus:border-blue-500 focus:outline-none"
            />
            <p className="mt-1.5 text-[11px] text-slate-400">
              Stored only in <code className="text-slate-300">sessionStorage</code>. You can continue exploring in sandbox mode anytime without signing in.
            </p>
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setAuthModalOpen(false)}
              className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800"
            >
              Continue in Sandbox
            </button>
            <button
              type="submit"
              disabled={connecting}
              className="rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-glow hover:from-blue-500 hover:to-violet-500 disabled:opacity-50"
            >
              {connecting ? "Connecting..." : "Connect Live Kernel"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
