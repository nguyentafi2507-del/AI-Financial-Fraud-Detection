import { useMemo } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { BarChart2 } from 'lucide-react'
import { formatCompactMoney } from '../../lib/vietnamese'
import type { TransactionHistoryItem } from '../../types/api'

interface AmountDistributionChartProps {
  transactions: TransactionHistoryItem[]
  medianAmount: number
  p90Amount: number
}

interface HistBin {
  label: string
  rangeLabel: string
  count: number
  isOutlierBin: boolean
}

export function AmountDistributionChart({
  transactions,
  medianAmount,
  p90Amount,
}: AmountDistributionChartProps) {
  const bins = useMemo<HistBin[]>(() => {
    if (transactions.length === 0) return []
    const amounts = transactions.map((t) => t.amount)
    const minVal = Math.min(...amounts)
    const maxVal = Math.max(...amounts)

    if (maxVal <= minVal) {
      return [
        {
          label: formatCompactMoney(minVal),
          rangeLabel: `${formatCompactMoney(minVal)}`,
          count: amounts.length,
          isOutlierBin: false,
        },
      ]
    }

    // Use 5 quantile-aware or log-spaced bins so extreme spikes don't crush normal transactions into 1 bar
    const nBins = 5
    const logMin = Math.log10(minVal + 1)
    const logMax = Math.log10(maxVal + 1)
    const step = (logMax - logMin) / nBins

    const edges: number[] = []
    for (let i = 0; i <= nBins; i++) {
      edges.push(Math.pow(10, logMin + i * step) - 1)
    }
    edges[0] = minVal
    edges[nBins] = maxVal

    const result: HistBin[] = []
    for (let i = 0; i < nBins; i++) {
      const low = edges[i]
      const high = edges[i + 1]
      const count = amounts.filter((a) =>
        i === nBins - 1 ? a >= low && a <= high : a >= low && a < high,
      ).length
      result.push({
        label: `${formatCompactMoney(low)}–${formatCompactMoney(high)}`,
        rangeLabel: `${formatCompactMoney(low)} đến ${formatCompactMoney(high)}`,
        count,
        isOutlierBin: p90Amount > 0 && low >= p90Amount * 0.95,
      })
    }
    return result
  }, [transactions, p90Amount])

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="mb-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
          <BarChart2 className="w-4 h-4 text-violet-600" />
          Phân bố độ lớn số tiền (Histogram)
        </h3>
        <p className="text-[11px] text-slate-400 mt-0.5">
          Chia 5 khoảng log-scale quanh trung vị ({formatCompactMoney(medianAmount)})
        </p>
      </div>

      {bins.length === 0 ? (
        <div className="h-32 flex items-center justify-center text-xs text-slate-400">
          Chưa đủ giao dịch để dựng phân bố.
        </div>
      ) : (
        <div style={{ width: '100%', height: 175 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={bins} margin={{ top: 6, right: 6, left: -22, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 9, fill: '#64748B', fontWeight: 600 }}
                axisLine={false}
                tickLine={false}
                interval={0}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 10, fill: '#94A3B8' }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: 'rgba(148, 163, 184, 0.12)' }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null
                  const row = payload[0].payload as HistBin
                  return (
                    <div className="rounded-xl bg-slate-900/95 text-white px-3 py-2 text-[11px] shadow-lg">
                      <p className="font-bold">Khoảng: {row.rangeLabel}</p>
                      <p className="text-violet-300 mt-0.5">{row.count} giao dịch</p>
                      {row.isOutlierBin && (
                        <p className="text-amber-300 text-[10px] mt-0.5">Nhóm giá trị cao (&ge; P90)</p>
                      )}
                    </div>
                  )
                }}
              />
              <Bar dataKey="count" radius={[8, 8, 2, 2]} maxBarSize={36}>
                {bins.map((b) => (
                  <Cell key={b.label} fill={b.isOutlierBin ? '#F59E0B' : '#7C3AED'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
