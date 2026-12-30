import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react'
import { formatPercent, RISK_LEVEL_UI } from '../lib/vietnamese'
import type { RiskLevel } from '../types/api'

interface RiskGaugeProps {
  riskScore: number
  riskLevel: RiskLevel
  fraudScore: number
  anomalyScore: number
  ruleScore: number
}

export function RiskGauge({
  riskScore,
  riskLevel,
  fraudScore,
  anomalyScore,
  ruleScore,
}: RiskGaugeProps) {
  const ui = RISK_LEVEL_UI[riskLevel] ?? RISK_LEVEL_UI.NORMAL
  const clamped = Math.min(Math.max(riskScore, 0), 1)
  const radius = 52
  const circumference = 2 * Math.PI * radius
  const dashOffset = circumference * (1 - clamped)

  const LevelIcon =
    riskLevel === 'HIGH_RISK'
      ? ShieldAlert
      : riskLevel === 'UNUSUAL'
        ? AlertTriangle
        : CheckCircle2

  const signals = [
    {
      label: 'XGBoost (Gian lận)',
      value: fraudScore,
      barClass: 'bg-sky-500',
    },
    {
      label: 'GRU Autoencoder (Bất thường)',
      value: anomalyScore,
      barClass: 'bg-violet-500',
    },
    {
      label: 'Rule Engine (Luật hành vi)',
      value: ruleScore,
      barClass: 'bg-amber-500',
    },
  ]

  return (
    <div className={`rounded-3xl border bg-gradient-to-br ${ui.surfaceClass} p-5 shadow-xs`}>
      <div className="flex items-center gap-4">
        <div className="relative w-28 h-28 shrink-0 flex items-center justify-center">
          <svg className="w-28 h-28 -rotate-90" viewBox="0 0 120 120" aria-hidden="true">
            <circle
              cx="60"
              cy="60"
              r={radius}
              fill="none"
              stroke="rgba(148, 163, 184, 0.22)"
              strokeWidth="10"
            />
            <circle
              cx="60"
              cy="60"
              r={radius}
              fill="none"
              stroke={ui.strokeColor}
              strokeWidth="10"
              strokeLinecap="round"
              strokeDasharray={circumference}
              strokeDashoffset={dashOffset}
              style={{ transition: 'stroke-dashoffset 0.6s cubic-bezier(0.16, 1, 0.3, 1)' }}
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className={`text-2xl font-extrabold tabular-nums ${ui.textColor}`}>
              {formatPercent(riskScore)}
            </span>
            <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              Điểm rủi ro
            </span>
          </div>
        </div>

        <div className="min-w-0 flex-1">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-bold border ${ui.pillClass}`}
          >
            <LevelIcon className="w-3.5 h-3.5" />
            {ui.label}
          </span>
          <p className="text-xs text-slate-600 mt-2 leading-relaxed">{ui.subtitle}</p>
          <p className="text-[11px] font-mono text-slate-400 mt-1.5">
            risk_score = {riskScore.toFixed(3)} · {riskLevel}
          </p>
        </div>
      </div>

      <div className="mt-5 space-y-2.5 pt-4 border-t border-slate-900/5">
        {signals.map((sig) => {
          const pct = Math.round(Math.min(Math.max(sig.value, 0), 1) * 100)
          return (
            <div key={sig.label}>
              <div className="flex items-center justify-between text-xs mb-1">
                <span className="font-medium text-slate-700">{sig.label}</span>
                <span className="font-bold tabular-nums text-slate-900">
                  {sig.value.toFixed(3)} ({pct}%)
                </span>
              </div>
              <div className="h-2 rounded-full bg-white/80 overflow-hidden">
                <div
                  className={`h-full rounded-full ${sig.barClass} transition-all duration-500`}
                  style={{ width: `${Math.max(pct, 2)}%` }}
                />
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}
