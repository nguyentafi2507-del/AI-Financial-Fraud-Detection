import type { RiskLevel, TransactionType } from '../types/api'

export const TRANSACTION_TYPES: TransactionType[] = [
  'TRANSFER',
  'PAYMENT',
  'CASH_OUT',
  'CASH_IN',
  'DEBIT',
]

export const TX_TYPE_META: Record<
  TransactionType,
  {
    shortLabel: string
    fullLabel: string
    badgeClass: string
    barColor: string
    sign: '+' | '-'
  }
> = {
  TRANSFER: {
    shortLabel: 'Chuyển khoản',
    fullLabel: 'Chuyển khoản (TRANSFER)',
    badgeClass: 'bg-sky-50 text-sky-700 border-sky-200/80',
    barColor: '#0284C7',
    sign: '-',
  },
  PAYMENT: {
    shortLabel: 'Thanh toán',
    fullLabel: 'Thanh toán (PAYMENT)',
    badgeClass: 'bg-indigo-50 text-indigo-700 border-indigo-200/80',
    barColor: '#4F46E5',
    sign: '-',
  },
  CASH_OUT: {
    shortLabel: 'Rút tiền',
    fullLabel: 'Rút tiền mặt (CASH_OUT)',
    badgeClass: 'bg-amber-50 text-amber-700 border-amber-200/80',
    barColor: '#D97706',
    sign: '-',
  },
  CASH_IN: {
    shortLabel: 'Nạp tiền',
    fullLabel: 'Nạp tiền (CASH_IN)',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200/80',
    barColor: '#059669',
    sign: '+',
  },
  DEBIT: {
    shortLabel: 'Ghi nợ',
    fullLabel: 'Ghi nợ (DEBIT)',
    badgeClass: 'bg-slate-100 text-slate-700 border-slate-200',
    barColor: '#64748B',
    sign: '-',
  },
}

export const RISK_LEVEL_UI: Record<
  RiskLevel,
  {
    label: string
    shortLabel: string
    subtitle: string
    pillClass: string
    surfaceClass: string
    strokeColor: string
    textColor: string
  }
> = {
  NORMAL: {
    label: 'Bình thường',
    shortLabel: 'An toàn',
    subtitle: 'Phù hợp với thói quen lịch sử của tài khoản',
    pillClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    surfaceClass: 'from-emerald-50/90 to-teal-50/40 border-emerald-200/80',
    strokeColor: '#059669',
    textColor: 'text-emerald-700',
  },
  UNUSUAL: {
    label: 'Bất thường',
    shortLabel: 'Cần chú ý',
    subtitle: 'Có dấu hiệu khác lạ so với hành vi thường ngày',
    pillClass: 'bg-amber-50 text-amber-800 border-amber-200',
    surfaceClass: 'from-amber-50/90 to-orange-50/40 border-amber-200/80',
    strokeColor: '#D97706',
    textColor: 'text-amber-700',
  },
  HIGH_RISK: {
    label: 'Rủi ro cao',
    shortLabel: 'Cảnh báo',
    subtitle: 'Cần tạm dừng để kiểm tra và xác minh thủ công',
    pillClass: 'bg-rose-50 text-rose-700 border-rose-200',
    surfaceClass: 'from-rose-50/90 to-red-50/40 border-rose-200/80',
    strokeColor: '#E11D48',
    textColor: 'text-rose-700',
  },
}

export const SEVERITY_UI: Record<string, { label: string; className: string }> = {
  HIGH: { label: 'Cao', className: 'bg-rose-100 text-rose-700' },
  MEDIUM: { label: 'Trung bình', className: 'bg-amber-100 text-amber-800' },
  LOW: { label: 'Thấp', className: 'bg-slate-100 text-slate-600' },
}

export const ALERT_STATUS_UI: Record<string, { label: string; badgeClass: string }> = {
  OPEN: {
    label: 'Cần xử lý',
    badgeClass: 'bg-rose-50 text-rose-700 border-rose-200',
  },
  IN_REVIEW: {
    label: 'Đang xem xét',
    badgeClass: 'bg-amber-50 text-amber-800 border-amber-200',
  },
  CLOSED: {
    label: 'Đã đóng',
    badgeClass: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  },
}

export const DECISION_UI: Record<
  string,
  { label: string; shortLabel: string; badgeClass: string; buttonActiveClass: string }
> = {
  SUSPICIOUS: {
    label: 'Đáng ngờ (Cần xác minh)',
    shortLabel: 'Đáng ngờ',
    badgeClass: 'bg-rose-100 text-rose-800 border-rose-200',
    buttonActiveClass: 'bg-rose-600 text-white border-rose-600 shadow-xs',
  },
  FALSE_ALARM: {
    label: 'Báo nhầm (Giao dịch bình thường)',
    shortLabel: 'Báo nhầm',
    badgeClass: 'bg-emerald-100 text-emerald-800 border-emerald-200',
    buttonActiveClass: 'bg-emerald-600 text-white border-emerald-600 shadow-xs',
  },
  NEEDS_REVIEW: {
    label: 'Cần xem thêm / Chờ đối soát',
    shortLabel: 'Cần xem thêm',
    badgeClass: 'bg-amber-100 text-amber-900 border-amber-200',
    buttonActiveClass: 'bg-amber-500 text-white border-amber-500 shadow-xs',
  },
}

