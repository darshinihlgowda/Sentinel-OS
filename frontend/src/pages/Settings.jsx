import { useEffect, useState } from "react";
import { Lock, Save, Settings as SettingsIcon, Shield } from "lucide-react";
import { sentinelApi } from "../api/client";
import { useSentinel } from "../context/SentinelContext";

export default function Settings() {
  const {
    settingsData,
    health,
    aiStatus,
    authenticated,
    refreshAll,
    setAuthModalOpen,
  } = useSentinel();
  const [ttl, setTtl] = useState(300);
  const [savedMsg, setSavedMsg] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (settingsData?.approval_ttl_seconds) {
      setTtl(settingsData.approval_ttl_seconds);
    }
  }, [settingsData]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSavedMsg("");
    setError("");
    try {
      await sentinelApi.updateSettings(ttl);
      await refreshAll();
      setSavedMsg("Approval TTL policy updated and recorded in hash-chained audit log.");
    } catch (err) {
      setError(err.message);
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <SettingsIcon className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to View System Configuration</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to view kernel posture and edit security settings.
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

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-white">System Health &amp; Settings</h1>
        <p className="mt-1 text-xs text-slate-400">
          Runtime security posture, approval expiration policy, and MCP agent connectivity.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleSave} className="glass-card space-y-4 p-6">
          <div className="flex items-center gap-2.5">
            <Shield className="h-5 w-5 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Runtime Policy Controls</h2>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300">
              Approval Expiration TTL (seconds)
            </label>
            <input
              type="number"
              min={10}
              max={86400}
              value={ttl}
              onChange={(e) => setTtl(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-sm text-white"
            />
          </div>

          {savedMsg && (
            <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
              {savedMsg}
            </div>
          )}
          {error && (
            <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {error}
            </div>
          )}

          <div className="flex justify-between pt-2">
            <button
              type="button"
              onClick={() => setAuthModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300 hover:text-white"
            >
              <Lock className="h-3.5 w-3.5" />
              Switch Admin Token
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500"
            >
              <Save className="h-4 w-4" />
              Save Policy
            </button>
          </div>
        </form>

        <div className="glass-card p-6">
          <h2 className="text-sm font-semibold text-white">Security Kernel Posture</h2>
          <dl className="mt-4 space-y-2.5 text-xs">
            <div className="flex justify-between rounded-xl border border-slate-800 bg-[#080B14] px-4 py-2.5">
              <dt className="text-slate-400">Environment</dt>
              <dd className="font-mono uppercase text-blue-300">{health?.environment || "—"}</dd>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-[#080B14] px-4 py-2.5">
              <dt className="text-slate-400">Gemini LLM Provider</dt>
              <dd className="font-mono text-emerald-300">
                {aiStatus?.api_key_configured ? `${aiStatus.model} (Ready)` : "API Key Not Set"}
              </dd>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-[#080B14] px-4 py-2.5">
              <dt className="text-slate-400">Audit Chain Status</dt>
              <dd className="font-mono text-emerald-300">
                {health?.audit_chain_intact ? "Intact (SHA-256 + HMAC)" : "Check Required"}
              </dd>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-[#080B14] px-4 py-2.5">
              <dt className="text-slate-400">Workspace Jail Root</dt>
              <dd className="max-w-[240px] truncate font-mono text-slate-200">
                {settingsData?.workspace_dir || "—"}
              </dd>
            </div>
            <div className="flex justify-between rounded-xl border border-slate-800 bg-[#080B14] px-4 py-2.5">
              <dt className="text-slate-400">LLM in Authorization Loop</dt>
              <dd className="font-mono text-emerald-300">
                {settingsData?.llm_in_authorization_loop ? "Yes" : "Disabled (Deterministic)"}
              </dd>
            </div>
          </dl>
        </div>

        <div className="glass-card border-violet-500/30 p-6 lg:col-span-2">
          <h2 className="text-sm font-semibold text-white">
            Model Context Protocol (MCP) Interoperability
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            External MCP clients connect via <code className="text-violet-300">backend/app/mcp_server.py</code> and pass through the exact same PEP gateway.
          </p>
          <pre className="mt-3 overflow-x-auto rounded-xl border border-slate-800 bg-[#080B14] p-4 font-mono text-xs text-slate-300">
{`{
  "mcpServers": {
    "sentinel-os": {
      "command": "backend/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server"],
      "env": {
        "PYTHONPATH": "backend",
        "SENTINEL_AGENT_KEY": "<ONE_TIME_AGENT_KEY>"
      }
    }
  }
}`}
          </pre>
        </div>
      </div>
    </div>
  );
}
