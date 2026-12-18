import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { ApiError, getAdminToken, sentinelApi, setAdminToken } from "../api/client";

const SentinelContext = createContext(null);

export function SentinelProvider({ children }) {
  const [health, setHealth] = useState(null);
  const [stats, setStats] = useState({
    registered_agents: 0,
    active_agents: 0,
    total_tool_requests: 0,
    allowed_requests: 0,
    blocked_requests: 0,
    pending_approvals: 0,
  });
  const [agents, setAgents] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditIntegrity, setAuditIntegrity] = useState(null);
  const [securityAlerts, setSecurityAlerts] = useState([]);
  const [monitoring, setMonitoring] = useState(null);
  const [toolRequests, setToolRequests] = useState([]);
  const [aiStatus, setAiStatus] = useState(null);
  const [aiRuns, setAiRuns] = useState([]);
  const [settingsData, setSettingsData] = useState(null);

  const [globalSearch, setGlobalSearch] = useState("");
  const [loading, setLoading] = useState(false);
  const [backendReachable, setBackendReachable] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authError, setAuthError] = useState("");
  const [lastError, setLastError] = useState("");

  const refreshAll = useCallback(async () => {
    setLoading(true);
    try {
      const h = await sentinelApi.health();
      setHealth(h);
      setBackendReachable(true);
    } catch {
      setBackendReachable(false);
      setAuthenticated(false);
      setLoading(false);
      return false;
    }

    if (!getAdminToken()) {
      setAuthenticated(false);
      setLoading(false);
      return false;
    }

    try {
      const [
        liveStats,
        liveAgents,
        liveApprovals,
        liveLogs,
        liveIntegrity,
        liveAlerts,
        liveMonitoring,
        liveToolReqs,
        liveAiStatus,
        liveAiRuns,
        liveSettings,
      ] = await Promise.all([
        sentinelApi.getStats(),
        sentinelApi.listAgents(),
        sentinelApi.listApprovals(),
        sentinelApi.listAuditLogs({ limit: 150 }),
        sentinelApi.verifyAuditChain(),
        sentinelApi.getSecurityAlerts(20),
        sentinelApi.getMonitoring(),
        sentinelApi.listToolRequests(40),
        sentinelApi.getAiStatus(),
        sentinelApi.listAiRuns(20),
        sentinelApi.getSettings(),
      ]);

      setStats(liveStats);
      setAgents(liveAgents);
      setApprovals(liveApprovals);
      setAuditLogs(liveLogs);
      setAuditIntegrity(liveIntegrity);
      setSecurityAlerts(liveAlerts);
      setMonitoring(liveMonitoring);
      setToolRequests(liveToolReqs);
      setAiStatus(liveAiStatus);
      setAiRuns(liveAiRuns);
      setSettingsData(liveSettings);
      setAuthenticated(true);
      setAuthError("");
      setLastError("");
      return true;
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setAuthenticated(false);
        setAuthError(err.message);
      } else {
        setLastError(err.message || "Failed to fetch live telemetry");
      }
      return false;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const connectWithToken = useCallback(
    async (token) => {
      setAdminToken(token);
      return refreshAll();
    },
    [refreshAll]
  );

  const disconnectToken = useCallback(() => {
    setAdminToken("");
    setAuthenticated(false);
  }, []);

  const value = {
    health,
    stats,
    agents,
    approvals,
    auditLogs,
    auditIntegrity,
    securityAlerts,
    monitoring,
    toolRequests,
    aiStatus,
    aiRuns,
    settingsData,
    globalSearch,
    setGlobalSearch,
    loading,
    backendReachable,
    authenticated,
    authModalOpen,
    setAuthModalOpen,
    authError,
    lastError,
    refreshAll,
    connectWithToken,
    disconnectToken,
  };

  return <SentinelContext.Provider value={value}>{children}</SentinelContext.Provider>;
}

export function useSentinel() {
  const ctx = useContext(SentinelContext);
  if (!ctx) throw new Error("useSentinel must be used inside SentinelProvider");
  return ctx;
}
