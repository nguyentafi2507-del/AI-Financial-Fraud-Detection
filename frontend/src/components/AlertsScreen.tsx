import { useCallback, useEffect, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowDownUp,
  CheckCircle2,
  ChevronRight,
  Clock,
  FileCheck2,
  History,
  Info,
  Loader2,
  RefreshCw,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  User,
  Users,
} from 'lucide-react'
import { ApiClientError, fraudApi } from '../lib/api'
import {
  ALERT_STATUS_UI,
  DECISION_UI,
  formatDateTimeVi,
  formatMoney,
  formatPercent,
  formatStepLabel,
  RISK_LEVEL_UI,
  RULE_LABELS_VI,
  SEVERITY_UI,
  translateApiTextVi,
  TX_TYPE_META,
} from '../lib/vietnamese'
import type {
  AlertDetailResponse,
  AlertListItem,
  AlertSummaryStats,
  AnalystDecisionType,
  TransactionType,
} from '../types/api'
import { BottomSheet } from './BottomSheet'
import { RiskGauge } from './RiskGauge'
import { ShapBars } from './ShapBars'

interface AlertsScreenProps {
  analystName: string
  sampleAccountId: string
  initialOpenAlertId: string | null
  onConsumedInitialAlert: () => void
  onGoEvaluate: () => void
  onSelectCustomerAccount: (accountId: string) => void
  onAlertStatsChange?: (openCount: number, highRiskCount: number) => void
}

const EMPTY_SUMMARY: AlertSummaryStats = {
  total_all: 0,
  open_count: 0,
  in_review_count: 0,
  closed_count: 0,
  high_risk_count: 0,
  unusual_count: 0,
}

