import { useState } from "react";
import { Edit3, Info, Plus, ShieldAlert, Trash2, X } from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function PermissionManagement() {
  const { agents, policies, addPolicy, updatePolicy, revokePolicy } = useSentinel();
  const [showAdd, setShowAdd] = useState(false);
  const [editingPolicy, setEditingPolicy] = useState(null);

  const [newPolicy, setNewPolicy] = useState({
    agentId: agents[0]?.id || "agt-res-01",
    resource: "sandbox/reports/*",
    read: true,
    write: false,
    delete: false,
    riskLevel: "LOW",
    explanation: "Allow reading report outputs without modifying source files.",
  });

  const handleToggle = (policy, field) => {
    const nextVal = !policy[field];
    const nextRead = field === "read" ? nextVal : policy.read;
    const nextWrite = field === "write" ? nextVal : policy.write;
    const nextDelete = field === "delete" ? nextVal : policy.delete;
    const nextRisk = nextDelete ? "HIGH" : nextWrite ? "MEDIUM" : "LOW";
    updatePolicy(policy.id, {
      [field]: nextVal,
      riskLevel: nextRisk,
      explanation: `Agent can ${[
        nextRead && "read",
        nextWrite && "write (with HITL)",
        nextDelete && "delete (with HITL)",
      ]
        .filter(Boolean)
        .join(", ") || "perform no actions on"} '${policy.resource}'.`,
    });
  };

  const handleCreatePolicy = (e) => {
    e.preventDefault();
    const agent = agents.find((a) => a.id === newPolicy.agentId) || agents[0];
    addPolicy({
      ...newPolicy,
      agentId: agent?.id || newPolicy.agentId,
      agentName: agent?.name || "Selected Agent",
    });
    setShowAdd(false);
    setNewPolicy({
      agentId: agents[0]?.id || "",
      resource: "sandbox/reports/*",
      read: true,
      write: false,
      delete: false,
      riskLevel: "LOW",
      explanation: "Allow reading report outputs without modifying source files.",
    });
  };

  const handleSaveEdit = (e) => {
    e.preventDefault();
    if (!editingPolicy) return;
    updatePolicy(editingPolicy.id, {
      resource: editingPolicy.resource,
      read: editingPolicy.read,
      write: editingPolicy.write,
      delete: editingPolicy.delete,
      riskLevel: editingPolicy.riskLevel,
      explanation: editingPolicy.explanation,
    });
    setEditingPolicy(null);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white">Permissions &amp; Policies</h1>
          <p className="mt-1 text-xs text-slate-400">
            Least-privilege rules defining what each AI agent can read, write, or delete.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setShowAdd(true)}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow hover:from-blue-500 hover:to-violet-500"
        >
          <Plus className="h-4 w-4" />
          Add Policy
        </button>
      </div>

      {/* Simple Language Guide */}
      <div className="glass-card grid grid-cols-1 gap-4 border-blue-500/20 p-4 md:grid-cols-3">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          <div>
            <p className="text-xs font-semibold text-white">Read (Low Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Lets an agent view files or query data without changing anything on disk.
            </p>
          </div>
        </div>
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <p className="text-xs font-semibold text-white">Write (Medium Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Lets an agent create or edit files inside sandboxed folders (paused for approval).
            </p>
          </div>
        </div>
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <div>
            <p className="text-xs font-semibold text-white">Delete (High Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Irreversible removal. Always blocked on protected vaults and requires human sign-off.
            </p>
          </div>
        </div>
      </div>

      {/* Policy Cards / Matrix */}
      <div className="space-y-4">
        {policies.map((pol) => (
          <div key={pol.id} className="glass-card-hover p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <span className="text-sm font-semibold text-white">{pol.agentName}</span>
                  <code className="rounded-lg border border-slate-800 bg-[#080B14] px-2 py-0.5 font-mono text-xs text-blue-300">
                    {pol.resource}
                  </code>
                  <StatusBadge value={pol.riskLevel} />
                  <StatusBadge value={pol.status} />
                </div>
                <p className="mt-2 text-xs text-slate-400">{pol.explanation}</p>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setEditingPolicy({ ...pol })}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-blue-500/40"
                >
                  <Edit3 className="h-3.5 w-3.5" />
                  Edit
                </button>
                <button
                  type="button"
                  onClick={() => revokePolicy(pol.id)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Revoke
                </button>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap gap-3 border-t border-slate-800/80 pt-4">
              {[
                { key: "read", label: "Read Access" },
                { key: "write", label: "Write Access" },
                { key: "delete", label: "Delete Access" },
              ].map(({ key, label }) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => handleToggle(pol, key)}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition ${
                    pol[key]
                      ? "border-blue-500/40 bg-blue-500/15 text-blue-200"
                      : "border-slate-800 bg-[#080B14] text-slate-500 hover:text-slate-300"
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      pol[key] ? "bg-blue-400" : "bg-slate-600"
                    }`}
                  />
                  {label}: {pol[key] ? "Allowed" : "Denied"}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      {/* Add Policy Modal */}
      {showAdd && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-md border-blue-500/35 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">Add Agent Policy</h3>
              <button type="button" onClick={() => setShowAdd(false)} className="text-slate-400">
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleCreatePolicy} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="block font-medium text-slate-300">Target Agent</label>
                <select
                  value={newPolicy.agentId}
                  onChange={(e) => setNewPolicy({ ...newPolicy, agentId: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-white"
                >
                  {agents.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.name}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block font-medium text-slate-300">Resource Scope</label>
                <input
                  required
                  value={newPolicy.resource}
                  onChange={(e) => setNewPolicy({ ...newPolicy, resource: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-white"
                />
              </div>

              <div className="flex gap-4">
                {["read", "write", "delete"].map((k) => (
                  <label key={k} className="inline-flex items-center gap-1.5 capitalize text-slate-200">
                    <input
                      type="checkbox"
                      checked={newPolicy[k]}
                      onChange={(e) => setNewPolicy({ ...newPolicy, [k]: e.target.checked })}
                    />
                    {k}
                  </label>
                ))}
              </div>

              <div>
                <label className="block font-medium text-slate-300">Risk Classification</label>
                <select
                  value={newPolicy.riskLevel}
                  onChange={(e) => setNewPolicy({ ...newPolicy, riskLevel: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-white"
                >
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                </select>
              </div>

              <div>
                <label className="block font-medium text-slate-300">Plain-Language Explanation</label>
                <textarea
                  rows={2}
                  value={newPolicy.explanation}
                  onChange={(e) => setNewPolicy({ ...newPolicy, explanation: e.target.value })}
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-white"
                />
              </div>

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setShowAdd(false)}
                  className="rounded-xl border border-slate-700 px-3.5 py-2 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-blue-600 px-4 py-2 font-semibold text-white"
                >
                  Create Policy
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Policy Modal */}
      {editingPolicy && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="glass-card w-full max-w-md border-violet-500/35 p-6">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-semibold text-white">
                Edit Policy — {editingPolicy.agentName}
              </h3>
              <button
                type="button"
                onClick={() => setEditingPolicy(null)}
                className="text-slate-400"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSaveEdit} className="mt-4 space-y-4 text-xs">
              <div>
                <label className="block font-medium text-slate-300">Resource Scope</label>
                <input
                  required
                  value={editingPolicy.resource}
                  onChange={(e) =>
                    setEditingPolicy({ ...editingPolicy, resource: e.target.value })
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-white"
                />
              </div>

              <div className="flex gap-4">
                {["read", "write", "delete"].map((k) => (
                  <label key={k} className="inline-flex items-center gap-1.5 capitalize text-slate-200">
                    <input
                      type="checkbox"
                      checked={editingPolicy[k]}
                      onChange={(e) =>
                        setEditingPolicy({ ...editingPolicy, [k]: e.target.checked })
                      }
                    />
                    {k}
                  </label>
                ))}
              </div>

              <div>
                <label className="block font-medium text-slate-300">Risk Level</label>
                <select
                  value={editingPolicy.riskLevel}
                  onChange={(e) =>
                    setEditingPolicy({ ...editingPolicy, riskLevel: e.target.value })
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-white"
                >
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                </select>
              </div>

              <div>
                <label className="block font-medium text-slate-300">Explanation</label>
                <textarea
                  rows={2}
                  value={editingPolicy.explanation}
                  onChange={(e) =>
                    setEditingPolicy({ ...editingPolicy, explanation: e.target.value })
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-white"
                />
              </div>

              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setEditingPolicy(null)}
                  className="rounded-xl border border-slate-700 px-3.5 py-2 text-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="rounded-xl bg-violet-600 px-4 py-2 font-semibold text-white"
                >
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
