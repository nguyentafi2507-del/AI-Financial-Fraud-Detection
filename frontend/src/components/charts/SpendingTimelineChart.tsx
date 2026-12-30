import { useMemo, useState } from 'react'
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { TrendingUp } from 'lucide-react'
import {
  formatCompactMoney,
  formatMoney,
  formatStepLabel,
  TX_TYPE_META,
} from '../../lib/vietnamese'
import type { TransactionHistoryItem } from '../../types/api'

interface SpendingTimelineChartProps {
  transactions: TransactionHistoryItem[]
  medianAmount: number
  p90Amount: number
  height?: number
  title?: string
}

interface TimelinePoint {
  idx: number
  step: number
  stepShort: string
  stepFull: string
  amount: number
  logAmount: number
  displayVal: number
  typeLabel: string
  recipient: string
  isSpike: boolean
}

export function SpendingTimelineChart({
  transactions,
  medianAmount,
  p90Amount,
  height = 210,
  title = 'Biểu đồ dòng tiền theo thời gian',
}: SpendingTimelineChartProps) {
  const [useLogScale, setUseLogScale] = useState(false)

  const data = useMemo<TimelinePoint[]>(() => {
    const ordered = [...transactions].sort((a, b) => a.step - b.step)
    return ordered.map((tx, idx) => {
      const logVal = Number(Math.log10(tx.amount + 1).toFixed(3))
      return {
        idx: idx + 1,
        step: tx.step,
        stepShort: `S${tx.step}`,
        stepFull: formatStepLabel(tx.step),
        amount: tx.amount,
        logAmount: logVal,
        displayVal: useLogScale ? logVal : tx.amount,
        typeLabel: TX_TYPE_META[tx.transaction_type]?.shortLabel ?? tx.transaction_type,
        recipient: tx.recipient_id,
        isSpike: p90Amount > 0 && tx.amount > p90Amount,
      }
    })
  }, [transactions, p90Amount, useLogScale])

  const medianLine = useLogScale ? Math.log10(medianAmount + 1) : medianAmount
  const p90Line = useLogScale ? Math.log10(p90Amount + 1) : p90Amount

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <TrendingUp className="w-4 h-4 text-teal-600" />
            {title}
          </h3>
          <p className="text-[11px] text-slate-400 mt-0.5">
            So sánh từng giao dịch với đường nền trung vị & phân vị 90%
          </p>
        </div>

        <button
          type="button"
          onClick={() => setUseLogScale((v) => !v)}
          className={`shrink-0 rounded-full px-2.5 py-1 text-[10px] font-bold border transition ${
            useLogScale
              ? 'bg-slate-900 text-white border-slate-900'
              : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
          }`}
        >
          {useLogScale ? 'Thang Log10' : 'Thang Tuyến tính'}
        </button>
      </div>

      {data.length === 0 ? (
        <div className="h-36 flex items-center justify-center text-xs text-slate-400">
          Chưa đủ giao dịch để vẽ biểu đồ thời gian.
        </div>
      ) : (
        <>
          <div style={{ width: '100%', height }}>
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data} margin={{ top: 8, right: 8, left: -14, bottom: 0 }}>
                <defs>
                  <linearGradient id="amountAreaGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#0D9488" stopOpacity={0.32} />
                    <stop offset="95%" stopColor="#0D9488" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
                <XAxis
                  dataKey="stepShort"
                  tick={{ fontSize: 10, fill: '#94A3B8' }}
                  axisLine={false}
                  tickLine={false}
                  interval="preserveStartEnd"
                />
                <YAxis
                  tick={{ fontSize: 10, fill: '#94A3B8' }}
                  axisLine={false}
                  tickLine={false}
                  tickFormatter={(v: number) =>
                    useLogScale ? `10^${v.toFixed(1)}` : formatCompactMoney(v)
                  }
                />
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const pt = payload[0].payload as TimelinePoint
                    return (
                      <div className="rounded-2xl bg-slate-900/95 text-white px-3 py-2 text-xs shadow-xl border border-slate-700">
                        <p className="font-bold text-teal-300 tabular-nums">
                          {formatMoney(pt.amount)}
                        </p>
                        <p className="text-[11px] text-slate-200 mt-0.5">
                          {pt.typeLabel} → {pt.recipient}
                        </p>
                        <p className="text-[10px] text-slate-400 mt-0.5">{pt.stepFull}</p>
                        {pt.isSpike && (
                          <p className="text-[10px] font-bold text-amber-300 mt-1">
                            ▲ Vượt ngưỡng phân vị 90%
                          </p>
                        )}
                      </div>
                    )
                  }}
                />
                {medianAmount > 0 && (
                  <ReferenceLine
                    y={medianLine}
                    stroke="#0284C7"
                    strokeDasharray="4 4"
                    strokeWidth={1.5}
                  />
                )}
                {p90Amount > 0 && (
                  <ReferenceLine
                    y={p90Line}
                    stroke="#F59E0B"
                    strokeDasharray="4 4"
                    strokeWidth={1.5}
                  />
                )}
                <Area
                  type="monotone"
                  dataKey="displayVal"
                  stroke="#0D9488"
                  strokeWidth={2.2}
                  fill="url(#amountAreaGrad)"
                  dot={(props) => {
                    const { cx, cy, payload } = props as {
                      cx?: number
                      cy?: number
                      payload?: TimelinePoint
                    }
                    if (cx === undefined || cy === undefined || !payload) return <g />
                    if (payload.isSpike) {
                      return (
                        <circle
                          key={`dot-${payload.idx}`}
                          cx={cx}
                          cy={cy}
                          r={4}
                          fill="#F59E0B"
                          stroke="#FFFFFF"
                          strokeWidth={1.5}
                        />
                      )
                    }
                    return (
                      <circle
                        key={`dot-${payload.idx}`}
                        cx={cx}
                        cy={cy}
                        r={2.5}
                        fill="#0D9488"
                      />
                    )
                  }}
                  activeDot={{ r: 5, fill: '#0F766E', stroke: '#FFFFFF', strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>

          <div className="mt-2.5 flex flex-wrap items-center gap-3 text-[11px] text-slate-500 pt-2 border-t border-slate-100">
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-sky-600 inline-block" />
              Trung vị ({formatCompactMoney(medianAmount)})
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-3 h-0.5 bg-amber-500 inline-block" />
              P90 ({formatCompactMoney(p90Amount)})
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-amber-500 inline-block" />
              Giao dịch đột biến
            </span>
          </div>
        </>
      )}
    </section>
  )
}
