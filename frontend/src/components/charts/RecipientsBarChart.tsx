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
import { Users } from 'lucide-react'
import { formatMoney } from '../../lib/vietnamese'
import type { TopRecipient, TransactionHistoryItem } from '../../types/api'

interface RecipientsBarChartProps {
  topRecipients: TopRecipient[]
  transactions: TransactionHistoryItem[]
  uniqueCount: number
}

interface RecipientRow {
  recipient: string
  shortName: string
  count: number
  totalAmount: number
}

const COLORS = ['#0D9488', '#0284C7', '#4F46E5', '#8B5CF6', '#64748B']

export function RecipientsBarChart({
  topRecipients,
  transactions,
  uniqueCount,
}: RecipientsBarChartProps) {
  const data = useMemo<RecipientRow[]>(() => {
    const sums: Record<string, number> = {}
    for (const tx of transactions) {
      sums[tx.recipient_id] = (sums[tx.recipient_id] ?? 0) + tx.amount
    }
    return topRecipients.slice(0, 5).map((r) => ({
      recipient: r.recipient_id,
      shortName:
        r.recipient_id.length > 11 ? `${r.recipient_id.slice(0, 10)}…` : r.recipient_id,
      count: r.count,
      totalAmount: sums[r.recipient_id] ?? 0,
    }))
  }, [topRecipients, transactions])

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Users className="w-4 h-4 text-teal-600" />
            Top người nhận thường xuyên
          </h3>
          <p className="text-[11px] text-slate-400 mt-0.5">
            Tổng cộng {uniqueCount} người nhận khác nhau trong lịch sử
          </p>
        </div>
      </div>

      {data.length === 0 ? (
        <div className="h-32 flex items-center justify-center text-xs text-slate-400">
          Chưa có người nhận nào được ghi nhận.
        </div>
      ) : (
        <div style={{ width: '100%', height: Math.max(150, data.length * 36) }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={data}
              layout="vertical"
              margin={{ top: 4, right: 16, left: 6, bottom: 0 }}
            >
              <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
              <XAxis
                type="number"
                allowDecimals={false}
                tick={{ fontSize: 10, fill: '#94A3B8' }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="shortName"
                width={82}
                tick={{ fontSize: 10, fill: '#475569', fontWeight: 600 }}
                axisLine={false}
                tickLine={false}
              />
              <Tooltip
                cursor={{ fill: 'rgba(148, 163, 184, 0.1)' }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null
                  const row = payload[0].payload as RecipientRow
                  return (
                    <div className="rounded-xl bg-slate-900/95 text-white px-3 py-2 text-[11px] shadow-lg">
                      <p className="font-bold font-mono">{row.recipient}</p>
                      <p className="text-teal-300 mt-0.5">{row.count} lần giao dịch</p>
                      {row.totalAmount > 0 && (
                        <p className="text-slate-300">
                          Tổng giá trị: {formatMoney(row.totalAmount)}
                        </p>
                      )}
                    </div>
                  )
                }}
              />
              <Bar dataKey="count" radius={[0, 8, 8, 0]} barSize={18}>
                {data.map((entry, idx) => (
                  <Cell key={entry.recipient} fill={COLORS[idx % COLORS.length]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </section>
  )
}
