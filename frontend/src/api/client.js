const TOKEN_KEY = "sentinel_admin_token";

export function getAdminToken() {
  return sessionStorage.getItem(TOKEN_KEY) || "";
}

export function setAdminToken(token) {
  if (token) {
    sessionStorage.setItem(TOKEN_KEY, token.trim());
  } else {
    sessionStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  constructor(message, status, data) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

async function request(path, options = {}) {
  const { admin = true, headers = {}, body, ...rest } = options;
  const finalHeaders = {
    "Content-Type": "application/json",
    ...headers,
  };

  if (admin) {
    const token = getAdminToken();
    if (token) {
      finalHeaders["X-Admin-Token"] = token;
    }
  }

  const response = await fetch(path, {
    ...rest,
    headers: finalHeaders,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!response.ok) {
    const msg =
      (data && (data.detail?.reason || data.detail || data.reason || data.message)) ||
      `Request failed with status ${response.status}`;
    throw new ApiError(typeof msg === "string" ? msg : JSON.stringify(msg), response.status, data);
  }

  return data;
}

export const sentinelApi = {
  health: () => request("/health", { admin: false }),

  // Agents
  listAgents: () => request("/api/v1/agents"),
  registerAgent: (payload) => request("/api/v1/agents", { method: "POST", body: payload }),
  revokeAgent: (agentId) => request(`/api/v1/agents/${agentId}/revoke`, { method: "POST" }),
  activateAgent: (agentId) => request(`/api/v1/agents/${agentId}/activate`, { method: "POST" }),
  rotateAgentKey: (agentId) => request(`/api/v1/agents/${agentId}/rotate-key`, { method: "POST" }),

  // Autonomous AI Agent (Gemini LLM + PEP)
  getAiStatus: () => request("/api/v1/ai/status"),
  bootstrapDemoAgents: () => request("/api/v1/ai/bootstrap-demo", { method: "POST" }),
  runAiTask: (agentId, task) =>
    request("/api/v1/ai/run", { method: "POST", body: { agent_id: agentId, task } }),
  resumeAiRun: (runId) => request(`/api/v1/ai/runs/${runId}/resume`, { method: "POST" }),
  listAiRuns: (limit = 25) => request(`/api/v1/ai/runs?limit=${limit}`),

  // Permissions
  listRoleTemplates: () => request("/api/v1/permissions/roles"),
  getAgentPermissions: (agentId) => request(`/api/v1/permissions/agents/${agentId}`),
  replaceAgentPermissions: (agentId, rules) =>
    request(`/api/v1/permissions/agents/${agentId}`, { method: "PUT", body: { rules } }),
  applyRoleDefaults: (agentId, role) =>
    request(`/api/v1/permissions/agents/${agentId}/apply-role/${role}`, { method: "POST" }),
  evaluatePermission: (agentId, action, resource) =>
    request(`/api/v1/permissions/agents/${agentId}/evaluate`, {
      method: "POST",
      body: { action, resource },
    }),

  // Agent Gateway (authenticated via X-Agent-Key)
  executeGatewayTool: async (agentKey, payload) => {
    const res = await fetch("/api/v1/gateway/execute", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Agent-Key": agentKey.trim(),
      },
      body: JSON.stringify(payload),
    });
    const data = await res.json();
    return { httpStatus: res.status, data };
  },

  // Approvals
  listApprovals: (statusFilter) => {
    const qs = statusFilter ? `?status=${encodeURIComponent(statusFilter)}` : "";
    return request(`/api/v1/approvals${qs}`);
  },
  approveRequest: (approvalId, note = "") =>
    request(`/api/v1/approvals/${approvalId}/approve`, { method: "POST", body: { note } }),
  rejectRequest: (approvalId, note = "") =>
    request(`/api/v1/approvals/${approvalId}/reject`, { method: "POST", body: { note } }),

  // Audit, Integrity Verification, Alerts & Monitoring
  getStats: () => request("/api/v1/audit/stats"),
  getMonitoring: () => request("/api/v1/audit/monitoring"),
  listToolRequests: (limit = 50) => request(`/api/v1/audit/requests?limit=${limit}`),
  verifyAuditChain: () => request("/api/v1/audit/verify"),
  getSecurityAlerts: (limit = 25) => request(`/api/v1/audit/alerts?limit=${limit}`),
  listAuditLogs: ({ agentId, decision, limit = 150 } = {}) => {
    const params = new URLSearchParams();
    if (agentId) params.set("agent_id", agentId);
    if (decision) params.set("decision", decision);
    params.set("limit", String(limit));
    return request(`/api/v1/audit?${params.toString()}`);
  },

  // Attack Simulation Lab
  listScenarios: () => request("/api/v1/simulation/scenarios"),
  runScenario: (scenarioId) =>
    request("/api/v1/simulation/run", { method: "POST", body: { scenario_id: scenarioId } }),
  runAllScenarios: () => request("/api/v1/simulation/run-all", { method: "POST" }),

  // Settings
  getSettings: () => request("/api/v1/settings"),
  updateSettings: (approvalTtlSeconds) =>
    request("/api/v1/settings", {
      method: "PUT",
      body: { approval_ttl_seconds: Number(approvalTtlSeconds) },
    }),
};
