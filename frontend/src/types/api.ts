export type TransactionType = 'PAYMENT' | 'TRANSFER' | 'CASH_OUT' | 'CASH_IN' | 'DEBIT'
export type RiskLevel = 'NORMAL' | 'UNUSUAL' | 'HIGH_RISK'
export type SeverityLevel = 'LOW' | 'MEDIUM' | 'HIGH'

export interface HealthResponse {
  status: string
  database: string
  models: {
    xgboost: string
    gru_autoencoder: string
    [key: string]: string
  }
}

export interface AccountSummaryItem {
  account_id: string
  created_at: string
}

export interface AccountListResponse {
  total: number
  limit: number
  offset: number
  items: AccountSummaryItem[]
}

export interface TopRecipient {
  recipient_id: string
  count: number
}

export interface AccountProfileResponse {
  account_id: string
  as_of_step: number | null
  history_count: number
  insufficient_history: boolean
  avg_amount: number
  std_amount: number
  median_amount: number
  p90_amount: number
  max_amount: number
  transaction_type_distribution: Record<string, number>
  unique_recipients_count: number
  top_recipients: TopRecipient[]
  avg_time_gap: number | null
  last_observed_step: number | null
  recent_txn_count_24h: number
  recent_total_amount_24h: number
  feature_version: string
}

export interface SignalItem {
  rule_id: string
  severity: SeverityLevel | string
  description: string
  observed_value?: number | string | null
  baseline_value?: number | string | null
}

export interface TransactionEvaluateRequest {
  transaction_id: string
  account_id: string
  recipient_id: string
  step: number
  transaction_type: TransactionType
  amount: number
  old_balance_org?: number | null
}

export interface TransactionEvaluateResponse {
  assessment_id: string
  transaction_id: string
  account_id: string
  fraud_score: number
  anomaly_score: number
  rule_score: number
  risk_score: number
  risk_level: RiskLevel
  insufficient_history: boolean
  signals: SignalItem[]
  reasons: string[]
  recommendations: string[]
  limitations: string[]
  model_version: string
  evaluated_at: string
}

export interface AssessmentHistoryItem {
  assessment_id: string
  transaction_id: string
  account_id: string
  fraud_score: number
  anomaly_score: number
  rule_score: number
  risk_score: number
  risk_level: RiskLevel
  insufficient_history: boolean
  model_version: string
  signals: SignalItem[]
  recommendations: string[]
  limitations: string[]
  created_at: string
}

export interface AssessmentHistoryResponse {
  account_id: string
  total: number
  limit: number
  offset: number
  items: AssessmentHistoryItem[]
}

export interface TransactionHistoryItem {
  transaction_id: string
  account_id: string
  recipient_id: string
  step: number
  transaction_type: TransactionType
  amount: number
  created_at: string
}

export interface TransactionHistoryResponse {
  account_id: string
  total: number
  limit: number
  offset: number
  items: TransactionHistoryItem[]
}
