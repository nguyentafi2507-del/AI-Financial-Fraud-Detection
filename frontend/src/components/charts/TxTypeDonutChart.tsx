import { useMemo } from 'react'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { PieChart as PieIcon } from 'lucide-react'
import { formatCompactMoney, TX_TYPE_META } from '../../lib/vietnamese'
import type { TransactionHistoryItem, TransactionType } from '../../types/api'

interface TxTypeDonutChartProps {
  distribution: Record<string, number>
  transactions: TransactionHistoryItem[]
  historyCount: number
}

interface SliceItem {
  key: string
  name: string
  pct: number
  count: number
  totalAmount: number
  color: string
}

export function TxTypeDonutChart({
  distribution,
  transactions,
  historyCount,
}: TxTypeDonutChartProps) {
  const slices = useMemo<SliceItem[]>(() => {
    const totalsByType: Record<string, { count: number; amount: number }> = {}
    for (const tx of transactions) {
      const k = tx.transaction_type
      if (!totalsByType[k]) totalsByType[k] = { count: 0, amount: 0 }
      totalsByType[k].count += 1
      totalsByType[k].amount += tx.amount
    }

    return Object.entries(distribution)
      .sort((a, b) => b[1] - a[1])
      .map(([key, share]) => {
        const meta = TX_TYPE_META[key as TransactionType]
        return {
          key,
          name: meta?.shortLabel ?? key,
          pct: Math.round(share * 100),
          count: totalsByType[key]?.count ?? Math.round(share * historyCount),
          totalAmount: totalsByType[key]?.amount ?? 0,
          color: meta?.barColor ?? '#0D9488',
        }
      })
  }, [distribution, transactions, historyCount])

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="mb-2">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
          <PieIcon className="w-4 h-4 text-indigo-600" />
          Cơ cấu loại giao dịch
        </h3>
        <p className="text-[11px] text-slate-400 mt-0.5">
          Tỷ trọng từng loại giao dịch trong hồ sơ hành vi
        </p>
      </div>

      {slices.length === 0 ? (
        <div className="h-36 flex items-center justify-center text-xs text-slate-400">
          Chưa có dữ liệu phân bố loại giao dịch.
        </div>
      ) : (
        <div className="grid grid-cols-12 items-center gap-2">
          <div className="col-span-5 relative h-36">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={slices}
                  dataKey="pct"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={38}
                  outerRadius={58}
                  paddingAngle={3}
                  strokeWidth={0}
                >
                  {slices.map((s) => (
                    <Cell key={s.key} fill={s.color} />
                  ))}
                </Pie>
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const s = payload[0].payload as SliceItem
                    return (
                      <div className="rounded-xl bg-slate-900/95 text-white px-2.5 py-1.5 text-[11px] shadow-lg">
                        <p className="font-bold">{s.name}</p>
                        <p className="text-teal-300">
                          {s.pct}% ({s.count} GD)
                        </p>
                        {s.totalAmount > 0 && (
                          <p className="text-slate-300">Tổng: {formatCompactMoney(s.totalAmount)}</p>
                        )}
                      </div>
                    )
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-lg font-extrabold text-slate-900 tabular-nums">
                {historyCount}
              </span>
              <span className="text-[9px] font-semibold uppercase tracking-wide text-slate-400">
                Giao dịch
              </span>
            </div>
          </div>

          <div className="col-span-7 space-y-2">
            {slices.map((s) => (
              <div key={s.key} className="flex items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <span
                    className="w-2.5 h-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: s.color }}
                  />
                  <span className="font-semibold text-slate-700 truncate">{s.name}</span>
                </div>
                <div className="text-right shrink-0 tabular-nums">
                  <span className="font-extrabold text-slate-900">{s.pct}%</span>
                  <span className="text-[10px] text-slate-400 ml-1">({s.count})</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </section>
  )
}
