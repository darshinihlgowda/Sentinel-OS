import { useMemo, useState } from "react";
import {
  Bot,
  Check,
  Copy,
  Eye,
  KeyRound,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  ShieldOff,
  X,
} from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

const ROLE_OPTIONS = [
  { value: "researcher", label: "Researcher — Read-only public/*" },
  { value: "developer", label: "Coding Agent — Public Read + Sandbox R/W (HITL)" },
  { value: "auditor", label: "Data Analyst — Read-only Public & Sandbox" },
  { value: "operator", label: "Operator — Controlled R/W/Delete in Sandbox" },
  { value: "custom", label: "Custom — Zero Permissions Default" },
];

export default function AgentManagement() {
  const { agents, globalSearch, authenticated, refreshAll, setAuthModalOpen } = useSentinel();
  const [localSearch, setLocalSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [showRegister, setShowRegister] = useState(false);
  const [selectedAgent, setSelectedAgent] = useState(null);
  const [issuedKeyModal, setIssuedKeyModal] = useState(null);
  const [copied, setCopied] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const [form, setForm] = useState({
    name: "",
    role: "researcher",
    description: "",
  });

  const filteredAgents = useMemo(() => {
    const q = (localSearch || globalSearch).trim().toLowerCase();
    return agents.filter((ag) => {
      const matchesStatus = statusFilter === "ALL" || ag.status.toUpperCase() === statusFilter;
      const matchesSearch =
        !q ||
        ag.name.toLowerCase().includes(q) ||
        ag.id.toLowerCase().includes(q) ||
        ag.role.toLowerCase().includes(q);
      return matchesStatus && matchesSearch;
    });
  }, [agents, localSearch, globalSearch, statusFilter]);

  const handleRegister = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      const res = await sentinelApi.registerAgent({
        ...form,
        apply_role_defaults: true,
      });
      setIssuedKeyModal({
        agentName: res.agent.name,
        agentId: res.agent.id,
        issuedKey: res.api_key,
        warning: res.warning,
      });
      setForm({ name: "", role: "researcher", description: "" });
      setShowRegister(false);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  const handleStatusToggle = async (agent) => {
    setError("");
    try {
      if (agent.status === "ACTIVE") {
        await sentinelApi.revokeAgent(agent.id);
      } else {
        await sentinelApi.activateAgent(agent.id);
      }
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRotateKey = async (agent) => {
    setError("");
    try {
      const res = await sentinelApi.rotateAgentKey(agent.id);
      setIssuedKeyModal({
        agentName: agent.name,
        agentId: agent.id,
        issuedKey: res.api_key,
        warning: res.warning,
      });
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCopy = () => {
    if (!issuedKeyModal?.issuedKey) return;
    navigator.clipboard.writeText(issuedKeyModal.issuedKey);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <Bot className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Manage Agents</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to register, inspect, rotate, or revoke AI agent keys.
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
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">AI Agents</h1>
          <p className="mt-1 text-xs text-slate-400">
            Provision SHA-256 hashed agent identities, inspect least-privilege roles, and revoke credentials.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowRegister(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow hover:from-blue-500 hover:to-violet-500"
        >
          <Plus className="h-4 w-4" />
          Register New Agent
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
          {error}
        </div>
      )}

      <div className="glass-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={localSearch}
            onChange={(e) => setLocalSearch(e.target.value)}
            placeholder="Filter agents by name, ID, or role..."
            className="w-full rounded-xl border border-slate-800 bg-[#080B14] py-2 pl-9 pr-3 text-xs text-white focus:border-blue-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap gap-1.5 rounded-xl border border-slate-800 bg-[#080B14] p-1 text-xs">
          {["ALL", "ACTIVE", "REVOKED"].map((tab) => (
            <button
              key={tab}
              type="button"
              onClick={() => setStatusFilter(tab)}
              className={`rounded-lg px-3 py-1.5 font-medium transition ${
                statusFilter === tab
                  ? "bg-blue-600 text-white"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {filteredAgents.length === 0 ? (
          <div className="glass-card col-span-full py-12 text-center text-sm text-slate-400">
            No registered agents found. Click &ldquo;Register New Agent&rdquo; or use Setup Demo Agents in AI Console.
          </div>
        ) : (
          filteredAgents.map((agent) => (
            <div key={agent.id} className="glass-card-hover flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-blue-500/30 bg-gradient-to-br from-blue-600/20 to-violet-600/20">
                      <Bot className="h-5 w-5 text-blue-300" />
                    </div>
                    <div>
                      <h3 className="text-sm font-semibold text-white">{agent.name}</h3>
                      <p className="font-mono text-[11px] text-slate-400">{agent.id}</p>
                    </div>
                  </div>
                  <StatusBadge value={agent.status} />
                </div>

                <p className="mt-3 text-xs leading-relaxed text-slate-400">
                  {agent.description || `Autonomous ${agent.role} agent`}
                </p>

                <div className="mt-4 grid grid-cols-2 gap-3 rounded-xl border border-slate-800/80 bg-[#080B14]/80 p-3 text-xs">
                  <div>
                    <span className="text-[10px] uppercase tracking-wider text-slate-500">Role</span>
                    <p className="mt-0.5 font-mono uppercase text-violet-300">{agent.role}</p>
                  </div>
                  <div>
                    <span className="text-[10px] uppercase tracking-wider text-slate-500">
                      Key Prefix
                    </span>
                    <p className="mt-0.5 font-mono text-slate-300">{agent.api_key_prefix}…</p>
                  </div>
                </div>
              </div>

              <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-4">
                <button
                  type="button"
                  onClick={() => setSelectedAgent(agent)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-500/40"
                >
                  <Eye className="h-3.5 w-3.5" />
                  Details
                </button>

                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => handleRotateKey(agent)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900/70 px-2.5 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-500/40"
                  >
                    <RefreshCw className="h-3.5 w-3.5" />
                    Rotate Key
                  </button>
                  <button
                    type="button"
                    onClick={() => handleStatusToggle(agent)}
                    className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
                      agent.status === "ACTIVE"
                        ? "border-rose-500/30 bg-rose-500/10 text-rose-300 hover:bg-rose-500/20"
                        : "border-emerald-500/30 bg-emerald-500/10 text-emerald-300 hover:bg-emerald-500/20"
                    }`}
                  >
                    {agent.status === "ACTIVE" ? (
                      <>
                        <ShieldOff className="h-3.5 w-3.5" />
                        Revoke
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="h-3.5 w-3.5" />
                        Activate
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          ))
        )}
      </div>

      {showRegister && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-md border-blue-500/35 p-6 shadow-glow">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Register New AI Agent</h3>
              <button type="button" onClick={() => setShowRegister(false)} className="text-slate-400">
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleRegister} className="mt-4 space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-300">Agent Name</label>
                <input
                  required
                  value={form.name}
                  onChange={(e) => setForm({ ...form, name: e.target.value })}
                  placeholder="e.g. Research Agent"
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300">Role Profile</label>
                <select
                  value={form.role}
                  onChange={(e) => setForm({ ...form, role: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                >
                  {ROLE_OPTIONS.map((r) => (
                    <option key={r.value} value={r.value}>
                      {r.label}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-medium text-slate-300">Purpose</label>
                <textarea
                  rows={2}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Describe what tasks this agent performs..."
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowRegister(false)}
                  className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white shadow-glow disabled:opacity-50"
                >
                  {submitting ? "Provisioning..." : "Register Agent"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {selectedAgent && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-lg border-slate-700 p-6">
            <div className="flex items-start justify-between">
              <div>
                <h3 className="text-base font-semibold text-white">{selectedAgent.name}</h3>
                <p className="font-mono text-xs text-slate-400">{selectedAgent.id}</p>
              </div>
              <button type="button" onClick={() => setSelectedAgent(null)} className="text-slate-400">
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-3 text-xs">
              <p className="text-slate-300">{selectedAgent.description || "No description provided."}</p>
              <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-[#080B14] p-3">
                <div>
                  <span className="text-slate-500">Status</span>
                  <div className="mt-1">
                    <StatusBadge value={selectedAgent.status} />
                  </div>
                </div>
                <div>
                  <span className="text-slate-500">Role</span>
                  <p className="mt-1 font-mono uppercase text-violet-300">{selectedAgent.role}</p>
                </div>
                <div>
                  <span className="text-slate-500">Created</span>
                  <p className="mt-1 font-mono text-slate-300">
                    {new Date(selectedAgent.created_at).toLocaleString()}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Last Authenticated</span>
                  <p className="mt-1 font-mono text-slate-300">
                    {selectedAgent.last_seen_at
                      ? new Date(selectedAgent.last_seen_at).toLocaleString()
                      : "Never"}
                  </p>
                </div>
              </div>
            </div>
            <div className="mt-5 flex justify-end">
              <button
                type="button"
                onClick={() => setSelectedAgent(null)}
                className="rounded-xl bg-slate-800 px-4 py-2 text-xs font-medium text-white"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {issuedKeyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-md border-emerald-500/40 p-6">
            <div className="flex items-center gap-2.5">
              <KeyRound className="h-5 w-5 text-emerald-300" />
              <h3 className="text-base font-semibold text-white">
                One-Time API Key — {issuedKeyModal.agentName}
              </h3>
            </div>
            <p className="mt-2 text-xs text-amber-200">{issuedKeyModal.warning}</p>
            <div className="mt-3 flex items-center gap-2 rounded-xl border border-slate-700 bg-[#080B14] p-3">
              <code className="flex-1 break-all font-mono text-xs text-emerald-300">
                {issuedKeyModal.issuedKey}
              </code>
              <button
                type="button"
                onClick={handleCopy}
                className="rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-white hover:bg-slate-800"
              >
                {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
              </button>
            </div>
            <div className="mt-4 flex justify-end">
              <button
                type="button"
                onClick={() => setIssuedKeyModal(null)}
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
