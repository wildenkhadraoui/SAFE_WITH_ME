import { useCallback, useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Calculator } from "lucide-react";
import { calculateRiskScore, fetchRiskSummary } from "../services/api";
import type { RiskBreakdown, RiskSummaryResponse } from "../types/detection";

export function RiskAnalysisPage() {
  const [summary, setSummary] = useState<RiskSummaryResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const [severity, setSeverity] = useState("high");
  const [eventCount, setEventCount] = useState(5);
  const [correlatedCount, setCorrelatedCount] = useState(2);
  const [tiHits, setTiHits] = useState(1);
  const [confidence, setConfidence] = useState(0.85);
  const [calcResult, setCalcResult] = useState<{ risk_score: number; breakdown: RiskBreakdown } | null>(null);

  const loadSummary = useCallback(async () => {
    try {
      setSummary(await fetchRiskSummary());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to fetch risk summary");
    }
  }, []);

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  const handleCalculate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await calculateRiskScore({
        severity,
        event_count: eventCount,
        confidence,
        correlated_alert_count: correlatedCount,
        shared_indicator_count: tiHits,
        threat_intel_hits: tiHits,
      });
      setCalcResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Calculation failed");
    }
  };

  const chartData = summary
    ? Object.entries(summary.distribution).map(([tier, count]) => ({ tier: tier.toUpperCase(), count }))
    : [];

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-100">
          Risk Analysis (EGAP Scoring Model)
        </h1>
        <p className="mt-0.5 text-xs text-slate-400">
          Transparent 0–100 explainable risk scoring using configurable experimental weights
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-950/30 px-4 py-3 text-xs text-rose-200">
          {error}
        </div>
      )}

      {summary && (
        <>
          <div className="rounded-lg border border-cyan-500/30 bg-soc-surface p-4">
            <div className="font-mono text-xs text-cyan-300">{summary.formula}</div>
            <p className="mt-1 text-[11px] text-slate-400">{summary.experimental_notice}</p>
            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
                <div className="text-[11px] text-slate-400">Alerts Scored</div>
                <div className="mt-1 font-mono text-xl font-semibold text-slate-100">{summary.total_alerts_scored}</div>
              </div>
              <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
                <div className="text-[11px] text-slate-400">Avg Alert Risk</div>
                <div className="mt-1 font-mono text-xl font-semibold text-cyan-300">{summary.avg_alert_risk.toFixed(1)}</div>
              </div>
              <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
                <div className="text-[11px] text-slate-400">Max Alert Risk</div>
                <div className="mt-1 font-mono text-xl font-semibold text-orange-300">{summary.max_alert_risk.toFixed(1)}</div>
              </div>
              <div className="rounded border border-soc-border bg-soc-bg/60 p-3">
                <div className="text-[11px] text-slate-400">Correlated Scored</div>
                <div className="mt-1 font-mono text-xl font-semibold text-slate-100">{summary.total_correlated_scored}</div>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-soc-border bg-soc-surface p-4">
              <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Alert Risk Tier Distribution
              </h2>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e2c46" />
                    <XAxis dataKey="tier" stroke="#94a3b8" fontSize={11} />
                    <YAxis allowDecimals={false} stroke="#94a3b8" fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#0d1424", border: "1px solid #1e2c46", fontSize: 12 }}
                    />
                    <Bar dataKey="count" fill="#22d3ee" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <form
              onSubmit={(e) => void handleCalculate(e)}
              className="space-y-3 rounded-lg border border-soc-border bg-soc-surface p-4"
            >
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Calculator className="h-4 w-4 text-teal-400" />
                Interactive Risk Simulator
              </div>
              <div className="grid grid-cols-2 gap-3 text-[11px] text-slate-400">
                <label>
                  Severity
                  <select
                    value={severity}
                    onChange={(e) => setSeverity(e.target.value)}
                    className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 text-xs text-slate-200"
                  >
                    <option value="info">info</option>
                    <option value="low">low</option>
                    <option value="medium">medium</option>
                    <option value="high">high</option>
                    <option value="critical">critical</option>
                  </select>
                </label>
                <label>
                  Event Count
                  <input
                    type="number"
                    min={1}
                    value={eventCount}
                    onChange={(e) => setEventCount(Number(e.target.value) || 1)}
                    className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 font-mono text-xs text-slate-200"
                  />
                </label>
                <label>
                  Correlated Alerts
                  <input
                    type="number"
                    min={1}
                    value={correlatedCount}
                    onChange={(e) => setCorrelatedCount(Number(e.target.value) || 1)}
                    className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 font-mono text-xs text-slate-200"
                  />
                </label>
                <label>
                  Threat Intel Hits
                  <input
                    type="number"
                    min={0}
                    value={tiHits}
                    onChange={(e) => setTiHits(Number(e.target.value) || 0)}
                    className="mt-1 block w-full rounded border border-soc-border bg-soc-bg px-2 py-1.5 font-mono text-xs text-slate-200"
                  />
                </label>
                <label className="col-span-2">
                  Confidence (0–1): <span className="font-mono text-slate-200">{confidence}</span>
                  <input
                    type="range"
                    min={0.1}
                    max={1}
                    step={0.05}
                    value={confidence}
                    onChange={(e) => setConfidence(Number(e.target.value))}
                    className="mt-1 block w-full accent-teal-400"
                  />
                </label>
              </div>
              <button
                type="submit"
                className="rounded-md bg-teal-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-teal-500"
              >
                Compute Explainable Score
              </button>
              {calcResult && (
                <div className="rounded border border-cyan-500/30 bg-soc-bg/80 p-3 text-xs">
                  <div className="font-mono text-lg font-bold text-cyan-300">
                    {calcResult.risk_score.toFixed(1)} / 100 ({calcResult.breakdown.risk_tier.toUpperCase()})
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-1 font-mono text-[11px] text-slate-300">
                    {Object.entries(calcResult.breakdown.contributions).map(([k, v]) => (
                      <div key={k}>
                        {k}: <span className="text-teal-300">+{v.toFixed(2)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </form>
          </div>
        </>
      )}
    </div>
  );
}