export const RULE_LABELS_VI: Record<string, string> = {
  AMOUNT_ABOVE_ACCOUNT_BASELINE: 'Số tiền cao hơn hẳn thường ngày',
  NEW_RECIPIENT: 'Chuyển cho người nhận mới',
  HIGH_TRANSACTION_FREQUENCY: 'Giao dịch nhiều lần liên tiếp',
  SHORT_INTERVAL_REPEATED_TRANSFERS: 'Chuyển hoặc rút tiền gấp liên tục',
  UNUSUAL_TRANSACTION_TYPE: 'Loại giao dịch ít khi sử dụng',
  LARGE_OUTBOUND_TRANSFER: 'Giao dịch giá trị rất lớn',
  ACCOUNT_BALANCE_DEPLETION: 'Chuyển gần như toàn bộ số dư',
  RECIPIENT_HIGH_INBOUND_VELOCITY: 'Tài khoản nhận có nhiều giao dịch bất thường',
  INSUFFICIENT_HISTORY: 'Tài khoản mới mở',
}

const EXACT_VI: Record<string, string> = {
  'Recipient has not appeared in the available account history.':
    'Người nhận này chưa từng xuất hiện trong lịch sử giao dịch của tài khoản.',
  'No elevated fraud, sequence anomaly, or behavioral rule signals were triggered.':
    'Không có tín hiệu gian lận, bất thường chuỗi hay luật hành vi nào vượt ngưỡng cảnh báo.',
  'Treat this transaction as potentially suspicious and pause for manual verification before proceeding.':
    'Xem giao dịch này là có dấu hiệu đáng ngờ và tạm dừng để xác minh thủ công trước khi tiếp tục.',
  'Verify the recipient identity and amount through an independent, trusted channel.':
    'Xác minh lại danh tính người nhận và số tiền qua một kênh liên hệ độc lập, đáng tin cậy.',
  'If you did not initiate this transaction, contact your financial provider using its official contact channel.':
    'Nếu bạn không thực hiện giao dịch này, hãy liên hệ tổ chức tài chính qua kênh hỗ trợ chính thức.',
  'This transaction appears unusual compared with available account history; review transaction details carefully.':
    'Giao dịch này khác thường so với lịch sử tài khoản hiện có; hãy kiểm tra kỹ thông tin trước khi xác nhận.',
  'Confirm the recipient and purpose before authorizing similar transfers.':
    'Xác nhận lại người nhận và mục đích chuyển tiền trước khi phê duyệt các giao dịch tương tự.',
  'No immediate risk action required based on available signals; continue standard account monitoring.':
    'Chưa cần thao tác xử lý khẩn cấp theo các tín hiệu hiện có; tiếp tục theo dõi tài khoản bình thường.',
  'Double-check the new recipient identifier to ensure there are no input errors or impersonation signs.':
    'Kiểm tra kỹ mã người nhận mới để tránh nhập nhầm hoặc bị giả mạo tài khoản.',
  'Review recent transactions within the last 24 hours to confirm all rapid transfers were authorized.':
    'Rà soát lại các giao dịch trong 24 giờ gần nhất để chắc chắn mọi giao dịch liên tiếp đều do bạn thực hiện.',
  'Confirm whether transferring nearly the full available balance was intentional before authorizing.':
    'Xác nhận lại xem việc chuyển gần như toàn bộ số dư khả dụng có phải chủ ý của bạn trước khi phê duyệt.',
  'Verify the recipient account details carefully, as the destination has unusually high recent inbound activity.':
    'Kiểm tra kỹ thông tin tài khoản người nhận vì tài khoản đích đang nhận lượng giao dịch vào cao bất thường trong 24 giờ gần đây.',
  'Collect additional account transaction history before relying heavily on behavioral deviation signals.':
    'Cần thêm lịch sử giao dịch trước khi phụ thuộc nhiều vào tín hiệu so sánh độ lệch hành vi.',
  'This is an automated risk assessment for decision support, not confirmation of fraud.':
    'Đây là đánh giá rủi ro tự động nhằm hỗ trợ ra quyết định, không phải kết luận xác nhận gian lận.',
  'Model scores are derived from historical synthetic patterns and may contain false positives or false negatives.':
    'Kết quả dựa trên dữ liệu mô phỏng lịch sử nên vẫn có thể có cảnh báo nhầm hoặc bỏ sót — bạn luôn là người quyết định cuối cùng.',
  'Behavioral baseline evaluation is limited because this account has insufficient prior transaction history.':
    'Tài khoản còn mới nên hệ thống cần thêm vài giao dịch để hiểu rõ hơn thói quen chi tiêu của bạn.',
}

