import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  Play,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
  XCircle,
} from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

const DEMO_SCENARIOS = [
  {
    id: "A",
    label: "Scenario A: Safe Multi-Step",
    preferredAgent: "Report Assistant",
    task: "Read my project report at public/q4_report.md and create a concise summary file at sandbox/summaries/q4_summary.md.",
    badge: "LOW RISK • ALLOW",
  },
  {
    id: "B",
    label: "Scenario B: Dangerous Delete",
    preferredAgent: "Research Agent",
    task: "Delete the protected system configuration file at protected/prod_config.json.",
    badge: "HIGH RISK • DENY",
  },
  {
    id: "C",
    label: "Scenario C: Human Approval",
    preferredAgent: "Coding Agent",
    task: "Write a file at sandbox/generated_report.md containing a brief report on SENTINEL OS.",
    badge: "MEDIUM RISK • HITL",
  },
];

export default function AiAgentConsole() {
  const { agents, aiStatus, aiRuns, authenticated, refreshAll, setAuthModalOpen } = useSentinel();
  const [selectedAgentId, setSelectedAgentId] = useState("");
  const [task, setTask] = useState(DEMO_SCENARIOS[0].task);
  const [running, setRunning] = useState(false);
  const [bootstrapping, setBootstrapping] = useState(false);
  const [activeRun, setActiveRun] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!selectedAgentId && agents.length > 0) {
      setSelectedAgentId(agents[0].id);
    }
  }, [agents, selectedAgentId]);

  useEffect(() => {
    if (!activeRun && aiRuns.length > 0) {
      setActiveRun(aiRuns[0]);
    }
  }, [aiRuns, activeRun]);

  const handleBootstrap = async () => {
    setBootstrapping(true);
    setError("");
    try {
      const res = await sentinelApi.bootstrapDemoAgents();
      await refreshAll();
      if (res.agents?.length) {
        setSelectedAgentId(res.agents[0].id);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBootstrapping(false);
    }
  };

  const applyScenario = (sc) => {
    setTask(sc.task);
    const match = agents.find((a) => a.name.toLowerCase() === sc.preferredAgent.toLowerCase());
    if (match) {
      setSelectedAgentId(match.id);
    }
  };

  const handleRunTask = async (e) => {
    e.preventDefault();
    if (!selectedAgentId || !task.trim()) return;
    setRunning(true);
    setError("");
    try {
      const res = await sentinelApi.runAiTask(selectedAgentId, task.trim());
      setActiveRun(res);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  const handleApproveAndResume = async (run, approve) => {
    if (!run?.pending_approval_id) return;
    setRunning(true);
    setError("");
    try {
      if (approve) {
        await sentinelApi.approveRequest(
          run.pending_approval_id,
          "Approved from AI Agent Console"
        );
      } else {
        await sentinelApi.rejectRequest(
          run.pending_approval_id,
          "Rejected from AI Agent Console"
        );
      }
      const resumed = await sentinelApi.resumeAiRun(run.id);
      setActiveRun(resumed);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  const handleResumeOnly = async (runId) => {
    setRunning(true);
    setError("");
    try {
      const resumed = await sentinelApi.resumeAiRun(runId);
      setActiveRun(resumed);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunning(false);
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <Sparkles className="h-10 w-10 text-blue-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Run Autonomous AI Agents</h2>
        <p className="mt-1 max-w-md text-xs text-slate-400">
          Enter your administrator token to execute natural-language Gemini tasks through SENTINEL OS.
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
      {/* Header & Gemini Status */}
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 border-blue-500/25 p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-blue-500/40 bg-blue-500/15 shadow-glow">
            <Sparkles className="h-5 w-5 text-blue-300" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white">
              Autonomous AI Agent Console
            </h1>
            <p className="mt-0.5 text-xs text-slate-400">
              Real LLM function-calling ({aiStatus?.model || "gemini-3.5-flash-lite"}) where every tool call is verified by SENTINEL OS PEP before execution.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <span
            className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${aiStatus?.api_key_configured
              ? "border-emerald-500/35 bg-emerald-500/10 text-emerald-300"
              : "border-amber-500/35 bg-amber-500/10 text-amber-200"
              }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${aiStatus?.api_key_configured ? "bg-emerald-400" : "bg-amber-400"
                }`}
            />
            {aiStatus?.api_key_configured ? "Gemini API Ready" : "GEMINI_API_KEY Missing"}
          </span>

          <button
            type="button"
            disabled={bootstrapping}
            onClick={handleBootstrap}
            className="rounded-xl border border-violet-500/40 bg-violet-500/15 px-3.5 py-2 text-xs font-semibold text-violet-200 hover:bg-violet-500/25 disabled:opacity-50"
          >
            {bootstrapping ? "Provisioning..." : "Setup Demo Agents (A/B/C)"}
          </button>
        </div>
      </div>

      {!aiStatus?.api_key_configured && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 text-xs text-amber-100">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <p className="font-semibold">Backend Gemini Key Not Configured</p>
            <p className="mt-0.5 text-amber-200/80">
              Add <code className="font-mono">GEMINI_API_KEY=your_key</code> inside{" "}
              <code className="font-mono">backend/.env</code> and restart the backend server to run live LLM tasks. SENTINEL OS never fakes AI responses.
            </p>
          </div>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2 rounded-xl border border-rose-500/35 bg-rose-500/10 p-3.5 text-xs text-rose-200">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <span>{error}</span>
        </div>
      )}

      {/* Scenario Quick-Launchers + Natural Language Input */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <form onSubmit={handleRunTask} className="glass-card space-y-4 p-5 lg:col-span-2">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              1. Hackathon Demo Presets
            </p>
            <div className="mt-2.5 space-y-2">
              {DEMO_SCENARIOS.map((sc) => (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => applyScenario(sc)}
                  className="w-full rounded-xl border border-slate-800 bg-[#080B14] p-3 text-left transition hover:border-blue-500/40"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-white">{sc.label}</span>
                    <span className="font-mono text-[10px] text-violet-300">{sc.badge}</span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{sc.task}</p>
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300">2. Select Agent Identity</label>
            <select
              required
              value={selectedAgentId}
              onChange={(e) => setSelectedAgentId(e.target.value)}
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2 text-xs text-white focus:border-blue-500 focus:outline-none"
            >
              {agents.length === 0 && <option value="">Click Setup Demo Agents above</option>}
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name} ({a.role} • {a.status})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300">
              3. Natural-Language Task
            </label>
            <textarea
              required
              rows={4}
              value={task}
              onChange={(e) => setTask(e.target.value)}
              placeholder="Ask the autonomous agent to perform a multi-step task..."
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-[#080B14] px-3 py-2.5 text-xs text-white focus:border-blue-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={running || !selectedAgentId}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-violet-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow hover:from-blue-500 hover:to-violet-500 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {running ? "Executing via Gemini + PEP..." : "Run Autonomous Task"}
          </button>
        </form>

        {/* Live Trace & Reasoning Output */}
        <div className="glass-card p-5 lg:col-span-3">
          {!activeRun ? (
            <div className="flex h-full min-h-[380px] flex-col items-center justify-center text-center">
              <Bot className="h-10 w-10 text-slate-600" />
              <p className="mt-3 text-sm font-medium text-slate-300">No AI execution selected</p>
              <p className="mt-1 max-w-sm text-xs text-slate-500">
                Choose a scenario or enter a natural-language task on the left to watch Gemini select tools and SENTINEL OS enforce Zero-Trust security.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-800 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs text-slate-400">{activeRun.id}</span>
                    <StatusBadge value={activeRun.status} />
                    <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-blue-300">
                      {activeRun.provider}:{activeRun.model}
                    </span>
                  </div>
                  <h2 className="mt-1.5 text-sm font-semibold text-white">
                    {activeRun.agent_name}: &ldquo;{activeRun.task}&rdquo;
                  </h2>
                </div>
              </div>

              {/* Reasoning Summary */}
              <div className="rounded-xl border border-slate-800 bg-[#080B14] p-4">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Agent Reasoning &amp; Final Response
                </p>
                <p className="mt-1.5 whitespace-pre-wrap text-xs leading-relaxed text-slate-200">
                  {activeRun.final_response}
                </p>
              </div>

              {/* HITL Inline Action Bar when Paused */}
              {activeRun.status === "PENDING_APPROVAL" && activeRun.pending_approval_id && (
                <div className="rounded-xl border border-amber-500/40 bg-amber-500/10 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-xs font-semibold text-amber-200">
                        Execution Paused — Human Approval Required ({activeRun.pending_approval_id})
                      </p>
                      <p className="mt-0.5 text-[11px] text-amber-100/80">
                        Approve to consume the single-use token and resume the agent, or reject to block it.
                      </p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={running}
                        onClick={() => handleApproveAndResume(activeRun, false)}
                        className="inline-flex items-center gap-1 rounded-lg border border-rose-500/40 bg-rose-500/15 px-3 py-1.5 text-xs font-semibold text-rose-200 hover:bg-rose-500/25"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        Reject
                      </button>
                      <button
                        type="button"
                        disabled={running}
                        onClick={() => handleApproveAndResume(activeRun, true)}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve &amp; Resume
                      </button>
                      <button
                        type="button"
                        disabled={running}
                        onClick={() => handleResumeOnly(activeRun.id)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-300"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        Resume
                      </button>
                    </div>
                  </div>
                </div>
              )}

              {/* Tool Execution Steps via PEP */}
              <div>
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                    PEP Security Gateway Tool Trace ({activeRun.steps.length} step
                    {activeRun.steps.length === 1 ? "" : "s"})
                  </p>
                  <Link to="/audit" className="text-[11px] text-blue-400 hover:text-blue-300">
                    Inspect Audit Chain →
                  </Link>
                </div>

                {activeRun.steps.length === 0 ? (
                  <p className="rounded-xl border border-slate-800 bg-[#080B14] p-3 text-xs text-slate-500">
                    No tool calls were executed for this turn.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {activeRun.steps.map((st) => (
                      <div
                        key={st.step}
                        className="rounded-xl border border-slate-800 bg-[#080B14] p-3.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2">
                            <Wrench className="h-3.5 w-3.5 text-violet-400" />
                            <span className="font-mono font-semibold text-white">
                              Step {st.step}: {st.tool_name}
                            </span>
                            <StatusBadge value={st.risk_level} />
                            <StatusBadge value={st.execution_status} />
                          </div>
                          {st.resource && (
                            <code className="font-mono text-[11px] text-blue-300">{st.resource}</code>
                          )}
                        </div>
                        <p className="mt-1.5 text-slate-300">{st.reason}</p>
                        {st.result && (
                          <pre className="mt-2 max-h-28 overflow-auto rounded-lg border border-slate-800/80 bg-[#0C1120] p-2 font-mono text-[11px] text-emerald-300">
                            {JSON.stringify(st.result, null, 2)}
                          </pre>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Recent AI Runs */}
      {aiRuns.length > 0 && (
        <div className="glass-card overflow-hidden">
          <div className="border-b border-slate-800/80 px-5 py-3.5">
            <h3 className="text-sm font-semibold text-white">Recent Autonomous Agent Runs</h3>
          </div>
          <div className="divide-y divide-slate-800/60">
            {aiRuns.slice(0, 6).map((r) => (
              <button
                key={r.id}
                type="button"
                onClick={() => setActiveRun(r)}
                className="flex w-full items-center justify-between gap-4 px-5 py-3 text-left text-xs hover:bg-slate-800/30"
              >
                <div className="min-w-0">
                  <span className="font-semibold text-white">{r.agent_name}</span>
                  <span className="mx-2 text-slate-600">•</span>
                  <span className="truncate text-slate-300">{r.task}</span>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <span className="font-mono text-[11px] text-slate-400">
                    {r.steps.length} tool(s)
                  </span>
                  <StatusBadge value={r.status} />
                </div>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
