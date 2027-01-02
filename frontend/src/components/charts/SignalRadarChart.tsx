import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from 'recharts'
import { Radar as RadarIcon } from 'lucide-react'
import { RISK_LEVEL_UI } from '../../lib/vietnamese'
import type { RiskLevel } from '../../types/api'

interface SignalRadarChartProps {
  fraudScore: number
  anomalyScore: number
  ruleScore: number
  riskScore: number
  riskLevel: RiskLevel
  amountToMedianRatio?: number
}

export function SignalRadarChart({
  fraudScore,
  anomalyScore,
  ruleScore,
  riskScore,
  riskLevel,
  amountToMedianRatio = 1,
}: SignalRadarChartProps) {
  const ui = RISK_LEVEL_UI[riskLevel] ?? RISK_LEVEL_UI.NORMAL
  const amountPressure = Math.min(100, Math.round((Math.log10(Math.max(amountToMedianRatio, 0.1) + 1) / 2.2) * 100))

  const data = [
    { axis: 'Dấu hiệu rủi ro', score: Math.round(fraudScore * 100) },
    { axis: 'Khác thói quen', score: Math.round(anomalyScore * 100) },
    { axis: 'Cảnh báo nhanh', score: Math.round(ruleScore * 100) },
    { axis: 'Độ lớn số tiền', score: amountPressure },
    { axis: 'Mức tổng hợp', score: Math.round(riskScore * 100) },
  ]

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="mb-1">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
          <RadarIcon className="w-4 h-4 text-teal-600" />
          Tổng quan 5 yếu tố an toàn
        </h3>
        <p className="text-[11px] text-slate-500 mt-0.5">
          Càng gần tâm càng an toàn, càng mở rộng ra ngoài càng cần kiểm tra kỹ
        </p>
      </div>

      <div style={{ width: '100%', height: 215 }}>
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart cx="50%" cy="52%" outerRadius="72%" data={data}>
            <PolarGrid stroke="#E2E8F0" />
            <PolarAngleAxis
              dataKey="axis"
              tick={{ fontSize: 10, fill: '#475569', fontWeight: 700 }}
            />
            <PolarRadiusAxis
              angle={90}
              domain={[0, 100]}
              tick={{ fontSize: 9, fill: '#94A3B8' }}
              tickCount={4}
            />
            <Tooltip
              formatter={(value) => [`${String(value ?? 0)}%`, 'Mức độ']}
              contentStyle={{
                borderRadius: 12,
                backgroundColor: '#0F172A',
                border: '1px solid #334155',
                color: '#FFFFFF',
                fontSize: 11,
              }}
            />
            <Radar
              name="Mức độ"
              dataKey="score"
              stroke={ui.strokeColor}
              fill={ui.strokeColor}
              fillOpacity={0.28}
              strokeWidth={2.2}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
