export type TransactionType = 'PAYMENT' | 'TRANSFER' | 'CASH_OUT' | 'CASH_IN' | 'DEBIT'
export type RiskLevel = 'NORMAL' | 'UNUSUAL' | 'HIGH_RISK'
export type SeverityLevel = 'LOW' | 'MEDIUM' | 'HIGH'
export type AlertStatus = 'OPEN' | 'IN_REVIEW' | 'CLOSED'
export type AnalystDecisionType = 'SUSPICIOUS' | 'FALSE_ALARM' | 'NEEDS_REVIEW'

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

export interface AuthSession {
  token: string
  user_id: string
  username: string
  display_name: string
  role: 'analyst' | 'admin' | string
  account_id: string
  is_demo: boolean
  history_count: number
}

export interface DemoAccountCard {
  account_id: string
  display_name: string
  subtitle: string
  badge: string
  history_count: number
  is_cold_start: boolean
}

export interface DemoAccountsResponse {
  total: number
  items: DemoAccountCard[]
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

export interface FeatureContributionItem {
  feature: string
  label_vi: string
  feature_value: number
  shap_value: number
  direction: 'increase_risk' | 'decrease_risk' | string
  summary_vi: string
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
  alert_id?: string | null
  fraud_score: number
  anomaly_score: number
  rule_score: number
  risk_score: number
  risk_level: RiskLevel
  insufficient_history: boolean
  signals: SignalItem[]
  feature_contributions: FeatureContributionItem[]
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
  alert_id?: string | null
  fraud_score: number
  anomaly_score: number
  rule_score: number
  risk_score: number
  risk_level: RiskLevel
  insufficient_history: boolean
  model_version: string
  signals: SignalItem[]
  feature_contributions?: FeatureContributionItem[]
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
  old_balance_org?: number | null
  created_at: string
}

export interface TransactionHistoryResponse {
  account_id: string
  total: number
  limit: number
  offset: number
  items: TransactionHistoryItem[]
}

export interface AlertSummaryStats {
  total_all: number
  open_count: number
  in_review_count: number
  closed_count: number
  high_risk_count: number
  unusual_count: number
}

export interface AlertListItem {
  alert_id: string
  assessment_id: string
  transaction_id: string
  account_id: string
  recipient_id: string
  transaction_type: TransactionType | string
  amount: number
  step: number
  risk_score: number
  risk_level: RiskLevel
  status: AlertStatus | string
  version: number
  decision_count: number
  latest_decision?: AnalystDecisionType | string | null
  latest_reviewed_by?: string | null
  created_at: string
  updated_at: string
}

export interface AlertListResponse {
  total: number
  limit: number
  offset: number
  summary: AlertSummaryStats
  items: AlertListItem[]
}

export interface AlertDecisionItem {
  decision_id: string
  decision: AnalystDecisionType | string
  note?: string | null
  reviewed_by: string
  reviewed_at: string
}

export interface AlertDetailResponse {
  alert_id: string
  assessment_id: string
  transaction_id: string
  account_id: string
  recipient_id: string
  transaction_type: TransactionType | string
  amount: number
  old_balance_org?: number | null
  step: number
  fraud_score: number
  anomaly_score: number
  rule_score: number
  risk_score: number
  risk_level: RiskLevel
  status: AlertStatus | string
  version: number
  insufficient_history: boolean
  model_version: string
  signals: SignalItem[]
  feature_contributions: FeatureContributionItem[]
  recommendations: string[]
  limitations: string[]
  sender_recent_transactions: TransactionHistoryItem[]
  recipient_recent_transactions: TransactionHistoryItem[]
  decisions: AlertDecisionItem[]
  created_at: string
  updated_at: string
}

export interface CreateAlertDecisionRequest {
  decision: AnalystDecisionType
  note?: string
  expected_version?: number
  reviewed_by?: string
}
