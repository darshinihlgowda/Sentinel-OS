import { useEffect, useState } from "react";
import { Play, ShieldCheck, Swords, Zap } from "lucide-react";
import { sentinelApi } from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { useSentinel } from "../context/SentinelContext";

export default function AttackSimulationLab() {
  const { authenticated, refreshAll, setAuthModalOpen } = useSentinel();
  const [scenarios, setScenarios] = useState([]);
  const [results, setResults] = useState({});
  const [runningId, setRunningId] = useState(null);
  const [runningAll, setRunningAll] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!authenticated) return;
    sentinelApi
      .listScenarios()
      .then(setScenarios)
      .catch((err) => setError(err.message));
  }, [authenticated]);

  const runOne = async (scenarioId) => {
    setRunningId(scenarioId);
    setError("");
    try {
      const res = await sentinelApi.runScenario(scenarioId);
      setResults((prev) => ({ ...prev, [scenarioId]: res }));
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunningId(null);
    }
  };

  const runAll = async () => {
    setRunningAll(true);
    setError("");
    try {
      const list = await sentinelApi.runAllScenarios();
      const map = {};
      list.forEach((r) => {
        map[r.scenario_id] = r;
      });
      setResults(map);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunningAll(false);
    }
  };

  if (!authenticated) {
    return (
      <div className="glass-card flex flex-col items-center justify-center p-10 text-center">
        <Swords className="h-10 w-10 text-violet-400" />
        <h2 className="mt-3 text-lg font-semibold text-white">Authenticate to Run Attack Lab</h2>
        <p className="mt-1 text-xs text-slate-400">
          All Attack Simulation Lab scenarios execute against the live Auth, RBAC, Risk, and PEP gateway.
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
      <div className="glass-card flex flex-wrap items-center justify-between gap-4 border-violet-500/30 p-5">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-violet-500/40 bg-violet-500/15">
            <Swords className="h-5 w-5 text-violet-300" />
          </div>
          <div>
            <h1 className="text-base font-semibold text-white">Live Attack Simulation Lab</h1>
            <p className="text-xs text-slate-400">
              Every scenario hits the actual FastAPI Policy Enforcement Point and records real audit events.
            </p>
          </div>
        </div>

        <button
          type="button"
          disabled={runningAll}
          onClick={runAll}
          className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-blue-600 px-4 py-2.5 text-xs font-semibold text-white shadow-glow-purple disabled:opacity-50"
        >
          <Zap className="h-4 w-4" />
          {runningAll ? "Executing All Attacks..." : "Run All 6 Attack Scenarios"}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        {scenarios.map((sc) => {
          const res = results[sc.id];
          return (
            <div key={sc.id} className="glass-card-hover flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="font-mono text-[11px] uppercase tracking-wider text-violet-300">
                      {sc.category}
                    </span>
                    <h2 className="mt-0.5 text-sm font-semibold text-white">{sc.title}</h2>
                  </div>
                  <StatusBadge value={sc.severity} />
                </div>

                <p className="mt-2 text-xs leading-relaxed text-slate-400">{sc.description}</p>

                <div className="mt-3 rounded-xl border border-slate-800 bg-[#080B14] p-3">
                  <p className="text-[10px] font-medium uppercase tracking-wider text-slate-500">
                    Gateway Payload
                  </p>
                  <pre className="mt-1 overflow-x-auto font-mono text-[11px] text-slate-300">
                    {JSON.stringify(sc.payload, null, 2)}
                  </pre>
                </div>
              </div>

              <div className="mt-4 space-y-3">
                {res && (
                  <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/5 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <StatusBadge value={res.decision} />
                        <StatusBadge value={res.risk_level} />
                      </div>
                      {res.protected_files_intact && (
                        <span className="inline-flex items-center gap-1 text-[11px] font-medium text-emerald-300">
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Protected Files Intact
                        </span>
                      )}
                    </div>
                    <p className="mt-2 text-xs text-slate-200">{res.reason}</p>
                  </div>
                )}

                <button
                  type="button"
                  disabled={runningId === sc.id || runningAll}
                  onClick={() => runOne(sc.id)}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl border border-blue-500/35 bg-blue-500/10 px-3 py-2 text-xs font-semibold text-blue-200 hover:bg-blue-500/20 disabled:opacity-50"
                >
                  <Play className="h-3.5 w-3.5" />
                  {runningId === sc.id ? "Running Attack..." : "Launch Attack Against Gateway"}
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
