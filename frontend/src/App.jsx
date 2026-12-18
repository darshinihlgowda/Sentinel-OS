import { useState } from "react";
import { Route, Routes } from "react-router-dom";
import AdminAuthGate from "./components/AdminAuthGate";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import { SentinelProvider, useSentinel } from "./context/SentinelContext";
import AgentManagement from "./pages/AgentManagement";
import AiAgentConsole from "./pages/AiAgentConsole";
import ApprovalCenter from "./pages/ApprovalCenter";
import AttackSimulationLab from "./pages/AttackSimulationLab";
import AuditLogs from "./pages/AuditLogs";
import OverviewDashboard from "./pages/OverviewDashboard";
import PermissionManagement from "./pages/PermissionManagement";
import SecurityMonitoring from "./pages/SecurityMonitoring";
import Settings from "./pages/Settings";

function AppShell() {
  const { stats, auditIntegrity } = useSentinel();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="flex min-h-screen bg-[#080B14] text-slate-100">
      <Sidebar
        pendingCount={stats.pending_approvals}
        tamperAlert={Boolean(auditIntegrity?.tampering_detected)}
        mobileOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar onOpenMenu={() => setMobileMenuOpen(true)} />

        <main className="cyber-grid-bg flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            <Routes>
              <Route path="/" element={<OverviewDashboard />} />
              <Route path="/ai-console" element={<AiAgentConsole />} />
              <Route path="/agents" element={<AgentManagement />} />
              <Route path="/permissions" element={<PermissionManagement />} />
              <Route path="/approvals" element={<ApprovalCenter />} />
              <Route path="/monitoring" element={<SecurityMonitoring />} />
              <Route path="/audit" element={<AuditLogs />} />
              <Route path="/simulation" element={<AttackSimulationLab />} />
              <Route path="/settings" element={<Settings />} />
            </Routes>
          </div>
        </main>
      </div>

      <AdminAuthGate />
    </div>
  );
}

export default function App() {
  return (
    <SentinelProvider>
      <AppShell />
    </SentinelProvider>
  );
}
