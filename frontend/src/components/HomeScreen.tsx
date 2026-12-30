import {
  AlertCircle,
  ChevronRight,
  Send,
  ShieldAlert,
  Sparkles,
  Wallet,
} from 'lucide-react'
import {
  formatCompactMoney,
  formatMoney,
  formatStepLabel,
  TX_TYPE_META,
} from '../lib/vietnamese'
import type {
  AccountProfileResponse,
  AssessmentHistoryItem,
  TransactionHistoryItem,
} from '../types/api'
import { HourlyActivityChart } from './charts/HourlyActivityChart'
import { RiskTrendChart } from './charts/RiskTrendChart'
import { SpendingTimelineChart } from './charts/SpendingTimelineChart'
import { TxTypeDonutChart } from './charts/TxTypeDonutChart'
import { TxTypeIcon } from './TxTypeIcon'

interface HomeScreenProps {
  accountId: string
  profile: AccountProfileResponse | null
  transactions: TransactionHistoryItem[]
  assessments: AssessmentHistoryItem[]
  loading: boolean
  expanded?: boolean
  onOpenAccountPicker: () => void
  onGoEvaluate: (preset?: 'normal' | 'suspicious') => void
  onGoBehavior: () => void
}

export function HomeScreen({
  accountId,
  profile,
  transactions,
  assessments,
  loading,
  expanded = false,
  onOpenAccountPicker,
  onGoEvaluate,
  onGoBehavior,
}: HomeScreenProps) {
  if (loading && !profile) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-36 rounded-[28px] bg-slate-200" />
        <div className="h-56 rounded-3xl bg-slate-200" />
        <div className="h-48 rounded-3xl bg-slate-200" />
      </div>
    )
  }

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Thẻ tài khoản tinh gọn — nhường sân cho đồ thị ngay phía dưới */}
      <section className="relative overflow-hidden rounded-[26px] bg-gradient-to-br from-slate-900 via-slate-800 to-teal-950 p-4 text-white shadow-lg shadow-slate-900/15">
        <div
          className="pointer-events-none absolute -top-10 -right-10 w-36 h-36 rounded-full bg-teal-400/20 blur-2xl"
          aria-hidden="true"
        />

        <div className="relative flex items-center justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1 rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-medium text-teal-200">
              <Sparkles className="w-3 h-3" />
              Hồ sơ dữ liệu PaySim
            </span>
            <button
              type="button"
              onClick={onOpenAccountPicker}
              className="mt-1.5 flex items-center gap-1.5 group"
            >
              <span className="text-lg font-extrabold tracking-tight">{accountId}</span>
              <span className="inline-flex items-center gap-0.5 rounded-full bg-white/15 px-2 py-0.5 text-[10px] font-semibold group-hover:bg-white/25 transition">
                Đổi TK
                <ChevronRight className="w-3 h-3" />
              </span>
            </button>
          </div>
          <div className="w-9 h-9 rounded-2xl bg-white/10 flex items-center justify-center shrink-0">
            <Wallet className="w-4 h-4 text-teal-300" />
          </div>
        </div>

        <div className="relative mt-3.5 pt-3 border-t border-white/10 grid grid-cols-4 gap-2 text-center">
          <div>
            <p className="text-[10px] text-slate-300">Lịch sử</p>
            <p className="text-sm font-extrabold tabular-nums mt-0.5">
              {profile?.history_count ?? 0}
            </p>
          </div>
          <div>
            <p className="text-[10px] text-slate-300">Trung vị</p>
            <p className="text-sm font-extrabold tabular-nums text-teal-200 mt-0.5">
              {profile ? formatCompactMoney(profile.median_amount) : '—'}
            </p>
          </div>
          <div>
            <p className="text-[10px] text-slate-300">Tối đa</p>
            <p className="text-sm font-extrabold tabular-nums mt-0.5">
              {profile ? formatCompactMoney(profile.max_amount) : '—'}
            </p>
          </div>
          <div>
            <p className="text-[10px] text-slate-300">GD 24h</p>
            <p className="text-sm font-extrabold tabular-nums text-sky-300 mt-0.5">
              {profile?.recent_txn_count_24h ?? 0}
            </p>
          </div>
        </div>
      </section>

      {/* Cảnh báo Cold-start */}
      {profile?.insufficient_history && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50/90 p-3 text-amber-900">
          <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <p className="text-xs leading-relaxed">
            <strong>Tài khoản mới (Cold-start):</strong> Dưới 3 giao dịch lịch sử — các biểu đồ xu hướng sẽ hiển thị đầy đủ hơn sau khi phát sinh giao dịch.
          </p>
        </div>
      )}

      {/* Thanh hành động nhanh nhỏ gọn */}
      <section className="grid grid-cols-2 gap-2.5">
        <button
          type="button"
          onClick={() => onGoEvaluate('normal')}
          className="flex items-center justify-center gap-2 rounded-2xl bg-teal-600 py-2.5 px-3 text-xs font-bold text-white shadow-sm shadow-teal-600/20 hover:bg-teal-700 active:scale-[0.98] transition"
        >
          <Send className="w-3.5 h-3.5" />
          Kiểm tra GD mới
        </button>
        <button
          type="button"
          onClick={() => onGoEvaluate('suspicious')}
          className="flex items-center justify-center gap-2 rounded-2xl bg-white border border-rose-200 py-2.5 px-3 text-xs font-bold text-rose-700 hover:bg-rose-50 active:scale-[0.98] transition"
        >
          <ShieldAlert className="w-3.5 h-3.5" />
          Thử ca nghi ngờ
        </button>
      </section>

      {/* KHU VỰC ĐỒ THỊ MÔ TẢ CHÍNH (CHART-FIRST) */}
      <SpendingTimelineChart
        transactions={transactions}
        medianAmount={profile?.median_amount ?? 0}
        p90Amount={profile?.p90_amount ?? 0}
        height={215}
      />

      <div className={`grid gap-4 ${expanded ? 'sm:grid-cols-2' : 'grid-cols-1'}`}>
        <TxTypeDonutChart
          distribution={profile?.transaction_type_distribution ?? {}}
          transactions={transactions}
          historyCount={profile?.history_count ?? 0}
        />

        <HourlyActivityChart transactions={transactions} height={165} />
      </div>

      {/* Nếu đã có lịch sử đánh giá, hiển thị ngay biểu đồ xu hướng rủi ro */}
      {assessments.length > 0 && <RiskTrendChart assessments={assessments} height={185} />}

      {/* 3 giao dịch mới nhất gọn nhẹ */}
      <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-xs font-bold text-slate-700 uppercase tracking-wide">
            3 giao dịch mới nhất
          </h2>
          <button
            type="button"
            onClick={onGoBehavior}
            className="inline-flex items-center gap-0.5 text-xs font-semibold text-teal-700 hover:text-teal-800"
          >
            Xem tất cả biểu đồ
            <ChevronRight className="w-4 h-4" />
          </button>
        </div>

        {transactions.length === 0 ? (
          <p className="text-xs text-slate-400 text-center py-4">Chưa có giao dịch lịch sử.</p>
        ) : (
          <div className="divide-y divide-slate-100">
            {transactions.slice(0, 3).map((tx) => {
              const meta = TX_TYPE_META[tx.transaction_type] ?? TX_TYPE_META.PAYMENT
              return (
                <div key={tx.transaction_id} className="flex items-center gap-3 py-2.5 first:pt-1 last:pb-0">
                  <TxTypeIcon type={tx.transaction_type} size="sm" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-bold text-slate-900 truncate">{tx.recipient_id}</p>
                      <p
                        className={`text-xs font-extrabold tabular-nums shrink-0 ${
                          meta.sign === '+' ? 'text-emerald-600' : 'text-slate-900'
                        }`}
                      >
                        {meta.sign}
                        {formatMoney(tx.amount)}
                      </p>
                    </div>
                    <div className="flex items-center justify-between gap-2 text-[10px] text-slate-400 mt-0.5">
                      <span>{meta.shortLabel}</span>
                      <span>{formatStepLabel(tx.step)}</span>
                    </div>
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
