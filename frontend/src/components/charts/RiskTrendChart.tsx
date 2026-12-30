import { useMemo } from 'react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Activity } from 'lucide-react'
import { formatDateTimeVi, RISK_LEVEL_UI } from '../../lib/vietnamese'
import type { AssessmentHistoryItem, RiskLevel } from '../../types/api'

interface RiskTrendChartProps {
  assessments: AssessmentHistoryItem[]
  height?: number
}

interface TrendPoint {
  order: string
  txId: string
  time: string
  risk: number
  xgb: number
  gru: number
  rules: number
  level: RiskLevel
}

export function RiskTrendChart({ assessments, height = 200 }: RiskTrendChartProps) {
  const data = useMemo<TrendPoint[]>(() => {
    const chrono = [...assessments].reverse()
    return chrono.map((item, idx) => ({
      order: `#${idx + 1}`,
      txId: item.transaction_id,
      time: formatDateTimeVi(item.created_at),
      risk: Math.round(item.risk_score * 100),
      xgb: Math.round(item.fraud_score * 100),
      gru: Math.round(item.anomaly_score * 100),
      rules: Math.round(item.rule_score * 100),
      level: item.risk_level,
    }))
  }, [assessments])

  const summary = useMemo(
    () => ({
      high: assessments.filter((a) => a.risk_level === 'HIGH_RISK').length,
      unusual: assessments.filter((a) => a.risk_level === 'UNUSUAL').length,
      normal: assessments.filter((a) => a.risk_level === 'NORMAL').length,
    }),
    [assessments],
  )

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Activity className="w-4 h-4 text-rose-600" />
            Xu hướng điểm rủi ro & 3 tín hiệu AI
          </h3>
          <p className="text-[11px] text-slate-400 mt-0.5">
            So sánh Risk tổng hợp, XGBoost, GRU & Luật theo từng lần đánh giá
          </p>
        </div>
      </div>

      {/* Thanh tỷ trọng nhanh 3 mức cảnh báo */}
      {assessments.length > 0 && (
        <div className="mb-3">
          <div className="h-2.5 rounded-full overflow-hidden flex bg-slate-100">
            {summary.normal > 0 && (
              <div
                className="bg-emerald-500 h-full"
                style={{ width: `${(summary.normal / assessments.length) * 100}%` }}
              />
            )}
            {summary.unusual > 0 && (
              <div
                className="bg-amber-500 h-full"
                style={{ width: `${(summary.unusual / assessments.length) * 100}%` }}
              />
            )}
            {summary.high > 0 && (
              <div
                className="bg-rose-500 h-full"
                style={{ width: `${(summary.high / assessments.length) * 100}%` }}
              />
            )}
          </div>
          <div className="flex items-center justify-between text-[10px] font-semibold text-slate-500 mt-1.5">
            <span className="text-emerald-700">Bình thường: {summary.normal}</span>
            <span className="text-amber-700">Bất thường: {summary.unusual}</span>
            <span className="text-rose-700">Rủi ro cao: {summary.high}</span>
          </div>
        </div>
      )}

      {data.length === 0 ? (
        <div className="h-32 flex items-center justify-center text-xs text-slate-400">
          Chưa có lần đánh giá nào để vẽ xu hướng rủi ro.
        </div>
      ) : (
        <>
          <div style={{ width: '100%', height }}>
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data} margin={{ top: 8, right: 10, left: -20, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis
                  dataKey="order"
                  tick={{ fontSize: 10, fill: '#94A3B8' }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  domain={[0, 100]}
                  tick={{ fontSize: 10, fill: '#94A3B8' }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: number) => `${v}%`}
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const pt = payload[0].payload as TrendPoint
                    const ui = RISK_LEVEL_UI[pt.level]
                    return (
                      <div className="rounded-2xl bg-slate-900/95 text-white px-3 py-2 text-[11px] shadow-xl space-y-0.5">
                        <p className="font-bold font-mono">{pt.txId}</p>
                        <p className="text-slate-400 text-[10px]">{pt.time}</p>
                        <p className="font-bold text-teal-300 pt-1">
                          Risk: {pt.risk}% ({ui?.label ?? pt.level})
                        </p>
                        <p className="text-sky-300">XGBoost: {pt.xgb}%</p>
                        <p className="text-violet-300">GRU: {pt.gru}%</p>
                        <p className="text-amber-300">Luật: {pt.rules}%</p>
                      </div>
                    )
                  }}
                />
                <ReferenceLine y={43} stroke="#E11D48" strokeDasharray="3 3" strokeOpacity={0.5} />
                <Line
                  type="monotone"
                  dataKey="risk"
                  stroke="#0F172A"
                  strokeWidth={2.6}
                  dot={{ r: 3.5, fill: '#0F172A' }}
                  activeDot={{ r: 5 }}
                />
                <Line
                  type="monotone"
                  dataKey="xgb"
                  stroke="#0284C7"
                  strokeWidth={1.6}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="gru"
                  stroke="#7C3AED"
                  strokeWidth={1.6}
                  dot={false}
                />
                <Line
                  type="monotone"
                  dataKey="rules"
                  stroke="#D97706"
                  strokeWidth={1.5}
                  strokeDasharray="4 3"
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center gap-3 text-[10px] font-semibold text-slate-500 pt-2 border-t border-slate-100">
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-0.5 bg-slate-900 inline-block" /> Risk tổng hợp
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-0.5 bg-sky-600 inline-block" /> XGBoost
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-0.5 bg-violet-600 inline-block" /> GRU
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="w-2.5 h-0.5 bg-amber-600 inline-block" /> Luật
            </span>
          </div>
        </>
      )}
    </section>
  )
}
