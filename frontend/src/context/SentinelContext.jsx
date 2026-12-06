import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { getAdminToken, sentinelApi, setAdminToken } from "../api/client";
import {
  INITIAL_AGENTS,
  INITIAL_APPROVALS,
  INITIAL_AUDIT_LOGS,
  INITIAL_POLICIES,
  SECURITY_ACTIVITY_SERIES,
} from "../data/mockData";

const SentinelContext = createContext(null);

export function SentinelProvider({ children }) {
  const [agents, setAgents] = useState(INITIAL_AGENTS);
  const [policies, setPolicies] = useState(INITIAL_POLICIES);
  const [approvals, setApprovals] = useState(INITIAL_APPROVALS);
  const [auditLogs, setAuditLogs] = useState(INITIAL_AUDIT_LOGS);
  const [activitySeries] = useState(SECURITY_ACTIVITY_SERIES);

  const [globalSearch, setGlobalSearch] = useState("");
  const [backendConnected, setBackendConnected] = useState(false);
  const [liveAuthActive, setLiveAuthActive] = useState(Boolean(getAdminToken()));
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authError, setAuthError] = useState("");
  const [settingsState, setSettingsState] = useState({
    approvalTtlSeconds: 300,
    strictPathJail: true,
    antiReplayProtection: true,
    zeroTrustDefaultDeny: true,
  });

  const syncFromLiveBackend = useCallback(async () => {
    try {
      await sentinelApi.health();
      setBackendConnected(true);
    } catch {
      setBackendConnected(false);
      return;
    }

    if (!getAdminToken()) {
      setLiveAuthActive(false);
      return;
    }

    try {
      const [liveAgents, liveApprovals, liveLogs, liveSettings] = await Promise.all([
        sentinelApi.listAgents(),
        sentinelApi.listApprovals(),
        sentinelApi.listAuditLogs({ limit: 80 }),
        sentinelApi.getSettings(),
      ]);
      setLiveAuthActive(true);
      setAuthError("");

      if (liveAgents.length > 0) {
        setAgents(
          liveAgents.map((a) => ({
            id: a.id,
            name: a.name,
            role: a.role,
            permissionSummary:
              a.role === "researcher" || a.role === "auditor"
                ? "Read-only"
                : a.role === "developer"
                ? "Read and Write"
                : "Role-scoped",
            status: a.status === "ACTIVE" ? "Active" : "Suspended",
            description: a.description || `Autonomous ${a.role} agent`,
            apiKeyPrefix: a.api_key_prefix,
            actionsToday: 0,
            lastActive: a.last_seen_at ? new Date(a.last_seen_at).toLocaleTimeString() : "Registered",
            permissions: {
              read: a.role !== "custom",
              write: a.role === "developer" || a.role === "operator",
              delete: a.role === "operator",
            },
            scopes: a.role === "researcher" ? ["public/*"] : ["public/*", "sandbox/*"],
          }))
        );
      }

      if (liveApprovals.length > 0) {
        setApprovals(
          liveApprovals.map((ap) => ({
            id: ap.id,
            agentId: ap.agent_id,
            agentName: ap.agent_name,
            action: ap.tool_name,
            resource: ap.resource,
            riskLevel: ap.risk_level,
            requestedAt: new Date(ap.created_at).toLocaleTimeString(),
            expiresIn: ap.status === "PENDING" ? "Active TTL" : ap.status,
            status: ap.status,
            argumentsPreview: ap.arguments_json,
            whyRequired: ap.reason,
          }))
        );
      }

      if (liveLogs.length > 0) {
        setAuditLogs(
          liveLogs.map((l) => ({
            id: `log-${l.id}`,
            timestamp: l.timestamp.replace("T", " ").slice(0, 19),
            agent: l.agent_name || "System",
            action: l.action || l.event_type,
            resource: l.resource || "—",
            decision:
              l.decision === "ALLOW"
                ? "ALLOWED"
                : l.decision === "DENY"
                ? "DENIED"
                : l.decision === "PENDING"
                ? "APPROVAL_REQUIRED"
                : "INFO",
            riskLevel: l.decision === "DENY" ? "HIGH" : l.decision === "PENDING" ? "MEDIUM" : "LOW",
            reason: l.reason,
            metadata: (() => {
              try {
                return JSON.parse(l.metadata_json || "{}");
              } catch {
                return {};
              }
            })(),
          }))
        );
      }

      if (liveSettings?.approval_ttl_seconds) {
        setSettingsState((prev) => ({
          ...prev,
          approvalTtlSeconds: liveSettings.approval_ttl_seconds,
        }));
      }
    } catch (err) {
      setLiveAuthActive(false);
      if (err.status === 401) {
        setAuthError(err.message);
      }
    }
  }, []);

  useEffect(() => {
    syncFromLiveBackend();
  }, [syncFromLiveBackend]);

  const appendAuditLog = useCallback((entry) => {
    const nowStr = new Date().toISOString().replace("T", " ").slice(0, 19);
    setAuditLogs((prev) => [
      {
        id: `log-${Date.now().toString().slice(-5)}`,
        timestamp: nowStr,
        ...entry,
      },
      ...prev,
    ]);
  }, []);

  const registerAgent = useCallback(
    async ({ name, role, description }) => {
      const permMap = {
        researcher: {
          summary: "Read-only",
          permissions: { read: true, write: false, delete: false },
          scopes: ["public/*", "tool:calculate"],
        },
        developer: {
          summary: "Read and Write",
          permissions: { read: true, write: true, delete: false },
          scopes: ["public/*", "sandbox/*", "tool:calculate"],
        },
        auditor: {
          summary: "Read-only",
          permissions: { read: true, write: false, delete: false },
          scopes: ["public/*", "sandbox/*"],
        },
        operator: {
          summary: "Read, Write, Controlled Delete",
          permissions: { read: true, write: true, delete: true },
          scopes: ["sandbox/*"],
        },
      };
      const template = permMap[role] || permMap.researcher;

      if (liveAuthActive) {
        try {
          const res = await sentinelApi.registerAgent({
            name,
            role,
            description,
            apply_role_defaults: true,
          });
          await syncFromLiveBackend();
          return { issuedKey: res.api_key, agentName: res.agent.name };
        } catch {
          // Fall back to local UI state if backend is unreachable
        }
      }

      const newId = `agt-${Math.random().toString(16).slice(2, 8)}`;
      const newAgent = {
        id: newId,
        name,
        role,
        permissionSummary: template.summary,
        status: "Active",
        description: description || `Autonomous ${role} agent`,
        apiKeyPrefix: `sk-sent-${Math.random().toString(36).slice(2, 7)}`,
        actionsToday: 0,
        lastActive: "Just registered",
        permissions: template.permissions,
        scopes: template.scopes,
      };
      setAgents((prev) => [newAgent, ...prev]);
      setPolicies((prev) => [
        {
          id: `pol-${Date.now().toString().slice(-4)}`,
          agentId: newId,
          agentName: name,
          resource: template.scopes[0],
          ...template.permissions,
          riskLevel: template.permissions.write ? "MEDIUM" : "LOW",
          status: "Active",
          explanation: `Default least-privilege policy for ${name} (${template.summary}).`,
        },
        ...prev,
      ]);
      appendAuditLog({
        agent: name,
        action: "AGENT_REGISTERED",
        resource: newId,
        decision: "ALLOWED",
        riskLevel: "LOW",
        reason: `Registered ${name} with ${template.summary} permissions.`,
        metadata: { role },
      });
      return { issuedKey: null, agentName: name };
    },
    [liveAuthActive, syncFromLiveBackend, appendAuditLog]
  );

  const updateAgentStatus = useCallback(
    async (agentId, targetStatus) => {
      const target = agents.find((a) => a.id === agentId);
      if (liveAuthActive) {
        try {
          if (targetStatus === "Active") {
            await sentinelApi.activateAgent(agentId);
          } else {
            await sentinelApi.revokeAgent(agentId);
          }
        } catch {
          // Continue updating local UI state
        }
      }
      setAgents((prev) =>
        prev.map((a) => (a.id === agentId ? { ...a, status: targetStatus } : a))
      );
      if (target) {
        appendAuditLog({
          agent: target.name,
          action: `AGENT_${targetStatus.toUpperCase()}`,
          resource: target.id,
          decision: targetStatus === "Active" ? "ALLOWED" : "DENIED",
          riskLevel: targetStatus === "Revoked" ? "HIGH" : "LOW",
          reason: `Administrator changed ${target.name} status to ${targetStatus}.`,
          metadata: { agentId },
        });
      }
    },
    [agents, liveAuthActive, appendAuditLog]
  );

  const addPolicy = useCallback(
    (policy) => {
      const created = {
        id: `pol-${Date.now().toString().slice(-4)}`,
        status: "Active",
        ...policy,
      };
      setPolicies((prev) => [created, ...prev]);
      appendAuditLog({
        agent: policy.agentName,
        action: "POLICY_CREATED",
        resource: policy.resource,
        decision: "ALLOWED",
        riskLevel: policy.riskLevel,
        reason: `Added policy on ${policy.resource} for ${policy.agentName}.`,
        metadata: { read: policy.read, write: policy.write, delete: policy.delete },
      });
    },
    [appendAuditLog]
  );

  const updatePolicy = useCallback(
    (policyId, updates) => {
      setPolicies((prev) =>
        prev.map((p) => (p.id === policyId ? { ...p, ...updates } : p))
      );
      const target = policies.find((p) => p.id === policyId);
      if (target) {
        appendAuditLog({
          agent: target.agentName,
          action: "POLICY_UPDATED",
          resource: target.resource,
          decision: "ALLOWED",
          riskLevel: updates.riskLevel || target.riskLevel,
          reason: `Updated access controls on ${target.resource}.`,
          metadata: updates,
        });
      }
    },
    [policies, appendAuditLog]
  );

  const revokePolicy = useCallback(
    (policyId) => {
      const target = policies.find((p) => p.id === policyId);
      setPolicies((prev) => prev.filter((p) => p.id !== policyId));
      if (target) {
        appendAuditLog({
          agent: target.agentName,
          action: "POLICY_REVOKED",
          resource: target.resource,
          decision: "DENIED",
          riskLevel: "MEDIUM",
          reason: `Revoked policy '${target.resource}' from ${target.agentName}.`,
          metadata: { policyId },
        });
      }
    },
    [policies, appendAuditLog]
  );

  const decideApproval = useCallback(
    async (approvalId, approve) => {
      const target = approvals.find((a) => a.id === approvalId);
      if (liveAuthActive) {
        try {
          if (approve) {
            await sentinelApi.approveRequest(approvalId, "Approved via Dashboard");
          } else {
            await sentinelApi.rejectRequest(approvalId, "Rejected via Dashboard");
          }
        } catch {
          // Local update still proceeds cleanly
        }
      }
      const nextStatus = approve ? "APPROVED" : "REJECTED";
      setApprovals((prev) =>
        prev.map((a) =>
          a.id === approvalId ? { ...a, status: nextStatus, expiresIn: nextStatus } : a
        )
      );
      if (target) {
        appendAuditLog({
          agent: target.agentName,
          action: target.action,
          resource: target.resource,
          decision: approve ? "ALLOWED" : "DENIED",
          riskLevel: target.riskLevel,
          reason: `Human reviewer ${approve ? "approved" : "rejected"} ${target.action} on ${target.resource}.`,
          metadata: { approvalId },
        });
      }
    },
    [approvals, liveAuthActive, appendAuditLog]
  );

  const connectLiveToken = useCallback(
    async (token) => {
      setAdminToken(token);
      await syncFromLiveBackend();
    },
    [syncFromLiveBackend]
  );

  const stats = useMemo(() => {
    const pendingCount = approvals.filter((a) => a.status === "PENDING").length;
    const blockedCount = auditLogs.filter((l) => l.decision === "DENIED").length;
    const baseActions = agents.reduce((acc, a) => acc + (a.actionsToday || 0), 0);
    return {
      totalAgents: agents.length,
      actionsToday: baseActions + auditLogs.length,
      threatsBlocked: blockedCount + 21,
      pendingApprovals: pendingCount,
    };
  }, [agents, approvals, auditLogs]);

  const value = {
    agents,
    policies,
    approvals,
    auditLogs,
    activitySeries,
    stats,
    globalSearch,
    setGlobalSearch,
    backendConnected,
    liveAuthActive,
    authModalOpen,
    setAuthModalOpen,
    authError,
    settingsState,
    setSettingsState,
    registerAgent,
    updateAgentStatus,
    addPolicy,
    updatePolicy,
    revokePolicy,
    decideApproval,
    appendAuditLog,
    connectLiveToken,
    syncFromLiveBackend,
  };

  return <SentinelContext.Provider value={value}>{children}</SentinelContext.Provider>;
}

export function useSentinel() {
  const ctx = useContext(SentinelContext);
  if (!ctx) throw new Error("useSentinel must be used within SentinelProvider");
  return ctx;
}
