import { useState } from 'react'
import {
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  Code2,
  Info,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import {
  formatDateTimeVi,
  formatPercent,
  RISK_LEVEL_UI,
  RULE_LABELS_VI,
  SEVERITY_UI,
  translateApiTextVi,
} from '../lib/vietnamese'
import type { AssessmentHistoryItem, RiskLevel } from '../types/api'
import { BottomSheet } from './BottomSheet'
import { RiskGauge } from './RiskGauge'
import { ShapBars } from './ShapBars'
import { RiskTrendChart } from './charts/RiskTrendChart'

interface HistoryScreenProps {
  accountId: string
  customerDisplayName: string
  assessments: AssessmentHistoryItem[]
  loading: boolean
  onOpenCustomerPicker: () => void
  onOpenAlert: (alertId: string) => void
  onGoEvaluate: () => void
}

export function HistoryScreen({
  accountId,
  customerDisplayName,
  assessments,
  loading,
  onOpenCustomerPicker,
  onOpenAlert,
  onGoEvaluate,
}: HistoryScreenProps) {
  const [filter, setFilter] = useState<'ALL' | RiskLevel>('ALL')
  const [selected, setSelected] = useState<AssessmentHistoryItem | null>(null)
  const [showRawJson, setShowRawJson] = useState(false)

  if (loading && assessments.length === 0) {
    return (
      <div className="space-y-3 animate-pulse">
        <div className="h-24 rounded-3xl bg-slate-200" />
        <div className="h-24 rounded-3xl bg-slate-200" />
      </div>
    )
  }

  const counts = {
    ALL: assessments.length,
    HIGH_RISK: assessments.filter((a) => a.risk_level === 'HIGH_RISK').length,
    UNUSUAL: assessments.filter((a) => a.risk_level === 'UNUSUAL').length,
    NORMAL: assessments.filter((a) => a.risk_level === 'NORMAL').length,
  }

  const filtered =
    filter === 'ALL' ? assessments : assessments.filter((a) => a.risk_level === filter)

  const filters: Array<{ key: 'ALL' | RiskLevel; label: string }> = [
    { key: 'ALL', label: `Tất cả (${counts.ALL})` },
    { key: 'HIGH_RISK', label: `Rủi ro cao (${counts.HIGH_RISK})` },
    { key: 'UNUSUAL', label: `Cần chú ý (${counts.UNUSUAL})` },
    { key: 'NORMAL', label: `An toàn (${counts.NORMAL})` },
  ]

  return (
    <div className="space-y-4 animate-fade-in">
      <section className="rounded-3xl bg-white border border-slate-200/80 p-3.5 shadow-2xs flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="text-[11px] font-semibold text-slate-400">Lịch sử chấm điểm của khách hàng</p>
          <p className="text-xs font-extrabold text-slate-900 truncate">
            {customerDisplayName}{' '}
            <span className="font-mono font-normal text-slate-500">({accountId})</span>
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenCustomerPicker}
          className="shrink-0 rounded-xl border border-teal-200 bg-teal-50 px-3 py-1.5 text-xs font-bold text-teal-800 hover:bg-teal-100 transition"
        >
          Đổi KH mẫu
        </button>
      </section>

      {assessments.length > 0 && <RiskTrendChart assessments={assessments} height={195} />}

      {/* Bộ lọc mức độ an toàn */}
      <div className="flex gap-1.5 overflow-x-auto pb-1 no-scrollbar">
        {filters.map((f) => (
          <button
            key={f.key}
            type="button"
            onClick={() => setFilter(f.key)}
            className={`shrink-0 px-3.5 py-2 rounded-full text-xs font-bold border transition ${
              filter === f.key
                ? 'bg-teal-600 text-white border-teal-600'
                : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-3xl bg-white border border-slate-200/70 p-8 text-center shadow-2xs">
          <div className="w-12 h-12 rounded-2xl bg-teal-50 text-teal-600 flex items-center justify-center mx-auto">
            <ShieldCheck className="w-6 h-6" />
          </div>
          <p className="text-sm font-bold text-slate-800 mt-3">
            {assessments.length === 0
              ? 'Chưa có lượt kiểm tra nào'
              : 'Không có cảnh báo nào ở mục này'}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            {assessments.length === 0
              ? 'Mọi lần kiểm tra độ an toàn giao dịch sẽ được lưu lại đầy đủ tại đây để bạn theo dõi.'
              : 'Chọn mục khác ở phía trên để xem lại các lượt kiểm tra trước.'}
          </p>
          {assessments.length === 0 && (
            <button
              type="button"
              onClick={onGoEvaluate}
              className="mt-4 rounded-2xl bg-teal-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-teal-700 active:scale-95 transition"
            >
              Kiểm tra giao dịch đầu tiên
            </button>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((item) => {
            const ui = RISK_LEVEL_UI[item.risk_level] ?? RISK_LEVEL_UI.NORMAL
            const Icon =
              item.risk_level === 'HIGH_RISK'
                ? ShieldAlert
                : item.risk_level === 'UNUSUAL'
                  ? AlertTriangle
                  : CheckCircle2

            return (
              <button
                key={item.assessment_id}
                type="button"
                onClick={() => {
                  setSelected(item)
                  setShowRawJson(false)
                }}
                className="w-full text-left rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs hover:border-teal-300 active:scale-[0.99] transition"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-bold border ${ui.pillClass}`}
                    >
                      <Icon className="w-3 h-3" />
                      {ui.label}
                    </span>
                    <p className="text-sm font-bold text-slate-900 mt-2 truncate">
                      Giao dịch {item.transaction_id}
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      {formatDateTimeVi(item.created_at)} · {item.signals.length} dấu hiệu ghi nhận
                    </p>
                  </div>

                  <div className="text-right shrink-0 flex items-center gap-1">
                    <div>
                      <p className={`text-xl font-extrabold tabular-nums ${ui.textColor}`}>
                        {formatPercent(item.risk_score)}
                      </p>
                      <p className="text-[10px] text-slate-400">Rủi ro</p>
                    </div>
                    <ChevronRight className="w-4 h-4 text-slate-300" />
                  </div>
                </div>

                <div className="mt-3 pt-2.5 border-t border-slate-100 grid grid-cols-3 gap-2 text-[11px]">
                  <div className="rounded-xl bg-slate-50 px-2.5 py-1.5">
                    <span className="text-slate-500">Mẫu rủi ro</span>
                    <p className="font-bold text-slate-800 tabular-nums">
                      {formatPercent(item.fraud_score)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 px-2.5 py-1.5">
                    <span className="text-slate-500">Khác thói quen</span>
                    <p className="font-bold text-slate-800 tabular-nums">
                      {formatPercent(item.anomaly_score)}
                    </p>
                  </div>
                  <div className="rounded-xl bg-slate-50 px-2.5 py-1.5">
                    <span className="text-slate-500">Cảnh báo</span>
                    <p className="font-bold text-slate-800 tabular-nums">
                      {formatPercent(item.rule_score)}
                    </p>
                  </div>
                </div>
              </button>
            )
          })}
        </div>
      )}

      {/* Bottom Sheet chi tiết 1 lượt kiểm tra */}
      <BottomSheet
        open={Boolean(selected)}
        title={selected ? `Chi tiết · ${selected.transaction_id}` : ''}
        subtitle={selected ? formatDateTimeVi(selected.created_at) : undefined}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div className="space-y-4">
            <RiskGauge
              riskScore={selected.risk_score}
              riskLevel={selected.risk_level}
              fraudScore={selected.fraud_score}
              anomalyScore={selected.anomaly_score}
              ruleScore={selected.rule_score}
            />

            {selected.alert_id && (
              <button
                type="button"
                onClick={() => {
                  const aid = selected.alert_id!
                  setSelected(null)
                  onOpenAlert(aid)
                }}
                className="w-full rounded-2xl bg-rose-600 py-2.5 px-4 text-xs font-bold text-white hover:bg-rose-700 transition"
              >
                Mở hồ sơ trong Hàng đợi cảnh báo →
              </button>
            )}

            <ShapBars contributions={selected.feature_contributions ?? []} />

            {selected.recommendations.length > 0 && (
              <div>
                <h4 className="text-xs font-bold text-slate-700 mb-2">Lời khuyên dành cho bạn</h4>
                <div className="space-y-1.5">
                  {selected.recommendations.map((rec, i) => (
                    <p
                      key={i}
                      className="rounded-xl bg-teal-50/70 border border-teal-100 px-3 py-2 text-xs text-slate-800"
                    >
                      {translateApiTextVi(rec)}
                    </p>
                  ))}
                </div>
              </div>
            )}

            <div>
              <h4 className="text-xs font-bold text-slate-700 mb-2">
                Dấu hiệu đã ghi nhận ({selected.signals.length})
              </h4>
              {selected.signals.length === 0 ? (
                <p className="text-xs text-slate-500">Không có dấu hiệu bất thường nào.</p>
              ) : (
                <div className="space-y-2">
                  {selected.signals.map((sig, i) => {
                    const sev = SEVERITY_UI[sig.severity] ?? SEVERITY_UI.LOW
                    return (
                      <div key={i} className="rounded-2xl bg-slate-50 p-3 border border-slate-100">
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
                        <p className="text-xs text-slate-600 mt-1">
                          {translateApiTextVi(sig.description)}
                        </p>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            {selected.limitations.length > 0 && (
              <div className="rounded-2xl bg-slate-50 p-3 space-y-1">
                <p className="text-[11px] font-bold text-slate-500 flex items-center gap-1">
                  <Info className="w-3.5 h-3.5" />
                  Lưu ý sử dụng
                </p>
                {selected.limitations.map((lim, i) => (
                  <p key={i} className="text-[11px] text-slate-500">
                    • {translateApiTextVi(lim)}
                  </p>
                ))}
              </div>
            )}

            <button
              type="button"
              onClick={() => setShowRawJson((v) => !v)}
              className="w-full flex items-center justify-center gap-1.5 rounded-2xl border border-slate-200 py-2.5 text-xs font-semibold text-slate-500 hover:bg-slate-50 transition"
            >
              <Code2 className="w-4 h-4" />
              {showRawJson ? 'Ẩn thông số kỹ thuật' : 'Xem thông số kỹ thuật (JSON)'}
            </button>

            {showRawJson && (
              <pre className="rounded-2xl bg-slate-900 text-teal-200 p-3.5 text-[11px] overflow-x-auto leading-relaxed">
                {JSON.stringify(selected, null, 2)}
              </pre>
            )}
          </div>
        )}
      </BottomSheet>
    </div>
  )
}