export function AlertsScreen({
  analystName,
  sampleAccountId,
  initialOpenAlertId,
  onConsumedInitialAlert,
  onGoEvaluate,
  onSelectCustomerAccount,
  onAlertStatsChange,
}: AlertsScreenProps) {
  const [statusFilter, setStatusFilter] = useState<'ALL' | 'OPEN' | 'IN_REVIEW' | 'CLOSED'>('ALL')
  const [levelFilter, setLevelFilter] = useState<'ALL' | 'HIGH_RISK' | 'UNUSUAL'>('ALL')
  const [sortBy, setSortBy] = useState<'risk_score' | 'amount' | 'created_at'>('risk_score')

  const [alerts, setAlerts] = useState<AlertListItem[]>([])
  const [summary, setSummary] = useState<AlertSummaryStats>(EMPTY_SUMMARY)
  const [loading, setLoading] = useState(true)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [seedingSamples, setSeedingSamples] = useState(false)

  // Detail modal state
  const [activeAlertId, setActiveAlertId] = useState<string | null>(null)
  const [detail, setDetail] = useState<AlertDetailResponse | null>(null)
  const [loadingDetail, setLoadingDetail] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [historyTab, setHistoryTab] = useState<'sender' | 'recipient'>('sender')

  // Decision form state
  const [decisionChoice, setDecisionChoice] = useState<AnalystDecisionType>('SUSPICIOUS')
  const [decisionNote, setDecisionNote] = useState('')
  const [submittingDecision, setSubmittingDecision] = useState(false)
  const [decisionFeedback, setDecisionFeedback] = useState<{
    kind: 'success' | 'conflict' | 'error'
    text: string
  } | null>(null)

  const fetchAlerts = useCallback(async () => {
    setLoading(true)
    setErrorMsg(null)
    try {
      const res = await fraudApi.listAlerts({
        status: statusFilter,
        risk_level: levelFilter,
        sort_by: sortBy,
        sort_order: 'desc',
        limit: 50,
      })
      setAlerts(res.items)
      setSummary(res.summary)
      onAlertStatsChange?.(res.summary.open_count, res.summary.high_risk_count)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể tải hàng đợi cảnh báo.')
    } finally {
      setLoading(false)
    }
  }, [statusFilter, levelFilter, sortBy, onAlertStatsChange])

  const openAlertDetail = useCallback(async (alertId: string) => {
    setActiveAlertId(alertId)
    setLoadingDetail(true)
    setDetailError(null)
    setDecisionFeedback(null)
    setDecisionNote('')
    setHistoryTab('sender')
    try {
      const d = await fraudApi.getAlertDetail(alertId)
      setDetail(d)
      setDecisionChoice(d.risk_level === 'HIGH_RISK' ? 'SUSPICIOUS' : 'NEEDS_REVIEW')
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Không thể tải chi tiết hồ sơ cảnh báo.')
    } finally {
      setLoadingDetail(false)
    }
  }, [])

  useEffect(() => {
    fetchAlerts()
  }, [fetchAlerts])

  useEffect(() => {
    if (initialOpenAlertId) {
      openAlertDetail(initialOpenAlertId)
      onConsumedInitialAlert()
    }
  }, [initialOpenAlertId, openAlertDetail, onConsumedInitialAlert])

  const handleSubmitDecision = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!detail) return
    setSubmittingDecision(true)
    setDecisionFeedback(null)
    try {
      const updated = await fraudApi.submitAlertDecision(detail.alert_id, {
        decision: decisionChoice,
        note: decisionNote.trim() || undefined,
        expected_version: detail.version,
        reviewed_by: analystName,
      })
      setDetail(updated)
      setDecisionNote('')
      setDecisionFeedback({
        kind: 'success',
        text: `Đã ghi nhận quyết định "${DECISION_UI[decisionChoice]?.shortLabel}" (hồ sơ v${updated.version}).`,
      })
      fetchAlerts()
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 409) {
        setDecisionFeedback({
          kind: 'conflict',
          text: err.message,
        })
      } else {
        setDecisionFeedback({
          kind: 'error',
          text: err instanceof Error ? err.message : 'Không thể lưu quyết định xử lý.',
        })
      }
    } finally {
      setSubmittingDecision(false)
    }
  }

  const handleGenerateSampleAlerts = async () => {
    if (!sampleAccountId) {
      onGoEvaluate()
      return
    }
    setSeedingSamples(true)
    setErrorMsg(null)
    try {
      const prof = await fraudApi.getAccountProfile(sampleAccountId)
      const baseStep = (prof.last_observed_step ?? 100) + 1
      const bigAmount = Math.max(Math.round((prof.max_amount || 100000) * 6), 850000)
      const midAmount = Math.max(Math.round((prof.max_amount || 80000) * 3.5), 420000)
      const suffix = Math.random().toString(16).slice(2, 6)

      await fraudApi.evaluateTransaction({
        transaction_id: `demo-alert-hi-${suffix}`,
        account_id: sampleAccountId,
        recipient_id: `C_LA_${Math.floor(10000 + Math.random() * 89999)}`,
        step: baseStep,
        transaction_type: 'TRANSFER',
        amount: bigAmount,
        old_balance_org: bigAmount,
      })
      await fraudApi.evaluateTransaction({
        transaction_id: `demo-alert-co-${suffix}`,
        account_id: sampleAccountId,
        recipient_id: `C_RUT_${Math.floor(10000 + Math.random() * 89999)}`,
        step: baseStep + 1,
        transaction_type: 'CASH_OUT',
        amount: midAmount,
        old_balance_org: midAmount,
      })
      await fetchAlerts()
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : 'Không thể tạo cảnh báo mẫu. Hãy kiểm tra mô hình AI đã sẵn sàng chưa.',
      )
    } finally {
      setSeedingSamples(false)
    }
  }

  const kpiCards = [
    {
      label: 'Cần xử lý',
      value: summary.open_count,
      tone: 'bg-rose-50/90 border-rose-200/80 text-rose-700',
      filterVal: 'OPEN' as const,
    },
    {
      label: 'Đang xem xét',
      value: summary.in_review_count,
      tone: 'bg-amber-50/90 border-amber-200/80 text-amber-800',
      filterVal: 'IN_REVIEW' as const,
    },
    {
      label: 'Đã đóng',
      value: summary.closed_count,
      tone: 'bg-emerald-50/90 border-emerald-200/80 text-emerald-700',
      filterVal: 'CLOSED' as const,
    },
    {
      label: 'Rủi ro cao',
      value: summary.high_risk_count,
      tone: 'bg-slate-900 border-slate-800 text-white',
      filterVal: 'ALL' as const,
      isHighRiskCard: true,
    },
  ]

  return (
    <div className="space-y-4 animate-fade-in">
      {/* 4 Thẻ KPI tổng quan Hàng đợi */}
      <section className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
        {kpiCards.map((card) => (
          <button
            key={card.label}
            type="button"
            onClick={() => {
              if (card.isHighRiskCard) {
                setStatusFilter('ALL')
                setLevelFilter((prev) => (prev === 'HIGH_RISK' ? 'ALL' : 'HIGH_RISK'))
              } else {
                setLevelFilter('ALL')
                setStatusFilter((prev) => (prev === card.filterVal ? 'ALL' : card.filterVal))
              }
            }}
            className={`rounded-2xl border p-3.5 text-left transition active:scale-[0.98] shadow-2xs ${card.tone}`}
          >
            <p className="text-[11px] font-bold opacity-80">{card.label}</p>
            <p className="text-2xl font-extrabold tabular-nums mt-1">{card.value}</p>
          </button>
        ))}
      </section>

      {/* Thanh bộ lọc & sắp xếp gọn gàng */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-3.5 shadow-2xs space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap gap-1.5">
            {(
              [
                ['ALL', `Tất cả (${summary.total_all})`],
                ['OPEN', `Cần xử lý (${summary.open_count})`],
                ['IN_REVIEW', `Đang xem (${summary.in_review_count})`],
                ['CLOSED', `Đã đóng (${summary.closed_count})`],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setStatusFilter(key)}
                className={`px-3 py-1.5 rounded-full text-[11px] font-bold border transition ${
                  statusFilter === key
                    ? 'bg-teal-600 text-white border-teal-600'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1.5">
            <select
              aria-label="Lọc mức rủi ro"
              value={levelFilter}
              onChange={(e) => setLevelFilter(e.target.value as 'ALL' | 'HIGH_RISK' | 'UNUSUAL')}
              className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px] font-bold text-slate-700 outline-none focus:border-teal-500"
            >
              <option value="ALL">Mọi mức độ</option>
              <option value="HIGH_RISK">Chỉ Rủi ro cao</option>
              <option value="UNUSUAL">Chỉ Bất thường</option>
            </select>

            <div className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-slate-50 px-2 py-1.5">
              <ArrowDownUp className="w-3 h-3 text-slate-400" />
              <select
                aria-label="Sắp xếp hàng đợi"
                value={sortBy}
                onChange={(e) =>
                  setSortBy(e.target.value as 'risk_score' | 'amount' | 'created_at')
                }
                className="bg-transparent text-[11px] font-bold text-slate-700 outline-none"
              >
                <option value="risk_score">Rủi ro cao nhất</option>
                <option value="amount">Số tiền lớn nhất</option>
                <option value="created_at">Mới nhất</option>
              </select>
            </div>

            <button
              type="button"
              onClick={fetchAlerts}
              title="Làm mới hàng đợi"
              className="p-2 rounded-xl border border-slate-200 bg-slate-50 text-slate-600 hover:text-teal-700 hover:bg-teal-50 transition"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </section>

      {errorMsg && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-800">
          <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          <span>{errorMsg}</span>
        </div>
      )}

      {/* Danh sách hồ sơ cảnh báo */}
      {loading && alerts.length === 0 ? (
        <div className="space-y-3 animate-pulse">
          <div className="h-24 rounded-3xl bg-slate-200" />
          <div className="h-24 rounded-3xl bg-slate-200" />
          <div className="h-24 rounded-3xl bg-slate-200" />
        </div>
      ) : alerts.length === 0 ? (
        <div className="rounded-3xl bg-white border border-slate-200/80 p-8 text-center shadow-2xs space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-teal-50 text-teal-600 flex items-center justify-center mx-auto">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <div>
            <p className="text-sm font-extrabold text-slate-900">
              {summary.total_all === 0
                ? 'Hàng đợi cảnh báo hiện đang trống'
                : 'Không có cảnh báo nào khớp bộ lọc'}
            </p>
            <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto leading-relaxed">
              {summary.total_all === 0
                ? 'Mỗi giao dịch có mức Bất thường hoặc Rủi ro cao sẽ tự động tạo hồ sơ tại đây để chuyên viên rà soát.'
                : 'Hãy đổi bộ lọc trạng thái hoặc mức độ ở phía trên để xem các hồ sơ khác.'}
            </p>
          </div>
          {summary.total_all === 0 && (
            <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
              <button
                type="button"
                disabled={seedingSamples}
                onClick={handleGenerateSampleAlerts}
                className="inline-flex items-center gap-1.5 rounded-2xl bg-teal-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60 transition"
              >
                {seedingSamples ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Đang chạy AI chấm điểm mẫu...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-3.5 h-3.5" />
                    Tạo nhanh 2 cảnh báo mẫu bằng AI
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={onGoEvaluate}
                className="rounded-2xl border border-slate-200 bg-white px-4 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 transition"
              >
                Tự nhập giao dịch kiểm tra
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-2.5">
          {alerts.map((item) => {
            const riskUi = RISK_LEVEL_UI[item.risk_level] ?? RISK_LEVEL_UI.UNUSUAL
            const statusUi = ALERT_STATUS_UI[item.status] ?? ALERT_STATUS_UI.OPEN
            const txMeta =
              TX_TYPE_META[item.transaction_type as TransactionType] ?? TX_TYPE_META.TRANSFER
            const latestDecisionUi = item.latest_decision
              ? DECISION_UI[item.latest_decision]
              : null
            const RiskIcon = item.risk_level === 'HIGH_RISK' ? ShieldAlert : AlertTriangle

            return (
              <button
                key={item.alert_id}
                type="button"
                onClick={() => openAlertDetail(item.alert_id)}
                className="w-full text-left rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs hover:border-teal-400 hover:shadow-sm active:scale-[0.995] transition"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0 space-y-1.5">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${riskUi.pillClass}`}
                      >
                        <RiskIcon className="w-3 h-3" />
                        {riskUi.label}
                      </span>
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${statusUi.badgeClass}`}
                      >
                        {statusUi.label}
                      </span>
                      <span
                        className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${txMeta.badgeClass}`}
                      >
                        {txMeta.shortLabel}
                      </span>
                      {latestDecisionUi && (
                        <span
                          className={`inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-bold border ${latestDecisionUi.badgeClass}`}
                        >
                          Kết quả: {latestDecisionUi.shortLabel}
                        </span>
                      )}
                    </div>

                    <div className="flex items-center gap-2 flex-wrap text-sm font-extrabold text-slate-900">
                      <span className="tabular-nums">{formatMoney(item.amount)}</span>
                      <span className="text-slate-300">·</span>
                      <span className="text-xs font-semibold text-slate-700 font-mono">
                        {item.account_id} → {item.recipient_id}
                      </span>
                    </div>

                    <p className="text-[11px] text-slate-500 flex items-center gap-2 flex-wrap">
                      <span>Mã GD: {item.transaction_id}</span>
                      <span>·</span>
                      <span>{formatStepLabel(item.step)}</span>
                      <span>·</span>
                      <span>{formatDateTimeVi(item.created_at)}</span>
                    </p>
                  </div>

                  <div className="shrink-0 flex items-center gap-2">
                    <div className="text-right">
                      <p className={`text-2xl font-extrabold tabular-nums ${riskUi.textColor}`}>
                        {formatPercent(item.risk_score)}
                      </p>
                      <p className="text-[10px] font-semibold text-slate-400">Điểm rủi ro</p>
                    </div>
                    <ChevronRight className="w-4 h-4 text-slate-300" />
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      )}

      {/* Hồ sơ Chi tiết Cảnh báo (Case Dossier + 2-sided history + SHAP + Decision Audit) */}
      <BottomSheet
        open={Boolean(activeAlertId)}
        title={detail ? `Hồ sơ cảnh báo · ${detail.transaction_id}` : 'Đang mở hồ sơ cảnh báo...'}
        subtitle={
          detail
            ? `${detail.account_id} → ${detail.recipient_id} · Phiên bản v${detail.version}`
            : undefined
        }
        onClose={() => {
          setActiveAlertId(null)
          setDetail(null)
        }}
      >
        {loadingDetail && !detail ? (
          <div className="py-10 flex flex-col items-center justify-center gap-2 text-slate-500 text-xs">
            <Loader2 className="w-6 h-6 animate-spin text-teal-600" />
            <span>Đang tải đầy đủ bằng chứng giao dịch...</span>
          </div>
        ) : detailError ? (
          <div className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
            {detailError}
          </div>
        ) : detail ? (
          <div className="space-y-4">
            {/* Tóm tắt giao dịch + nút xem hồ sơ khách hàng */}
            <div className="rounded-2xl border border-slate-200/80 bg-slate-50 p-3.5 space-y-2.5 text-xs">
              <div className="flex items-center justify-between gap-2 flex-wrap">
                <div className="flex items-center gap-1.5">
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${
                      (ALERT_STATUS_UI[detail.status] ?? ALERT_STATUS_UI.OPEN).badgeClass
                    }`}
                  >
                    {(ALERT_STATUS_UI[detail.status] ?? ALERT_STATUS_UI.OPEN).label}
                  </span>
                  <span className="text-[11px] font-semibold text-slate-500">
                    {formatStepLabel(detail.step)}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onSelectCustomerAccount(detail.account_id)
                    setActiveAlertId(null)
                  }}
                  className="text-[11px] font-bold text-teal-700 hover:underline"
                >
                  Xem biểu đồ khách hàng →
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2.5 pt-1">
                <div className="rounded-xl bg-white p-2.5 border border-slate-100">
                  <p className="text-[10px] font-semibold text-slate-400">Số tiền giao dịch</p>
                  <p className="text-base font-extrabold text-slate-900 tabular-nums mt-0.5">
                    {formatMoney(detail.amount)}
                  </p>
                </div>
                <div className="rounded-xl bg-white p-2.5 border border-slate-100">
                  <p className="text-[10px] font-semibold text-slate-400">Số dư trước GD</p>
                  <p className="text-base font-extrabold text-slate-900 tabular-nums mt-0.5">
                    {detail.old_balance_org !== null && detail.old_balance_org !== undefined
                      ? formatMoney(detail.old_balance_org)
                      : 'Không cung cấp'}
                  </p>
                </div>
              </div>
            </div>

            {/* 3 điểm thành phần */}
            <RiskGauge
              riskScore={detail.risk_score}
              riskLevel={detail.risk_level}
              fraudScore={detail.fraud_score}
              anomalyScore={detail.anomaly_score}
              ruleScore={detail.rule_score}
            />

            {/* Giải thích AI TreeSHAP */}
            <ShapBars contributions={detail.feature_contributions} />

            {/* Các tín hiệu luật & khuyến nghị */}
            <section className="rounded-2xl border border-slate-200/80 bg-white p-3.5 space-y-3">
              <div>
                <h4 className="text-xs font-extrabold text-slate-900 mb-2">
                  Dấu hiệu luật hành vi ({detail.signals.length})
                </h4>
                {detail.signals.length === 0 ? (
                  <p className="text-xs text-slate-500">Không có luật cứng nào bị kích hoạt.</p>
                ) : (
                  <div className="space-y-1.5">
                    {detail.signals.map((sig, i) => {
                      const sev = SEVERITY_UI[sig.severity] ?? SEVERITY_UI.LOW
                      return (
                        <div key={i} className="rounded-xl bg-slate-50 p-2.5 border border-slate-100">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-slate-900">
                              {RULE_LABELS_VI[sig.rule_id] ?? sig.rule_id}
                            </span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${sev.className}`}
                            >
                              {sev.label}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-600 mt-1">
                            {translateApiTextVi(sig.description)}
                          </p>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>

              {detail.recommendations.length > 0 && (
                <div className="pt-2.5 border-t border-slate-100">
                  <h4 className="text-xs font-extrabold text-slate-900 mb-1.5">
                    Gợi ý thao tác xác minh
                  </h4>
                  <ul className="space-y-1.5">
                    {detail.recommendations.map((rec, i) => (
                      <li
                        key={i}
                        className="rounded-xl bg-teal-50/70 border border-teal-100 px-3 py-2 text-xs text-slate-800"
                      >
                        {translateApiTextVi(rec)}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </section>

            {/* Lịch sử 2 phía: Người gửi & Người nhận */}
            <section className="rounded-2xl border border-slate-200/80 bg-white p-3.5 space-y-2.5">
              <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => setHistoryTab('sender')}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded-lg text-xs font-bold transition ${
                    historyTab === 'sender'
                      ? 'bg-white text-slate-900 shadow-2xs'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <User className="w-3.5 h-3.5" />
                  Người gửi ({detail.sender_recent_transactions.length})
                </button>
                <button
                  type="button"
                  onClick={() => setHistoryTab('recipient')}
                  className={`flex items-center justify-center gap-1.5 py-1.5 rounded-lg text-xs font-bold transition ${
                    historyTab === 'recipient'
                      ? 'bg-white text-slate-900 shadow-2xs'
                      : 'text-slate-500 hover:text-slate-800'
                  }`}
                >
                  <Users className="w-3.5 h-3.5" />
                  Người nhận ({detail.recipient_recent_transactions.length})
                </button>
              </div>

              <div className="divide-y divide-slate-100 max-h-48 overflow-y-auto">
                {(historyTab === 'sender'
                  ? detail.sender_recent_transactions
                  : detail.recipient_recent_transactions
                ).length === 0 ? (
                  <p className="text-xs text-slate-400 text-center py-4">
                    Chưa có giao dịch gần đây ở phía này.
                  </p>
                ) : (
                  (historyTab === 'sender'
                    ? detail.sender_recent_transactions
                    : detail.recipient_recent_transactions
                  ).map((tx) => {
                    const isCurrent = tx.transaction_id === detail.transaction_id
                    const meta = TX_TYPE_META[tx.transaction_type] ?? TX_TYPE_META.PAYMENT
                    return (
                      <div
                        key={tx.transaction_id}
                        className={`flex items-center justify-between gap-2 py-2 px-2 rounded-lg text-xs ${
                          isCurrent ? 'bg-amber-50/80' : ''
                        }`}
                      >
                        <div className="min-w-0">
                          <p className="font-bold text-slate-800 truncate">
                            {historyTab === 'sender' ? `→ ${tx.recipient_id}` : `← ${tx.account_id}`}
                            {isCurrent && (
                              <span className="ml-1.5 text-[10px] text-amber-800 font-extrabold">
                                (GD đang xem)
                              </span>
                            )}
                          </p>
                          <p className="text-[10px] text-slate-400">
                            {meta.shortLabel} · {formatStepLabel(tx.step)}
                          </p>
                        </div>
                        <span className="font-extrabold text-slate-900 tabular-nums shrink-0">
                          {formatMoney(tx.amount)}
                        </span>
                      </div>
                    )
                  })
                )}
              </div>
            </section>

            {/* Form Quyết định của Chuyên viên (Append-only + Optimistic Lock) */}
            <form
              onSubmit={handleSubmitDecision}
              className="rounded-2xl border border-teal-200 bg-teal-50/40 p-4 space-y-3"
            >
              <div className="flex items-center justify-between gap-2">
                <h4 className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                  <FileCheck2 className="w-4 h-4 text-teal-700" />
                  Ghi nhận quyết định xử lý của Chuyên viên
                </h4>
                <span className="text-[10px] font-bold text-slate-500">v{detail.version}</span>
              </div>

              <div className="grid grid-cols-3 gap-2">
                {(['SUSPICIOUS', 'FALSE_ALARM', 'NEEDS_REVIEW'] as const).map((choice) => {
                  const ui = DECISION_UI[choice]
                  const active = decisionChoice === choice
                  return (
                    <button
                      key={choice}
                      type="button"
                      onClick={() => setDecisionChoice(choice)}
                      className={`py-2.5 px-2 rounded-xl text-xs font-bold border transition ${
                        active
                          ? ui.buttonActiveClass
                          : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                      }`}
                    >
                      {ui.shortLabel}
                    </button>
                  )
                })}
              </div>

              <div>
                <label htmlFor="decision-note" className="block text-[11px] font-bold text-slate-600 mb-1">
                  Ghi chú đối soát (tùy chọn)
                </label>
                <textarea
                  id="decision-note"
                  rows={2}
                  value={decisionNote}
                  onChange={(e) => setDecisionNote(e.target.value)}
                  placeholder="Ví dụ: Đã gọi điện xác minh khách hàng, khách hàng không thực hiện lệnh chuyển này..."
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-800 outline-none focus:border-teal-500 resize-none"
                />
              </div>

              {decisionFeedback && (
                <div
                  className={`rounded-xl p-2.5 text-xs flex items-start justify-between gap-2 ${
                    decisionFeedback.kind === 'success'
                      ? 'bg-emerald-50 border border-emerald-200 text-emerald-800'
                      : decisionFeedback.kind === 'conflict'
                        ? 'bg-amber-50 border border-amber-300 text-amber-900'
                        : 'bg-rose-50 border border-rose-200 text-rose-800'
                  }`}
                >
                  <span>{decisionFeedback.text}</span>
                  {decisionFeedback.kind === 'conflict' && (
                    <button
                      type="button"
                      onClick={() => openAlertDetail(detail.alert_id)}
                      className="shrink-0 font-extrabold underline"
                    >
                      Tải lại
                    </button>
                  )}
                </div>
              )}

              <button
                type="submit"
                disabled={submittingDecision}
                className="w-full flex items-center justify-center gap-1.5 rounded-xl bg-teal-600 py-2.5 px-4 text-xs font-bold text-white hover:bg-teal-700 disabled:opacity-60 transition"
              >
                {submittingDecision ? (
                  <>
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    Đang lưu vào nhật ký...
                  </>
                ) : (
                  <>
                    <Send className="w-3.5 h-3.5" />
                    Lưu quyết định ({DECISION_UI[decisionChoice]?.shortLabel})
                  </>
                )}
              </button>

              <p className="text-[10px] text-slate-500 flex items-start gap-1 leading-relaxed">
                <Info className="w-3 h-3 shrink-0 mt-0.5 text-slate-400" />
                Quyết định được ghi nối tiếp vào nhật ký kiểm toán (không ghi đè lịch sử cũ) và chỉ phục vụ hỗ trợ rà soát, không tự động khóa tài khoản khách hàng.
              </p>
            </form>

            {/* Lịch sử quyết định (Audit Trail — Append-only) */}
            <section className="rounded-2xl border border-slate-200/80 bg-white p-3.5 space-y-2.5">
              <h4 className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
                <History className="w-3.5 h-3.5 text-slate-500" />
                Nhật ký xử lý ({detail.decisions.length})
              </h4>
              {detail.decisions.length === 0 ? (
                <p className="text-xs text-slate-400">Chưa có chuyên viên nào ghi nhận quyết định.</p>
              ) : (
                <div className="space-y-2">
                  {detail.decisions.map((d) => {
                    const dui = DECISION_UI[d.decision] ?? DECISION_UI.NEEDS_REVIEW
                    return (
                      <div
                        key={d.decision_id}
                        className="rounded-xl bg-slate-50 border border-slate-100 p-2.5 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <span
                            className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${dui.badgeClass}`}
                          >
                            {dui.label}
                          </span>
                          <span className="text-[10px] text-slate-400 flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            {formatDateTimeVi(d.reviewed_at)}
                          </span>
                        </div>
                        <p className="text-[11px] font-semibold text-slate-700">
                          Người xử lý: {d.reviewed_by}
                        </p>
                        {d.note && <p className="text-[11px] text-slate-600 italic">“{d.note}”</p>}
                      </div>
                    )
                  })}
                </div>
              )}
            </section>

            {detail.limitations.length > 0 && (
              <div className="rounded-2xl bg-slate-50 p-3 space-y-1 text-[11px] text-slate-500">
                <p className="font-bold text-slate-600 flex items-center gap-1">
                  <CheckCircle2 className="w-3.5 h-3.5 text-slate-400" />
                  Lưu ý minh bạch AI
                </p>
                {detail.limitations.map((lim, i) => (
                  <p key={i}>• {translateApiTextVi(lim)}</p>
                ))}
              </div>
            )}
          </div>
        ) : null}
      </BottomSheet>
    </div>
  )
}
