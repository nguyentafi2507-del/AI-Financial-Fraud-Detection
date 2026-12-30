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
import { Clock3 } from 'lucide-react'
import { formatCompactMoney } from '../../lib/vietnamese'
import type { TransactionHistoryItem } from '../../types/api'

interface HourlyActivityChartProps {
  transactions: TransactionHistoryItem[]
  height?: number
}

interface BucketRow {
  label: string
  rangeText: string
  count: number
  totalAmount: number
  isNight: boolean
}

const BUCKETS = [
  { label: '0–3h', rangeText: '00:00 – 03:59 (Đêm)', min: 0, max: 3, isNight: true },
  { label: '4–7h', rangeText: '04:00 – 07:59 (Sáng sớm)', min: 4, max: 7, isNight: true },
  { label: '8–11h', rangeText: '08:00 – 11:59 (Sáng)', min: 8, max: 11, isNight: false },
  { label: '12–15h', rangeText: '12:00 – 15:59 (Chiều)', min: 12, max: 15, isNight: false },
  { label: '16–19h', rangeText: '16:00 – 19:59 (Chiều tối)', min: 16, max: 19, isNight: false },
  { label: '20–23h', rangeText: '20:00 – 23:59 (Tối)', min: 20, max: 23, isNight: false },
]

export function HourlyActivityChart({ transactions, height = 175 }: HourlyActivityChartProps) {
  const data = useMemo<BucketRow[]>(() => {
    const rows = BUCKETS.map((b) => ({
      label: b.label,
      rangeText: b.rangeText,
      count: 0,
      totalAmount: 0,
      isNight: b.isNight,
    }))
    for (const tx of transactions) {
      const hour = ((tx.step % 24) + 24) % 24
      const idx = Math.floor(hour / 4)
      if (rows[idx]) {
        rows[idx].count += 1
        rows[idx].totalAmount += tx.amount
      }
    }
    return rows
  }, [transactions])

  const peak = useMemo(
    () => data.reduce((best, cur) => (cur.count > best.count ? cur : best), data[0]),
    [data],
  )

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Clock3 className="w-4 h-4 text-sky-600" />
            Khung giờ hoạt động (0h – 23h)
          </h3>
          <p className="text-[11px] text-slate-400 mt-0.5">
            {peak && peak.count > 0
              ? `Cao điểm: ${peak.label} (${peak.count} giao dịch)`
              : 'Thống kê nhịp sinh học giao dịch theo giờ'}
          </p>
        </div>
      </div>

      {transactions.length === 0 ? (
        <div className="h-32 flex items-center justify-center text-xs text-slate-400">
          Chưa có giao dịch để phân tích khung giờ.
        </div>
      ) : (
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 6, right: 6, left: -22, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 10, fill: '#64748B', fontWeight: 600 }}
                axisLine={false}
                tickLine={false}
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
                  const row = payload[0].payload as BucketRow
                  return (
                    <div className="rounded-xl bg-slate-900/95 text-white px-3 py-2 text-[11px] shadow-lg">
                      <p className="font-bold">{row.rangeText}</p>
                      <p className="text-sky-300 mt-0.5">{row.count} giao dịch</p>
                      <p className="text-slate-300">
                        Tổng tiền: {formatCompactMoney(row.totalAmount)}
                      </p>
                    </div>
                  )
                }}
              />
              <Bar dataKey="count" radius={[8, 8, 2, 2]} maxBarSize={32}>
                {data.map((entry) => (
                  <Cell
                    key={entry.label}
                    fill={
                      entry.count === peak?.count && entry.count > 0
                        ? '#0D9488'
                        : entry.isNight
                          ? '#6366F1'
                          : '#38BDF8'
                    }
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
