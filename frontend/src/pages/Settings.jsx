import { useState } from "react";
import { Check, Lock, Save, Shield } from "lucide-react";
import { sentinelApi } from "../api/client";
import { useSentinel } from "../context/SentinelContext";

export default function Settings() {
  const { settingsState, setSettingsState, liveAuthActive, setAuthModalOpen } = useSentinel();
  const [saved, setSaved] = useState(false);

  const handleSave = async (e) => {
    e.preventDefault();
    if (liveAuthActive) {
      try {
        await sentinelApi.updateSettings(settingsState.approvalTtlSeconds);
      } catch {
        // Keep local settings updated
      }
    }
    setSaved(true);
    setTimeout(() => setSaved(false), 2200);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-white">Settings</h1>
        <p className="mt-1 text-xs text-slate-400">
          Configure Sentinel OS gateway enforcement rules, approval TTLs, and MCP interoperability.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleSave} className="glass-card space-y-5 p-6">
          <div className="flex items-center gap-2.5">
            <Shield className="h-5 w-5 text-blue-400" />
            <h2 className="text-sm font-semibold text-white">Security Policy Controls</h2>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300">
              Human Approval Expiration (seconds)
            </label>
            <input
              type="number"
              min={10}
              max={86400}
              value={settingsState.approvalTtlSeconds}
              onChange={(e) =>
                setSettingsState({
                  ...settingsState,
                  approvalTtlSeconds: Number(e.target.value),
                })
              }
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-sm text-white focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="space-y-3 text-xs">
            {[
              {
                key: "strictPathJail",
                label: "Strict Workspace Path Jail",
                desc: "Canonicalize paths and block '..' or protected/* mutations.",
              },
              {
                key: "antiReplayProtection",
                label: "Approval Anti-Replay & Hash Binding",
                desc: "Bind approvals to exact agent + arguments and invalidate after single use.",
              },
              {
                key: "zeroTrustDefaultDeny",
                label: "Least-Privilege Default Deny",
                desc: "Block any agent tool request lacking an explicit matching permission.",
              },
            ].map((item) => (
              <label
                key={item.key}
                className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-slate-800 bg-[#080B14] p-3.5"
              >
                <div>
                  <p className="font-medium text-white">{item.label}</p>
                  <p className="mt-0.5 text-[11px] text-slate-400">{item.desc}</p>
                </div>
                <input
                  type="checkbox"
                  checked={settingsState[item.key]}
                  onChange={(e) =>
                    setSettingsState({ ...settingsState, [item.key]: e.target.checked })
                  }
                  className="mt-1 h-4 w-4 rounded border-slate-600 bg-obsidian text-blue-500"
                />
              </label>
            ))}
          </div>

          <div className="flex items-center justify-between pt-1">
            <button
              type="button"
              onClick={() => setAuthModalOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-3.5 py-2 text-xs font-medium text-slate-300 hover:text-white"
            >
              <Lock className="h-3.5 w-3.5" />
              {liveAuthActive ? "Update Admin Token" : "Connect Live Backend"}
            </button>

            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-glow"
            >
              {saved ? <Check className="h-4 w-4" /> : <Save className="h-4 w-4" />}
              {saved ? "Saved" : "Save Settings"}
            </button>
          </div>
        </form>

        <div className="glass-card p-6">
          <h2 className="text-sm font-semibold text-white">
            Model Context Protocol (MCP) Integration
          </h2>
          <p className="mt-1 text-xs text-slate-400">
            External MCP-compatible agents connect to SENTINEL OS via{" "}
            <code className="text-violet-300">backend/app/mcp_server.py</code> so every tool call
            crosses the security gateway.
          </p>
          <pre className="mt-4 overflow-x-auto rounded-xl border border-slate-800 bg-[#080B14] p-4 font-mono text-xs text-slate-300">
{`{
  "mcpServers": {
    "sentinel-os": {
      "command": "backend/.venv/Scripts/python.exe",
      "args": ["-m", "app.mcp_server"],
      "env": {
        "PYTHONPATH": "backend",
        "SENTINEL_AGENT_KEY": "<AGENT_API_KEY>"
      }
    }
  }
}`}
          </pre>

          <div className="mt-5 rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-4 text-xs">
            <p className="font-semibold text-emerald-300">Security Posture Summary</p>
            <ul className="mt-2 space-y-1 text-slate-300">
              <li>• Authorization Engine: Deterministic RBAC (no LLM in auth decisions)</li>
              <li>• Credential Storage: SHA-256 hashed API keys, never exposed in frontend</li>
              <li>• Calculator Safety: AST-whitelisted arithmetic only</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}
