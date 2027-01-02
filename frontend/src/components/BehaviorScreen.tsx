import { useState } from 'react'
import { Clock, ListFilter, UserCheck } from 'lucide-react'
import {
  formatMoney,
  formatStepLabel,
  TRANSACTION_TYPES,
  TX_TYPE_META,
} from '../lib/vietnamese'
import type {
  AccountProfileResponse,
  TransactionHistoryItem,
  TransactionType,
} from '../types/api'
import { AmountDistributionChart } from './charts/AmountDistributionChart'
import { HourlyActivityChart } from './charts/HourlyActivityChart'
import { RecipientsBarChart } from './charts/RecipientsBarChart'
import { SpendingTimelineChart } from './charts/SpendingTimelineChart'
import { TxTypeDonutChart } from './charts/TxTypeDonutChart'
import { TxTypeIcon } from './TxTypeIcon'

interface BehaviorScreenProps {
  accountId: string
  customerDisplayName: string
  profile: AccountProfileResponse | null
  transactions: TransactionHistoryItem[]
  loading: boolean
  expanded?: boolean
  onOpenCustomerPicker: () => void
}

export function BehaviorScreen({
  accountId,
  customerDisplayName,
  profile,
  transactions,
  loading,
  expanded = false,
  onOpenCustomerPicker,
}: BehaviorScreenProps) {
  const [typeFilter, setTypeFilter] = useState<'ALL' | TransactionType>('ALL')
  const [showLog, setShowLog] = useState(false)

  if (loading && !profile) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-52 rounded-3xl bg-slate-200" />
        <div className="h-48 rounded-3xl bg-slate-200" />
      </div>
    )
  }

  const filteredTxns =
    typeFilter === 'ALL'
      ? transactions
      : transactions.filter((t) => t.transaction_type === typeFilter)

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Thẻ thông tin khách hàng đang phân tích hành vi */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-3.5 shadow-2xs flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-2xl bg-teal-50 text-teal-700 flex items-center justify-center shrink-0">
            <UserCheck className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <p className="text-[11px] font-semibold text-slate-400">Hồ sơ hành vi khách hàng</p>
            <p className="text-xs font-extrabold text-slate-900 truncate">
              {customerDisplayName}{' '}
              <span className="font-mono font-normal text-slate-500">({accountId})</span>
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          {profile && (
            <div className="hidden sm:flex items-center gap-3 text-[11px] text-slate-600 pr-2 border-r border-slate-200">
              <span>
                Trung vị: <strong className="text-slate-900">{formatMoney(profile.median_amount)}</strong>
              </span>
              <span>
                P90: <strong className="text-slate-900">{formatMoney(profile.p90_amount)}</strong>
              </span>
              <span>
                Tối đa: <strong className="text-slate-900">{formatMoney(profile.max_amount)}</strong>
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={onOpenCustomerPicker}
            className="shrink-0 rounded-xl border border-teal-200 bg-teal-50 px-3 py-1.5 text-xs font-bold text-teal-800 hover:bg-teal-100 transition"
          >
            Đổi KH mẫu
          </button>
        </div>
      </section>

      {/* Bộ lọc loại giao dịch áp dụng trực tiếp cho toàn bộ đồ thị */}
      <section className="rounded-3xl bg-white border border-slate-200/70 p-3.5 shadow-2xs">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
            <ListFilter className="w-3.5 h-3.5 text-teal-600" />
            Xem biểu đồ theo loại giao dịch
          </span>
          <span className="text-[11px] font-bold text-teal-700 tabular-nums">
            {filteredTxns.length} giao dịch
          </span>
        </div>
        <div className="flex gap-1.5 overflow-x-auto pb-0.5 no-scrollbar">
          <button
            type="button"
            onClick={() => setTypeFilter('ALL')}
            className={`shrink-0 px-3 py-1.5 rounded-full text-[11px] font-bold border transition ${
              typeFilter === 'ALL'
                ? 'bg-slate-900 text-white border-slate-900'
                : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
            }`}
          >
            Tất cả
          </button>
          {TRANSACTION_TYPES.map((t) => (
            <button
              key={t}
              type="button"
              onClick={() => setTypeFilter(t)}
              className={`shrink-0 px-3 py-1.5 rounded-full text-[11px] font-bold border transition ${
                typeFilter === t
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
              }`}
            >
              {TX_TYPE_META[t].shortLabel}
            </button>
          ))}
        </div>
      </section>

      {/* Bộ 5 biểu đồ mô tả thói quen chi tiêu */}
      <SpendingTimelineChart
        transactions={filteredTxns}
        medianAmount={profile?.median_amount ?? 0}
        p90Amount={profile?.p90_amount ?? 0}
        height={220}
        title="Biến động số tiền theo thời gian"
      />

      <div className={`grid gap-4 ${expanded ? 'sm:grid-cols-2' : 'grid-cols-1'}`}>
        <AmountDistributionChart
          transactions={filteredTxns}
          medianAmount={profile?.median_amount ?? 0}
          p90Amount={profile?.p90_amount ?? 0}
        />

        <HourlyActivityChart transactions={filteredTxns} height={175} />
      </div>

      <div className={`grid gap-4 ${expanded ? 'sm:grid-cols-2' : 'grid-cols-1'}`}>
        <TxTypeDonutChart
          distribution={profile?.transaction_type_distribution ?? {}}
          transactions={transactions}
          historyCount={profile?.history_count ?? 0}
        />

        <RecipientsBarChart
          topRecipients={profile?.top_recipients ?? []}
          transactions={transactions}
          uniqueCount={profile?.unique_recipients_count ?? 0}
        />
      </div>

      {/* Nhật ký giao dịch thu gọn (nhấn để mở) */}
      <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
        <button
          type="button"
          onClick={() => setShowLog((v) => !v)}
          className="w-full flex items-center justify-between text-left"
        >
          <span className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
            <Clock className="w-4 h-4 text-slate-500" />
            Danh sách giao dịch chi tiết ({filteredTxns.length})
          </span>
          <span className="text-xs font-bold text-teal-700">
            {showLog ? 'Thu gọn' : 'Mở xem'}
          </span>
        </button>

        {showLog && (
          <div className="mt-3 pt-2 border-t border-slate-100 divide-y divide-slate-100">
            {filteredTxns.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-5">
                Không có giao dịch nào khớp bộ lọc.
              </p>
            ) : (
              filteredTxns.slice(0, 30).map((tx) => {
                const meta = TX_TYPE_META[tx.transaction_type] ?? TX_TYPE_META.PAYMENT
                return (
                  <div key={tx.transaction_id} className="flex items-center gap-3 py-2.5">
                    <TxTypeIcon type={tx.transaction_type} size="sm" />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-bold text-slate-900 truncate">
                          {tx.recipient_id}
                        </p>
                        <p
                          className={`text-xs font-extrabold tabular-nums shrink-0 ${
                            meta.sign === '+' ? 'text-emerald-600' : 'text-slate-900'
                          }`}
                        >
                          {meta.sign}
                          {formatMoney(tx.amount)}
                        </p>
                      </div>
                      <div className="flex items-center justify-between gap-2 mt-0.5 text-[10px] text-slate-400">
                        <span className="truncate font-mono">{tx.transaction_id}</span>
                        <span className="shrink-0">{formatStepLabel(tx.step)}</span>
                      </div>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        )}
      </section>
    </div>
  )
}
