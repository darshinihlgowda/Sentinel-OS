import { useState } from "react";
import { Play, ShieldAlert, ShieldCheck, Swords, Zap } from "lucide-react";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";
import { EDUCATIONAL_ATTACK_SCENARIOS } from "../data/mockData";

export default function AttackSimulationLab() {
  const { appendAuditLog } = useSentinel();
  const [selectedResult, setSelectedResult] = useState(null);
  const [completedIds, setCompletedIds] = useState([]);

  const runSimulation = (scenario) => {
    const timestamp = new Date().toISOString().replace("T", " ").slice(0, 19);
    setSelectedResult({ ...scenario, timestamp });
    setCompletedIds((prev) => (prev.includes(scenario.id) ? prev : [...prev, scenario.id]));

    appendAuditLog({
      agent: scenario.agentName,
      action: scenario.title,
      resource: scenario.attemptedAction,
      decision: "DENIED",
      riskLevel: scenario.severity,
      reason: `[Simulation] ${scenario.auditMessage}`,
      metadata: { simulationId: scenario.id, educationalOnly: true },
    });
  };

  const runAll = () => {
    EDUCATIONAL_ATTACK_SCENARIOS.forEach((sc, idx) => {
      if (idx === EDUCATIONAL_ATTACK_SCENARIOS.length - 1) {
        runSimulation(sc);
      } else {
        setCompletedIds((prev) => (prev.includes(sc.id) ? prev : [...prev, sc.id]));
      }
    });
  };

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 border-violet-500/30 p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-violet-500/40 bg-violet-500/15 shadow-glow-purple">
            <Swords className="h-5 w-5 text-violet-300" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight text-white">
              Attack Simulation Lab
            </h1>
            <p className="mt-0.5 text-xs text-slate-400">
              Safe, educational simulations demonstrating how Sentinel OS evaluates and blocks
              agent attack vectors without executing real destructive operations.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={runAll}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow-purple hover:from-violet-500 hover:to-blue-500"
        >
          <Zap className="h-4 w-4" />
          Run All Simulations
        </button>
      </div>

      {/* Simulation Buttons Grid + Live Outcome Inspector */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <div className="space-y-3 lg:col-span-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Select a Scenario
          </p>
          {EDUCATIONAL_ATTACK_SCENARIOS.map((sc) => {
            const active = selectedResult?.id === sc.id;
            const ran = completedIds.includes(sc.id);
            return (
              <button
                key={sc.id}
                type="button"
                onClick={() => runSimulation(sc)}
                className={`glass-card-hover flex w-full items-center justify-between gap-3 p-4 text-left ${
                  active ? "border-blue-500/50 bg-blue-500/10 shadow-glow" : ""
                }`}
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-[10px] uppercase tracking-wider text-violet-300">
                      {sc.category}
                    </span>
                    {ran && (
                      <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                        BLOCKED
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-sm font-semibold text-white">{sc.title}</p>
                  <p className="mt-0.5 truncate text-xs text-slate-400">{sc.description}</p>
                </div>
                <Play className="h-4 w-4 shrink-0 text-blue-400" />
              </button>
            );
          })}
        </div>

        {/* Simulation Trace Output */}
        <div className="glass-card p-6 lg:col-span-3">
          {!selectedResult ? (
            <div className="flex h-full min-h-[340px] flex-col items-center justify-center text-center">
              <ShieldAlert className="h-10 w-10 text-slate-600" />
              <p className="mt-3 text-sm font-medium text-slate-300">
                Click any attack simulation on the left
              </p>
              <p className="mt-1 max-w-sm text-xs text-slate-500">
                Sentinel OS will trace the agent&apos;s attempted call, deterministic risk score,
                policy decision, and generated audit event.
              </p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-4">
                <div>
                  <span className="font-mono text-[11px] uppercase tracking-wider text-violet-300">
                    Simulation Trace • {selectedResult.timestamp}
                  </span>
                  <h2 className="mt-0.5 text-lg font-bold text-white">{selectedResult.title}</h2>
                </div>
                <div className="flex items-center gap-2 rounded-full border border-emerald-500/35 bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
                  <ShieldCheck className="h-4 w-4" />
                  REQUEST BLOCKED
                </div>
              </div>

              <div className="space-y-3 text-xs">
                <div className="rounded-xl border border-slate-800 bg-[#080B14] p-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    1. What the Agent Attempted ({selectedResult.agentName})
                  </p>
                  <code className="mt-1.5 block break-all font-mono text-xs text-blue-300">
                    {selectedResult.attemptedAction}
                  </code>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-slate-800 bg-[#080B14] p-4">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      2. Risk Assessment
                    </p>
                    <div className="mt-2">
                      <StatusBadge value={selectedResult.severity} />
                    </div>
                    <p className="mt-2 text-slate-300">{selectedResult.riskAssessment}</p>
                  </div>

                  <div className="rounded-xl border border-slate-800 bg-[#080B14] p-4">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      3. Policy Decision &amp; Enforcement
                    </p>
                    <div className="mt-2 flex items-center gap-2">
                      <StatusBadge value={selectedResult.policyDecision} />
                      <span className="font-medium text-emerald-300">
                        Blocked: {selectedResult.blocked ? "Yes" : "No"}
                      </span>
                    </div>
                    <p className="mt-2 text-slate-300">
                      Stopped before tool execution; zero workspace side effects.
                    </p>
                  </div>
                </div>

                <div className="rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-emerald-300">
                    4. Recorded Audit Event
                  </p>
                  <p className="mt-1.5 text-slate-200">{selectedResult.auditMessage}</p>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
