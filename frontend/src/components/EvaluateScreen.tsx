import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Info,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserCheck,
  UserPlus,
  Zap,
} from 'lucide-react'
import { fraudApi } from '../lib/api'
import {
  formatMoney,
  formatStepLabel,
  RULE_LABELS_VI,
  SEVERITY_UI,
  TRANSACTION_TYPES,
  translateApiTextVi,
  TX_TYPE_META,
} from '../lib/vietnamese'
import type {
  AccountProfileResponse,
  TransactionEvaluateResponse,
  TransactionType,
} from '../types/api'
import { RiskGauge } from './RiskGauge'
import { ShapBars } from './ShapBars'
import { SignalRadarChart } from './charts/SignalRadarChart'

interface EvaluateScreenProps {
  accountId: string
  customerDisplayName: string
  profile: AccountProfileResponse | null
  initialPreset: 'normal' | 'suspicious' | null
  onPresetConsumed: () => void
  onOpenCustomerPicker: () => void
  onEvaluationSuccess: (result: TransactionEvaluateResponse) => void
  onOpenAlert: (alertId: string) => void
  onGoHistory: () => void
}

function makeTxId(): string {
  const rand = Math.random().toString(16).slice(2, 8)
  return `gd-${rand}`
}

export function EvaluateScreen({
  accountId,
  customerDisplayName,
  profile,
  initialPreset,
  onPresetConsumed,
  onOpenCustomerPicker,
  onEvaluationSuccess,
  onOpenAlert,
  onGoHistory,
}: EvaluateScreenProps) {
  const nextStep = (profile?.last_observed_step ?? 100) + 1
  const knownRecipients = profile?.top_recipients ?? []
  const defaultKnownRecipient = knownRecipients[0]?.recipient_id ?? 'M_SHOP_001'
  const medianAmt = Math.max(Math.round(profile?.median_amount || 50000), 1000)

  const [txId, setTxId] = useState<string>(makeTxId)
  const [txType, setTxType] = useState<TransactionType>('TRANSFER')
  const [recipientId, setRecipientId] = useState<string>(defaultKnownRecipient)
  const [amountStr, setAmountStr] = useState<string>(String(medianAmt))
  const [oldBalanceStr, setOldBalanceStr] = useState<string>('')
  const [step, setStep] = useState<number>(nextStep)
  const [showAdvanced, setShowAdvanced] = useState(false)
  const [showTechnical, setShowTechnical] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [result, setResult] = useState<TransactionEvaluateResponse | null>(null)

  const resultRef = useRef<HTMLDivElement | null>(null)

  const applyPreset = (kind: 'normal' | 'suspicious' | 'cashout') => {
    setTxId(makeTxId())
    setErrorMsg(null)
    if (kind === 'normal') {
      setTxType('PAYMENT')
      setRecipientId(defaultKnownRecipient)
      setAmountStr(String(medianAmt))
      setOldBalanceStr(String(medianAmt * 10))
      setStep((profile?.last_observed_step ?? 100) + 2)
    } else if (kind === 'suspicious') {
      setTxType('TRANSFER')
      setRecipientId(`C_LA_${Math.floor(10000 + Math.random() * 89999)}`)
      const spike = Math.max(Math.round((profile?.max_amount || 50000) * 6), 550000)
      setAmountStr(String(spike))
      setOldBalanceStr(String(spike))
      setStep((profile?.last_observed_step ?? 100) + 1)
    } else {
      setTxType('CASH_OUT')
      setRecipientId(`C_RUT_${Math.floor(10000 + Math.random() * 89999)}`)
      const burst = Math.max(Math.round((profile?.max_amount || 50000) * 4), 250000)
      setAmountStr(String(burst))
      setOldBalanceStr(String(burst))
      setStep(profile?.last_observed_step ?? 100)
    }
  }

  useEffect(() => {
    setResult(null)
    setErrorMsg(null)
    setShowTechnical(false)
    if (initialPreset) {
      applyPreset(initialPreset)
      onPresetConsumed()
    } else {
      setRecipientId(defaultKnownRecipient)
      setAmountStr(String(medianAmt))
      setOldBalanceStr('')
      setStep(nextStep)
      setTxId(makeTxId())
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [accountId, initialPreset])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg(null)

    const parsedAmount = Number(amountStr)
    if (!Number.isFinite(parsedAmount) || parsedAmount < 0) {
      setErrorMsg('Số tiền phải là số không âm hợp lệ.')
      return
    }
    const trimmedBal = oldBalanceStr.trim()
    let parsedBalance: number | undefined = undefined
    if (trimmedBal !== '') {
      const b = Number(trimmedBal)
      if (!Number.isFinite(b) || b < 0) {
        setErrorMsg('Số dư hiện có phải là số không âm hợp lệ.')
        return
      }
      parsedBalance = b
    }
    if (!recipientId.trim()) {
      setErrorMsg('Vui lòng nhập mã tài khoản người nhận.')
      return
    }

    setSubmitting(true)
    setShowTechnical(false)
    try {
      const res = await fraudApi.evaluateTransaction({
        transaction_id: txId.trim() || makeTxId(),
        account_id: accountId,
        recipient_id: recipientId.trim(),
        step: Math.max(0, Math.floor(step)),
        transaction_type: txType,
        amount: parsedAmount,
        ...(parsedBalance !== undefined ? { old_balance_org: parsedBalance } : {}),
      })
      setResult(res)
      onEvaluationSuccess(res)
      setTxId(makeTxId())
      setStep((prev) => prev + 1)
      setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 80)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể chấm điểm giao dịch lúc này.')
    } finally {
      setSubmitting(false)
    }
  }

  const quickAmounts = [5000, 50000, 250000, 600000]

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Thẻ chọn khách hàng mẫu đang giả lập kiểm tra */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-3.5 shadow-2xs flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-9 h-9 rounded-2xl bg-teal-50 text-teal-700 flex items-center justify-center shrink-0">
            <UserCheck className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <p className="text-[11px] font-semibold text-slate-400">Khách hàng đang chấm điểm</p>
            <p className="text-xs font-extrabold text-slate-900 truncate">
              {customerDisplayName}{' '}
              <span className="font-mono font-normal text-slate-500">({accountId})</span>
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onOpenCustomerPicker}
          className="shrink-0 rounded-xl border border-teal-200 bg-teal-50 px-3 py-1.5 text-xs font-bold text-teal-800 hover:bg-teal-100 transition"
        >
          Đổi KH mẫu
        </button>
      </section>

      {/* Chọn nhanh kịch bản kiểm thử */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs">
        <div className="flex items-center justify-between mb-2.5">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700">
            <Sparkles className="w-3.5 h-3.5 text-teal-600" />
            Kịch bản kiểm thử nhanh cho Chuyên viên
          </span>
          <span className="text-[11px] text-slate-400">Tự điền thông số mẫu</span>
        </div>
        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            onClick={() => applyPreset('normal')}
            className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-2 py-2.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-100/70 active:scale-[0.98] transition"
          >
            GD Quen thuộc
          </button>
          <button
            type="button"
            onClick={() => applyPreset('suspicious')}
            className="rounded-xl border border-rose-200 bg-rose-50/70 px-2 py-2.5 text-xs font-semibold text-rose-700 hover:bg-rose-100/70 active:scale-[0.98] transition"
          >
            Chuyển lạ lớn
          </button>
          <button
            type="button"
            onClick={() => applyPreset('cashout')}
            className="rounded-xl border border-amber-200 bg-amber-50/70 px-2 py-2.5 text-xs font-semibold text-amber-800 hover:bg-amber-100/70 active:scale-[0.98] transition"
          >
            Rút cạn số dư
          </button>
        </div>
      </section>

      {/* Form 3 bước gọn gàng */}
      <form
        onSubmit={handleSubmit}
        className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-4"
      >
        <div>
          <label className="block text-xs font-bold text-slate-600 mb-2">1. Loại giao dịch</label>
          <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            {TRANSACTION_TYPES.map((t) => {
              const active = txType === t
              return (
                <button
                  key={t}
                  type="button"
                  onClick={() => setTxType(t)}
                  className={`shrink-0 px-3.5 py-2 rounded-2xl text-xs font-bold border transition active:scale-95 ${
                    active
                      ? 'bg-teal-600 text-white border-teal-600 shadow-xs'
                      : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {TX_TYPE_META[t].shortLabel}
                </button>
              )
            })}
          </div>
        </div>

        <div className="rounded-2xl bg-slate-50/90 border border-slate-200/80 p-3.5 space-y-3">
          <div>
            <div className="flex items-center justify-between">
              <label htmlFor="eval-amount" className="text-xs font-bold text-slate-600">
                2. Số tiền giao dịch
              </label>
              {profile && profile.median_amount > 0 && (
                <span className="text-[11px] text-slate-400">
                  Mức trung vị KH: {formatMoney(profile.median_amount)}
                </span>
              )}
            </div>
            <input
              id="eval-amount"
              type="number"
              min="0"
              step="any"
              value={amountStr}
              onChange={(e) => setAmountStr(e.target.value)}
              placeholder="0"
              className="mt-1.5 w-full bg-transparent text-3xl font-extrabold text-slate-900 tabular-nums outline-none placeholder:text-slate-300"
            />
            <div className="mt-2 flex flex-wrap gap-1.5">
              {quickAmounts.map((amt) => (
                <button
                  key={amt}
                  type="button"
                  onClick={() => setAmountStr(String(amt))}
                  className="rounded-full bg-white border border-slate-200 px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:border-teal-400 hover:text-teal-700 active:scale-95 transition tabular-nums"
                >
                  {formatMoney(amt)}
                </button>
              ))}
            </div>
          </div>

          <div className="pt-2.5 border-t border-slate-200/70">
            <div className="flex items-center justify-between mb-1">
              <label htmlFor="eval-old-balance" className="text-[11px] font-semibold text-slate-600">
                Số dư trước giao dịch của KH (tùy chọn)
              </label>
              <button
                type="button"
                onClick={() => setOldBalanceStr(amountStr)}
                className="text-[11px] font-semibold text-teal-700 hover:underline"
              >
                Giả lập rút hết số dư
              </button>
            </div>
            <input
              id="eval-old-balance"
              type="number"
              min="0"
              step="any"
              value={oldBalanceStr}
              onChange={(e) => setOldBalanceStr(e.target.value)}
              placeholder="Bỏ trống nếu chưa có thông tin số dư"
              className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-semibold text-slate-900 tabular-nums outline-none focus:border-teal-500 transition placeholder:font-normal placeholder:text-slate-400"
            />
          </div>
        </div>

        <div>
          <label htmlFor="eval-recipient" className="block text-xs font-bold text-slate-600 mb-1.5">
            3. Tài khoản người nhận
          </label>
          <input
            id="eval-recipient"
            type="text"
            value={recipientId}
            onChange={(e) => setRecipientId(e.target.value)}
            placeholder="Nhập mã tài khoản đích"
            className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm font-semibold text-slate-900 outline-none focus:border-teal-500 focus:bg-white transition"
          />
          <div className="mt-2 flex flex-wrap gap-1.5">
            {knownRecipients.slice(0, 3).map((rec) => (
              <button
                key={rec.recipient_id}
                type="button"
                onClick={() => setRecipientId(rec.recipient_id)}
                className={`rounded-full px-2.5 py-1 text-[11px] font-medium border transition ${
                  recipientId === rec.recipient_id
                    ? 'bg-teal-50 text-teal-800 border-teal-300'
                    : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                }`}
              >
                Người quen: {rec.recipient_id}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setRecipientId(`C_LA_${Math.floor(10000 + Math.random() * 89999)}`)}
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 transition"
            >
              <UserPlus className="w-3 h-3" />
              Người nhận lạ
            </button>
          </div>
        </div>

        <div className="pt-1">
          <button
            type="button"
            onClick={() => setShowAdvanced((v) => !v)}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-700"
          >
            <SlidersHorizontal className="w-3.5 h-3.5" />
            Tùy chọn nâng cao (mốc giờ & mã giao dịch)
            {showAdvanced ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
          </button>

          {showAdvanced && (
            <div className="mt-3 grid grid-cols-2 gap-3 rounded-2xl bg-slate-50 p-3 border border-slate-100">
              <div>
                <label htmlFor="eval-step" className="block text-[11px] font-bold text-slate-600 mb-1">
                  Thời điểm (Step)
                </label>
                <div className="flex items-center rounded-xl border border-slate-200 bg-white p-0.5">
                  <button
                    type="button"
                    onClick={() => setStep((s) => Math.max(0, s - 1))}
                    aria-label="Giảm 1 giờ"
                    className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
                  >
                    <Minus className="w-3.5 h-3.5" />
                  </button>
                  <input
                    id="eval-step"
                    type="number"
                    min={0}
                    value={step}
                    onChange={(e) => setStep(Math.max(0, Number(e.target.value) || 0))}
                    className="w-full text-center bg-transparent text-xs font-bold text-slate-900 tabular-nums outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setStep((s) => s + 1)}
                    aria-label="Tăng 1 giờ"
                    className="p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
                  >
                    <Plus className="w-3.5 h-3.5" />
                  </button>
                </div>
                <p className="text-[10px] text-slate-400 mt-1 truncate">{formatStepLabel(step)}</p>
              </div>

              <div>
                <label htmlFor="eval-txid" className="block text-[11px] font-bold text-slate-600 mb-1">
                  Mã giao dịch (Idempotency)
                </label>
                <div className="flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2 py-1">
                  <input
                    id="eval-txid"
                    type="text"
                    value={txId}
                    onChange={(e) => setTxId(e.target.value)}
                    className="w-full min-w-0 bg-transparent text-xs font-mono font-semibold text-slate-800 outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setTxId(makeTxId())}
                    aria-label="Tạo mã mới"
                    className="p-1 rounded-lg text-slate-400 hover:text-teal-600"
                  >
                    <RefreshCw className="w-3.5 h-3.5" />
                  </button>
                </div>
                <p className="text-[10px] text-slate-400 mt-1">Gửi trùng mã sẽ trả lại kết quả cũ</p>
              </div>
            </div>
          )}
        </div>

        {errorMsg && (
          <div className="flex items-start gap-2.5 rounded-2xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full flex items-center justify-center gap-2 rounded-2xl bg-teal-600 py-3.5 px-4 text-sm font-bold text-white shadow-lg shadow-teal-600/20 hover:bg-teal-700 disabled:opacity-60 active:scale-[0.99] transition"
        >
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Đang chạy XGBoost + GRU + TreeSHAP...
            </>
          ) : (
            <>
              <Zap className="w-4 h-4 text-emerald-200" />
              Chấm điểm rủi ro ngay
            </>
          )}
        </button>
      </form>

      {/* Kết quả chấm điểm + SHAP + liên kết trực tiếp sang Hàng đợi cảnh báo */}
      {result && (
        <div ref={resultRef} className="space-y-4 animate-slide-up">
          {result.alert_id && (
            <button
              type="button"
              onClick={() => onOpenAlert(result.alert_id!)}
              className="w-full flex items-center justify-between gap-3 rounded-3xl bg-rose-600 text-white px-4 py-3.5 shadow-md shadow-rose-600/20 hover:bg-rose-700 transition text-left"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <ShieldAlert className="w-5 h-5 shrink-0" />
                <div className="min-w-0">
                  <p className="text-xs font-extrabold">
                    Giao dịch đã tự động tạo hồ sơ trong Hàng đợi cảnh báo
                  </p>
                  <p className="text-[11px] text-rose-100 truncate">
                    Nhấn để mở hồ sơ, xem lịch sử 2 phía và ghi nhận quyết định xử lý
                  </p>
                </div>
              </div>
              <ArrowRight className="w-4 h-4 shrink-0" />
            </button>
          )}

          <RiskGauge
            riskScore={result.risk_score}
            riskLevel={result.risk_level}
            fraudScore={result.fraud_score}
            anomalyScore={result.anomaly_score}
            ruleScore={result.rule_score}
          />

          <ShapBars contributions={result.feature_contributions} />

          <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-teal-600" />
                Đề xuất thao tác cho Chuyên viên
              </h3>
              <ul className="space-y-2">
                {result.recommendations.map((rec, i) => (
                  <li
                    key={i}
                    className="rounded-2xl bg-teal-50/70 border border-teal-100 px-3.5 py-2.5 text-xs text-slate-800 leading-relaxed"
                  >
                    {translateApiTextVi(rec)}
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-3 border-t border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 mb-2">Lý do tổng hợp</h3>
              <ul className="space-y-1.5">
                {result.reasons.map((r, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs text-slate-700 leading-relaxed">
                    <span className="w-1.5 h-1.5 rounded-full bg-teal-600 mt-1.5 shrink-0" />
                    <span>{translateApiTextVi(r)}</span>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          {result.insufficient_history && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span>
                Tài khoản khách hàng có ít lịch sử giao dịch (Cold-start); nên đối chiếu thêm chứng từ trước khi kết luận.
              </span>
            </div>
          )}

          <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Dấu hiệu luật hành vi ({result.signals.length})
            </h3>
            {result.signals.length === 0 ? (
              <div className="flex items-center gap-2 rounded-2xl bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                Không kích hoạt luật cảnh báo hành vi nào.
              </div>
            ) : (
              <div className="space-y-2.5">
                {result.signals.map((sig, idx) => {
                  const sev = SEVERITY_UI[sig.severity] ?? SEVERITY_UI.LOW
                  return (
                    <div
                      key={`${sig.rule_id}-${idx}`}
                      className="rounded-2xl border border-slate-100 bg-slate-50/70 p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-bold text-slate-900">
                          {RULE_LABELS_VI[sig.rule_id] ?? sig.rule_id}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold shrink-0 ${sev.className}`}
                        >
                          {sev.label}
                        </span>
                      </div>
                      <p className="text-xs text-slate-600 mt-1 leading-relaxed">
                        {translateApiTextVi(sig.description)}
                      </p>
                    </div>
                  )
                })}
              </div>
            )}
          </section>

          <SignalRadarChart
            fraudScore={result.fraud_score}
            anomalyScore={result.anomaly_score}
            ruleScore={result.rule_score}
            riskScore={result.risk_score}
            riskLevel={result.risk_level}
            amountToMedianRatio={
              (Number(amountStr) || 0) / Math.max(profile?.median_amount || 1, 1)
            }
          />

          <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-3">
            <div className="space-y-1">
              <p className="text-xs font-bold text-slate-600 flex items-center gap-1.5">
                <Info className="w-3.5 h-3.5 text-slate-400" />
                Lưu ý giới hạn mô hình
              </p>
              {result.limitations.map((lim, i) => (
                <p key={i} className="text-[11px] text-slate-500 leading-relaxed">
                  • {translateApiTextVi(lim)}
                </p>
              ))}
            </div>

            <div className="pt-2 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setShowTechnical((v) => !v)}
                className="text-xs font-semibold text-slate-500 hover:text-teal-700 inline-flex items-center gap-1"
              >
                {showTechnical ? 'Ẩn thông số kỹ thuật AI' : 'Xem thông số kỹ thuật AI'}
                {showTechnical ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>
              {showTechnical && (
                <div className="mt-2 rounded-2xl bg-slate-900 text-teal-200 p-3 text-[11px] font-mono space-y-1">
                  <p>model_version: {result.model_version}</p>
                  <p>xgboost_fraud_score: {result.fraud_score.toFixed(4)}</p>
                  <p>gru_anomaly_score: {result.anomaly_score.toFixed(4)}</p>
                  <p>rule_engine_score: {result.rule_score.toFixed(4)}</p>
                  <p>hybrid_risk_score: {result.risk_score.toFixed(4)} ({result.risk_level})</p>
                </div>
              )}
            </div>

            <button
              type="button"
              onClick={onGoHistory}
              className="w-full rounded-2xl border border-slate-200 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 transition"
            >
              Xem trong Lịch sử chấm điểm
            </button>
          </section>
        </div>
      )}
    </div>
  )
}