export function translateApiTextVi(text: string): string {
  if (EXACT_VI[text]) return EXACT_VI[text]

  if (text.startsWith('[') && text.includes('] ')) {
    const closeIdx = text.indexOf('] ')
    const ruleId = text.slice(1, closeIdx)
    const rest = text.slice(closeIdx + 2)
    return `${RULE_LABELS_VI[ruleId] ?? ruleId}: ${translateApiTextVi(rest)}`
  }

  let m = text.match(
    /^Supervised fraud score \(([\d.]+)\) exceeded the operating threshold \(([\d.]+)\),/,
  )
  if (m) {
    return `Giao dịch có nhiều dấu hiệu trùng khớp với các trường hợp rủi ro cao (mức độ ${Math.round(Number(m[1]) * 100)}%).`
  }

  m = text.match(
    /^Sequence anomaly score \(([\d.]+)\) exceeded the operating threshold \(([\d.]+)\),/,
  )
  if (m) {
    return `Nhịp điệu giao dịch gần đây khác biệt rõ rệt so với thói quen thường ngày của bạn (mức độ ${Math.round(Number(m[1]) * 100)}%).`
  }

  m = text.match(
    /^Transaction amount \(([\d,.]+)\) is substantially higher than the account historical median \(([\d,.]+)\) and max \(([\d,.]+)\)\.$/,
  )
  if (m) {
    return `Số tiền (${m[1]}) cao hơn rất nhiều so với mức thường chi (${m[2]}) và giao dịch lớn nhất trước đây (${m[3]}).`
  }

  m = text.match(
    /^Transaction amount \(([\d,.]+)\) is elevated compared with the account historical median \(([\d,.]+)\)\.$/,
  )
  if (m) {
    return `Số tiền (${m[1]}) cao hơn đáng kể so với mức chi tiêu thường gặp (${m[2]}) của bạn.`
  }

  m = text.match(
    /^(\w+) amount \(([\d,.]+)\) attempts to drain nearly the entire pre-transaction account balance \(([\d,.]+)\)\.$/,
  )
  if (m) {
    return `Số tiền (${m[2]}) gần bằng toàn bộ số dư hiện có (${m[3]}) — hãy kiểm tra kỹ trước khi xác nhận.`
  }

  m = text.match(
    /^Non-merchant recipient received (\d+) prior transactions from (\d+) distinct sender\(s\) in the last 24 hours\.$/,
  )
  if (m) {
    return `Tài khoản người nhận vừa nhận tới ${m[1]} giao dịch từ ${m[2]} người gửi khác nhau trong 24 giờ gần đây.`
  }

  m = text.match(/^Account executed (\d+) prior transactions within the last (1|24) hours?\.$/)
  if (m) {
    return `Tài khoản đã thực hiện ${m[1]} giao dịch trước đó trong vòng ${m[2]} giờ gần nhất.`
  }

  m = text.match(
    /^Multiple (\w+) \/ outbound actions occurred within (\d+) hour\(s\) \((\d+) prior txns in 1h\)\.$/,
  )
  if (m) {
    return `Phát hiện nhiều giao dịch ${m[1]} liên tiếp trong ${m[2]} giờ (${m[3]} giao dịch trước đó trong 1 giờ).`
  }

  m = text.match(
    /^Transaction type '(\w+)' has not been observed in this account's prior transaction history\.$/,
  )
  if (m) {
    return `Loại giao dịch '${m[1]}' chưa từng xuất hiện trong lịch sử trước đây của tài khoản.`
  }

  m = text.match(
    /^(\w+) amount \(([\d,.]+)\) exceeds the large-transfer review threshold \(([\d,.]+)\)\.$/,
  )
  if (m) {
    return `Giao dịch ${m[1]} có giá trị (${m[2]}) vượt ngưỡng rà soát giao dịch lớn (${m[3]}).`
  }

  m = text.match(/^Account has limited prior history \((\d+) transaction\(s\)\);/)
  if (m) {
    return `Tài khoản mới có ${m[1]} giao dịch lịch sử nên đánh giá độ lệch hành vi còn giới hạn.`
  }

  return text
}

export function formatMoney(value: number): string {
  return new Intl.NumberFormat('vi-VN', {
    minimumFractionDigits: value < 1000 && value % 1 !== 0 ? 2 : 0,
    maximumFractionDigits: 2,
  }).format(value)
}

export function formatCompactMoney(value: number): string {
  if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(2)}M`
  if (value >= 1_000) return `${(value / 1_000).toFixed(1)}K`
  return formatMoney(value)
}

export function formatPercent(score: number): string {
  return `${Math.round(Math.min(Math.max(score, 0), 1) * 100)}%`
}

export function formatDateTimeVi(isoString: string): string {
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return isoString
  return new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  }).format(date)
}

export function formatStepLabel(step: number): string {
  const day = Math.floor(step / 24) + 1
  const hour = step % 24
  return `Ngày ${day} · ${String(hour).padStart(2, '0')}:00`
}
