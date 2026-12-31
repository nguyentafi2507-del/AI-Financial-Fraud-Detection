import { useEffect, useRef, useState } from 'react'
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  Loader2,
  Minus,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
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
import { SignalRadarChart } from './charts/SignalRadarChart'

interface EvaluateScreenProps {
  accountId: string
  profile: AccountProfileResponse | null
  initialPreset: 'normal' | 'suspicious' | null
  onPresetConsumed: () => void
  onEvaluationSuccess: (result: TransactionEvaluateResponse) => void
  onGoHistory: () => void
}

function makeTxId(): string {
  const rand = Math.random().toString(16).slice(2, 8)
  return `app-tx-${rand}`
}

export function EvaluateScreen({
  accountId,
  profile,
  initialPreset,
  onPresetConsumed,
  onEvaluationSuccess,
  onGoHistory,
}: EvaluateScreenProps) {
  const nextStep = (profile?.last_observed_step ?? 100) + 1
  const knownRecipients = profile?.top_recipients ?? []
  const defaultKnownRecipient = knownRecipients[0]?.recipient_id ?? 'M_DEMO_001'
  const medianAmt = Math.max(Math.round(profile?.median_amount || 500), 100)

  const [txId, setTxId] = useState<string>(makeTxId)
  const [txType, setTxType] = useState<TransactionType>('TRANSFER')
  const [recipientId, setRecipientId] = useState<string>(defaultKnownRecipient)
  const [amountStr, setAmountStr] = useState<string>(String(medianAmt))
  const [oldBalanceStr, setOldBalanceStr] = useState<string>('')
  const [step, setStep] = useState<number>(nextStep)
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
      const spike = Math.max(Math.round((profile?.max_amount || 5000) * 6), 550000)
      setAmountStr(String(spike))
      setOldBalanceStr(String(spike))
      setStep((profile?.last_observed_step ?? 100) + 1)
    } else {
      setTxType('CASH_OUT')
      setRecipientId(`C_RUT_${Math.floor(10000 + Math.random() * 89999)}`)
      const burst = Math.max(Math.round((profile?.max_amount || 5000) * 4), 250000)
      setAmountStr(String(burst))
      setOldBalanceStr(String(burst))
      setStep(profile?.last_observed_step ?? 100)
    }
  }

  useEffect(() => {
    setResult(null)
    setErrorMsg(null)
    if (initialPreset) {
      applyPreset(initialPreset)
      onPresetConsumed()
    } else {
      setRecipientId(defaultKnownRecipient)
      setAmountStr(String(medianAmt))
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
        setErrorMsg('Số dư trước giao dịch phải là số không âm hợp lệ.')
        return
      }
      parsedBalance = b
    }
    if (!recipientId.trim()) {
      setErrorMsg('Vui lòng nhập mã người nhận.')
      return
    }

    setSubmitting(true)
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
      setTimeout(() => {
        resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      }, 80)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Đánh giá giao dịch thất bại.')
    } finally {
      setSubmitting(false)
    }
  }

  const quickAmounts = [500, 10000, 100000, 250000]

  return (
    <div className="space-y-4 animate-fade-in">
      {/* Mẫu điền nhanh (chỉ điền form, vẫn gọi AI backend thật) */}
      <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
        <div className="flex items-center justify-between mb-2.5">
          <span className="inline-flex items-center gap-1.5 text-xs font-bold text-slate-700">
            <Sparkles className="w-3.5 h-3.5 text-teal-600" />
            Điền nhanh kịch bản mẫu
          </span>
          <span className="text-[11px] text-slate-400">Chạy AI thật qua API</span>
        </div>
        <div className="grid grid-cols-3 gap-2">
          <button
            type="button"
            onClick={() => applyPreset('normal')}
            className="rounded-xl border border-emerald-200 bg-emerald-50/70 px-2.5 py-2 text-xs font-semibold text-emerald-800 hover:bg-emerald-100/70 active:scale-[0.98] transition"
          >
            Bình thường
          </button>
          <button
            type="button"
            onClick={() => applyPreset('suspicious')}
            className="rounded-xl border border-rose-200 bg-rose-50/70 px-2.5 py-2 text-xs font-semibold text-rose-700 hover:bg-rose-100/70 active:scale-[0.98] transition"
          >
            Nghi ngờ lớn
          </button>
          <button
            type="button"
            onClick={() => applyPreset('cashout')}
            className="rounded-xl border border-amber-200 bg-amber-50/70 px-2.5 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100/70 active:scale-[0.98] transition"
          >
            Rút tiền gấp
          </button>
        </div>
      </section>

      {/* Form nhập giao dịch phong cách Mobile Banking */}
      <form
        onSubmit={handleSubmit}
        className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs space-y-4"
      >
        {/* Chọn loại giao dịch */}
        <div>
          <label className="block text-xs font-bold text-slate-600 mb-2">Loại giao dịch</label>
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
                      ? 'bg-slate-900 text-white border-slate-900 shadow-xs'
                      : 'bg-slate-50 text-slate-600 border-slate-200 hover:bg-slate-100'
                  }`}
                >
                  {TX_TYPE_META[t].shortLabel}
                </button>
              )
            })}
          </div>
        </div>

        {/* Ô nhập số tiền cỡ lớn */}
        <div className="rounded-2xl bg-slate-50/90 border border-slate-200/80 p-3.5">
          <div className="flex items-center justify-between">
            <label htmlFor="eval-amount" className="text-xs font-bold text-slate-600">
              Số tiền giao dịch (đơn vị giả lập)
            </label>
            {profile && profile.median_amount > 0 && (
              <span className="text-[11px] text-slate-400">
                Trung vị: {formatMoney(profile.median_amount)}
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
          <div className="mt-2.5 flex flex-wrap gap-1.5">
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

        {/* Số dư trước giao dịch (tùy chọn, dữ liệu trước giao dịch) */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <label htmlFor="eval-old-balance" className="text-xs font-bold text-slate-600">
              Số dư trước giao dịch (tùy chọn)
            </label>
            <button
              type="button"
              onClick={() => setOldBalanceStr(amountStr)}
              className="text-[11px] font-semibold text-teal-700 hover:underline"
            >
              Bằng số tiền (rút cạn)
            </button>
          </div>
          <input
            id="eval-old-balance"
            type="number"
            min="0"
            step="any"
            value={oldBalanceStr}
            onChange={(e) => setOldBalanceStr(e.target.value)}
            placeholder="Để trống nếu không cung cấp số dư"
            className="w-full rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 text-sm font-semibold text-slate-900 tabular-nums outline-none focus:border-teal-500 focus:bg-white transition placeholder:font-normal placeholder:text-slate-400"
          />
        </div>

        {/* Mã người nhận + chip chọn nhanh */}
        <div>
          <label htmlFor="eval-recipient" className="block text-xs font-bold text-slate-600 mb-1.5">
            Người nhận
          </label>
          <input
            id="eval-recipient"
            type="text"
            value={recipientId}
            onChange={(e) => setRecipientId(e.target.value)}
            placeholder="Ví dụ: M000096 hoặc C_LA_99999"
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
                Quen: {rec.recipient_id}
              </button>
            ))}
            <button
              type="button"
              onClick={() => setRecipientId(`C_LA_${Math.floor(10000 + Math.random() * 89999)}`)}
              className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium bg-rose-50 text-rose-700 border border-rose-200 hover:bg-rose-100 transition"
            >
              <UserPlus className="w-3 h-3" />
              Người nhận mới lạ
            </button>
          </div>
        </div>

        {/* Bước thời gian & Mã giao dịch */}
        <div className="grid grid-cols-2 gap-3">
          <div>
            <label htmlFor="eval-step" className="block text-xs font-bold text-slate-600 mb-1.5">
              Bước thời gian (giờ)
            </label>
            <div className="flex items-center rounded-2xl border border-slate-200 bg-slate-50/70 p-1">
              <button
                type="button"
                onClick={() => setStep((s) => Math.max(0, s - 1))}
                aria-label="Giảm 1 giờ"
                className="p-2 rounded-xl text-slate-600 hover:bg-white active:scale-95 transition"
              >
                <Minus className="w-4 h-4" />
              </button>
              <input
                id="eval-step"
                type="number"
                min={0}
                value={step}
                onChange={(e) => setStep(Math.max(0, Number(e.target.value) || 0))}
                className="w-full text-center bg-transparent text-sm font-bold text-slate-900 tabular-nums outline-none"
              />
              <button
                type="button"
                onClick={() => setStep((s) => s + 1)}
                aria-label="Tăng 1 giờ"
                className="p-2 rounded-xl text-slate-600 hover:bg-white active:scale-95 transition"
              >
                <Plus className="w-4 h-4" />
              </button>
            </div>
            <p className="text-[10px] text-slate-400 mt-1 truncate">{formatStepLabel(step)}</p>
          </div>

          <div>
            <label htmlFor="eval-txid" className="block text-xs font-bold text-slate-600 mb-1.5">
              Mã giao dịch
            </label>
            <div className="flex items-center gap-1 rounded-2xl border border-slate-200 bg-slate-50/70 px-2.5 py-1.5">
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
                className="p-1.5 rounded-lg text-slate-400 hover:text-teal-600 hover:bg-white transition"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>
            <p className="text-[10px] text-slate-400 mt-1">Tự động sinh mã duy nhất</p>
          </div>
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
          className="w-full flex items-center justify-center gap-2 rounded-2xl bg-slate-900 py-3.5 px-4 text-sm font-bold text-white shadow-lg shadow-slate-900/15 hover:bg-slate-800 disabled:opacity-60 active:scale-[0.99] transition"
        >
          {submitting ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Đang phân tích bằng XGBoost + GRU...
            </>
          ) : (
            <>
              <Zap className="w-4 h-4 text-teal-400" />
              Phân tích rủi ro ngay
            </>
          )}
        </button>
      </form>

      {/* Kết quả đánh giá từ Backend */}
      {result && (
        <div ref={resultRef} className="space-y-4 animate-slide-up">
          <RiskGauge
            riskScore={result.risk_score}
            riskLevel={result.risk_level}
            fraudScore={result.fraud_score}
            anomalyScore={result.anomaly_score}
            ruleScore={result.rule_score}
          />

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

          {result.insufficient_history && (
            <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-900">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span>
                Tài khoản chưa có đủ lịch sử trước thời điểm đánh giá; mức độ tin cậy của phân tích hành vi bị giới hạn.
              </span>
            </div>
          )}

          {/* Luật nghiệp vụ kích hoạt */}
          <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs">
            <h3 className="text-sm font-bold text-slate-900 mb-3">
              Tín hiệu luật nghiệp vụ ({result.signals.length})
            </h3>
            {result.signals.length === 0 ? (
              <div className="flex items-center gap-2 rounded-2xl bg-emerald-50 p-3 text-xs font-medium text-emerald-800">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
                Không có luật cảnh báo nào bị kích hoạt cho giao dịch này.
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
                      {(sig.observed_value !== null && sig.observed_value !== undefined) && (
                        <p className="text-[11px] font-mono text-slate-400 mt-1.5">
                          Quan sát: {String(sig.observed_value)}
                          {sig.baseline_value !== null && sig.baseline_value !== undefined
                            ? ` · Nền tham chiếu: ${String(sig.baseline_value)}`
                            : ''}
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </section>

          {/* Lý do & Khuyến nghị xử lý */}
          <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs space-y-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900 mb-2">Lý do đánh giá</h3>
              <ul className="space-y-1.5">
                {result.reasons.map((r, i) => (
                  <li key={i} className="flex items-start gap-2 text-xs text-slate-700 leading-relaxed">
                    <span className="w-1.5 h-1.5 rounded-full bg-teal-600 mt-1.5 shrink-0" />
                    <span>{translateApiTextVi(r)}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-3 border-t border-slate-100">
              <h3 className="text-sm font-bold text-slate-900 mb-2 flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-teal-600" />
                Khuyến nghị xử lý (Con người kiểm chứng)
              </h3>
              <ul className="space-y-2">
                {result.recommendations.map((rec, i) => (
                  <li
                    key={i}
                    className="rounded-xl bg-teal-50/60 border border-teal-100 px-3 py-2 text-xs text-slate-800 leading-relaxed"
                  >
                    {translateApiTextVi(rec)}
                  </li>
                ))}
              </ul>
            </div>

            <div className="pt-3 border-t border-slate-100">
              <div className="rounded-2xl bg-slate-50 p-3 space-y-1">
                <p className="text-[11px] font-bold text-slate-500 flex items-center gap-1">
                  <Info className="w-3.5 h-3.5" />
                  Giới hạn & lưu ý trách nhiệm
                </p>
                {result.limitations.map((lim, i) => (
                  <p key={i} className="text-[11px] text-slate-500 leading-relaxed">
                    • {translateApiTextVi(lim)}
                  </p>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2.5 pt-1">
              <button
                type="button"
                onClick={() => {
                  setResult(null)
                  setTxId(makeTxId())
                }}
                className="rounded-2xl border border-slate-200 bg-white py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 active:scale-[0.98] transition"
              >
                Kiểm tra GD khác
              </button>
              <button
                type="button"
                onClick={onGoHistory}
                className="rounded-2xl bg-teal-600 py-2.5 text-xs font-bold text-white hover:bg-teal-700 active:scale-[0.98] transition"
              >
                Xem trong Lịch sử
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  )
}
