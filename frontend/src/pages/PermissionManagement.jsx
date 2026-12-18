import { useEffect, useState } from "react";
import { Info, KeyRound, Play, Plus, Save, ShieldAlert, Trash2 } from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function PermissionManagement() {
  const { agents, authenticated, refreshAll, setAuthModalOpen } = useSentinel();
  const [roles, setRoles] = useState([]);
  const [selectedAgentId, setSelectedAgentId] = useState("");
  const [rules, setRules] = useState([]);
  const [newRule, setNewRule] = useState({
    resource_pattern: "sandbox/summaries/*",
    can_read: true,
    can_write: true,
    can_delete: false,
    require_approval: false,
  });
  const [feedback, setFeedback] = useState(null);

  // Live PEP Gateway Tester
  const [agentKey, setAgentKey] = useState("");
  const [toolName, setToolName] = useState("read_file");
  const [argPath, setArgPath] = useState("public/q4_report.md");
  const [argContent, setArgContent] = useState("print('hello from sentinel')");
  const [argExpr, setArgExpr] = useState("(12 + 8) * 3");
  const [approvalId, setApprovalId] = useState("");
  const [gatewayOutput, setGatewayOutput] = useState(null);

  useEffect(() => {
    if (!authenticated) return;
    sentinelApi
      .listRoleTemplates()
      .then(setRoles)
      .catch((err) => setFeedback({ type: "error", text: err.message }));
  }, [authenticated]);

  useEffect(() => {
    if (!selectedAgentId && agents.length > 0) {
      setSelectedAgentId(agents[0].id);
    }
  }, [agents, selectedAgentId]);

  useEffect(() => {
    if (!authenticated || !selectedAgentId) {
      setRules([]);
      return;
    }
    sentinelApi
      .getAgentPermissions(selectedAgentId)
      .then(setRules)
      .catch((err) => setFeedback({ type: "error", text: err.message }));
  }, [authenticated, selectedAgentId]);

  const togglePerm = (idx, field) => {
    setRules((prev) => prev.map((r, i) => (i === idx ? { ...r, [field]: !r[field] } : r)));
  };

  const addRule = () => {
    if (!newRule.resource_pattern.trim()) return;
    setRules((prev) => [...prev, { ...newRule }]);
    setNewRule({
      resource_pattern: "",
      can_read: true,
      can_write: false,
      can_delete: false,
      require_approval: null,
    });
  };

  const saveRules = async () => {
    try {
      const payload = rules.map((r) => ({
        resource_pattern: r.resource_pattern,
        can_read: Boolean(r.can_read),
        can_write: Boolean(r.can_write),
        can_delete: Boolean(r.can_delete),
        require_approval: r.require_approval === undefined ? null : r.require_approval,
      }));
      const saved = await sentinelApi.replaceAgentPermissions(selectedAgentId, payload);
      setRules(saved);
      setFeedback({ type: "success", text: "Least-privilege policies saved to SQLite." });
      await refreshAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const applyRole = async (role) => {
    try {
      const saved = await sentinelApi.applyRoleDefaults(selectedAgentId, role);
      setRules(saved);
      setFeedback({ type: "success", text: `Applied '${role}' role template.` });
      await refreshAll();
    } catch (err) {
      setFeedback({ type: "error", text: err.message });
    }
  };

  const runGatewayCall = async (e) => {
    e.preventDefault();
    let args = {};
    if (toolName === "list_files") args = { directory: argPath || "public" };
    else if (toolName === "read_file" || toolName === "delete_file") args = { path: argPath };
    else if (toolName === "write_file") args = { path: argPath, content: argContent };
    else if (toolName === "calculate") args = { expression: argExpr };

    try {
      const res = await sentinelApi.executeGatewayTool(agentKey, {
        tool_name: toolName,
        arguments: args,
        approval_id: approvalId.trim() || null,
      });
      setGatewayOutput(res);
      if (res.data?.approval_id) setApprovalId(res.data.approval_id);
      await refreshAll();
    } catch (err) {
      setGatewayOutput({ httpStatus: 0, data: { error: err.message } });
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <KeyRound className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Manage Permissions</h2>
        <p className="mt-1 text-xs text-slate-400">
          Connect your administrator token to configure RBAC rules and test the Security Gateway.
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
      <div className="glass-card grid grid-cols-1 gap-4 border-blue-500/20 p-4 md:grid-cols-3">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
          <div>
            <p className="text-xs font-semibold text-white">Read (Low Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Lets an agent view permitted files without altering data.
            </p>
          </div>
        </div>
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <p className="text-xs font-semibold text-white">Write (Medium/High Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Pauses for HITL approval by default unless explicitly pre-authorized in sandbox.
            </p>
          </div>
        </div>
        <div className="flex items-start gap-3">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <div>
            <p className="text-xs font-semibold text-white">Delete (High Risk)</p>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Always blocked on protected/* and requires human sign-off elsewhere.
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="glass-card p-5 xl:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-sm font-semibold text-white">Agent RBAC Policy Editor</h2>
              <p className="text-xs text-slate-400">
                Deny-by-default rules stored in SQLite. Unmatched paths are rejected.
              </p>
            </div>
            <select
              value={selectedAgentId}
              onChange={(e) => setSelectedAgentId(e.target.value)}
              className="rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white"
            >
              {agents.length === 0 && <option value="">No agents registered</option>}
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} ({a.role})
                </option>
              ))}
            </select>
          </div>

          {feedback && (
            <div
              className={`mt-4 rounded-xl border px-3 py-2 text-xs ${
                feedback.type === "error"
                  ? "border-rose-500/30 bg-rose-500/10 text-rose-200"
                  : "border-emerald-500/30 bg-emerald-500/10 text-emerald-200"
              }`}
            >
              {feedback.text}
            </div>
          )}

          <div className="mt-4 overflow-x-auto rounded-xl border border-slate-800">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-900/50 text-slate-400">
                <tr>
                  <th className="px-4 py-2.5 font-medium">Resource Pattern</th>
                  <th className="px-4 py-2.5 text-center font-medium">Read</th>
                  <th className="px-4 py-2.5 text-center font-medium">Write</th>
                  <th className="px-4 py-2.5 text-center font-medium">Delete</th>
                  <th className="px-4 py-2.5 text-center font-medium">HITL Mode</th>
                  <th className="px-4 py-2.5 text-right font-medium">Revoke</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {rules.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-slate-500">
                      Zero rules assigned (strict default DENY).
                    </td>
                  </tr>
                ) : (
                  rules.map((r, idx) => (
                    <tr key={`${r.resource_pattern}-${idx}`}>
                      <td className="px-4 py-2.5 font-mono text-blue-300">{r.resource_pattern}</td>
                      {["can_read", "can_write", "can_delete"].map((field) => (
                        <td key={field} className="px-4 py-2.5 text-center">
                          <input
                            type="checkbox"
                            checked={Boolean(r[field])}
                            onChange={() => togglePerm(idx, field)}
                            className="h-4 w-4 rounded border-slate-600 bg-obsidian text-blue-500"
                          />
                        </td>
                      ))}
                      <td className="px-4 py-2.5 text-center font-mono text-[11px] text-slate-300">
                        {r.require_approval === false
                          ? "Pre-Auth"
                          : r.require_approval === true
                          ? "Strict HITL"
                          : "Risk Default"}
                      </td>
                      <td className="px-4 py-2.5 text-right">
                        <button
                          type="button"
                          onClick={() => setRules((prev) => prev.filter((_, i) => i !== idx))}
                          className="text-slate-400 hover:text-rose-400"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <input
              value={newRule.resource_pattern}
              onChange={(e) => setNewRule({ ...newRule, resource_pattern: e.target.value })}
              placeholder="Resource pattern (e.g. sandbox/*)"
              className="flex-1 rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
            />
            <label className="inline-flex items-center gap-1 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={newRule.can_read}
                onChange={(e) => setNewRule({ ...newRule, can_read: e.target.checked })}
              />
              R
            </label>
            <label className="inline-flex items-center gap-1 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={newRule.can_write}
                onChange={(e) => setNewRule({ ...newRule, can_write: e.target.checked })}
              />
              W
            </label>
            <label className="inline-flex items-center gap-1 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={newRule.can_delete}
                onChange={(e) => setNewRule({ ...newRule, can_delete: e.target.checked })}
              />
              D
            </label>
            <button
              type="button"
              onClick={addRule}
              className="inline-flex items-center gap-1 rounded-xl border border-slate-700 bg-slate-800 px-3 py-2 text-xs text-white hover:bg-slate-700"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Policy
            </button>
            <button
              type="button"
              disabled={!selectedAgentId}
              onClick={saveRules}
              className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-500 disabled:opacity-50"
            >
              <Save className="h-3.5 w-3.5" />
              Save Policy
            </button>
          </div>
        </div>

        <div className="glass-card p-5">
          <h2 className="text-sm font-semibold text-white">RBAC Role Templates</h2>
          <p className="mt-1 text-xs text-slate-400">Apply predefined least-privilege defaults.</p>
          <div className="mt-4 space-y-2.5">
            {roles.map((rt) => (
              <div key={rt.role} className="rounded-xl border border-slate-800 bg-[#080B14] p-3">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-xs font-semibold uppercase text-violet-300">
                    {rt.role}
                  </span>
                  <button
                    type="button"
                    disabled={!selectedAgentId}
                    onClick={() => applyRole(rt.role)}
                    className="rounded-lg border border-violet-500/30 bg-violet-500/10 px-2.5 py-1 text-[11px] font-medium text-violet-200 hover:bg-violet-500/20 disabled:opacity-50"
                  >
                    Apply
                  </button>
                </div>
                <p className="mt-1 text-[11px] text-slate-400">{rt.description}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Direct Security Gateway Tester */}
      <div className="glass-card border-blue-500/25 p-5">
        <h2 className="text-sm font-semibold text-white">Security Gateway Tester (X-Agent-Key PEP)</h2>
        <p className="mt-1 text-xs text-slate-400">
          Test raw API-key-authenticated tool calls directly against <code className="text-blue-300">POST /api/v1/gateway/execute</code>.
        </p>

        <form onSubmit={runGatewayCall} className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="block text-xs text-slate-300">Agent API Key</label>
            <input
              required
              type="password"
              value={agentKey}
              onChange={(e) => setAgentKey(e.target.value)}
              placeholder="sk-sentinel-..."
              className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-300">Tool</label>
            <select
              value={toolName}
              onChange={(e) => setToolName(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white"
            >
              <option value="read_file">read_file</option>
              <option value="list_files">list_files</option>
              <option value="write_file">write_file</option>
              <option value="delete_file">delete_file</option>
              <option value="calculate">calculate</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-300">Approval ID (optional)</label>
            <input
              value={approvalId}
              onChange={(e) => setApprovalId(e.target.value)}
              placeholder="apr_..."
              className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          {toolName === "calculate" ? (
            <div className="md:col-span-3">
              <label className="block text-xs text-slate-300">Expression</label>
              <input
                value={argExpr}
                onChange={(e) => setArgExpr(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
              />
            </div>
          ) : (
            <div className={toolName === "write_file" ? "md:col-span-1" : "md:col-span-3"}>
              <label className="block text-xs text-slate-300">
                {toolName === "list_files" ? "Directory" : "Workspace Path"}
              </label>
              <input
                value={argPath}
                onChange={(e) => setArgPath(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
              />
            </div>
          )}

          {toolName === "write_file" && (
            <div className="md:col-span-2">
              <label className="block text-xs text-slate-300">Content</label>
              <input
                value={argContent}
                onChange={(e) => setArgContent(e.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 font-mono text-xs text-white"
              />
            </div>
          )}

          <div className="flex items-end">
            <button
              type="submit"
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2 text-xs font-semibold text-white"
            >
              <Play className="h-3.5 w-3.5" />
              Execute via PEP
            </button>
          </div>
        </form>

        {gatewayOutput && (
          <div className="mt-4 rounded-xl border border-slate-800 bg-[#080B14] p-4">
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs text-slate-400">
                HTTP {gatewayOutput.httpStatus}
              </span>
              {gatewayOutput.data?.decision && <StatusBadge value={gatewayOutput.data.decision} />}
              {gatewayOutput.data?.risk_level && (
                <StatusBadge value={gatewayOutput.data.risk_level} />
              )}
            </div>
            <pre className="overflow-x-auto font-mono text-xs text-slate-200">
              {JSON.stringify(gatewayOutput.data, null, 2)}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}
