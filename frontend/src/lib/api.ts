import type {
  AccountListResponse,
  AccountProfileResponse,
  AlertDetailResponse,
  AlertListResponse,
  AssessmentHistoryResponse,
  AuthSession,
  CreateAlertDecisionRequest,
  DemoAccountsResponse,
  HealthResponse,
  TransactionEvaluateRequest,
  TransactionEvaluateResponse,
  TransactionHistoryResponse,
} from '../types/api'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

let activeAuthToken: string | null = null

export function setApiAuthToken(token: string | null) {
  activeAuthToken = token
}

export class ApiClientError extends Error {
  status: number
  code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const authHeaders: Record<string, string> = activeAuthToken
    ? { Authorization: `Bearer ${activeAuthToken}` }
    : {}

  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        'Content-Type': 'application/json',
        ...authHeaders,
        ...(init?.headers ?? {}),
      },
      ...init,
    })
  } catch {
    throw new ApiClientError(
      0,
      'NETWORK_ERROR',
      'Không thể kết nối tới máy chủ FastAPI (http://localhost:8000). Hãy chắc chắn backend đang chạy.',
    )
  }

  if (!response.ok) {
    let code = 'API_ERROR'
    let message = `Yêu cầu thất bại (${response.status})`
    try {
      const body = await response.json()
      const detail = body?.detail
      if (detail && typeof detail === 'object') {
        code = String(detail.code ?? code)
        message = String(detail.message ?? message)
      } else if (typeof detail === 'string') {
        message = detail
      }
    } catch {
      // Keep default fallback message
    }
    throw new ApiClientError(response.status, code, message)
  }

  return (await response.json()) as T
}

export const fraudApi = {
  getHealth: () => requestJson<HealthResponse>('/health'),

  listDemoAccounts: (limit = 30) =>
    requestJson<DemoAccountsResponse>(`/api/v1/auth/demo-accounts?limit=${limit}`),

  register: (payload: {
    display_name: string
    username: string
    password: string
    role?: 'analyst' | 'admin'
  }) =>
    requestJson<AuthSession>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  login: (payload: {
    username?: string
    password?: string
    demo_role?: 'analyst' | 'admin'
    demo_account_id?: string
  }) =>
    requestJson<AuthSession>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getMe: () => requestJson<AuthSession>('/api/v1/auth/me'),

  listAccounts: (limit = 100, offset = 0) =>
    requestJson<AccountListResponse>(`/api/v1/accounts?limit=${limit}&offset=${offset}`),

  getAccountProfile: (accountId: string) =>
    requestJson<AccountProfileResponse>(
      `/api/v1/accounts/${encodeURIComponent(accountId)}/profile`,
    ),

  getAccountTransactions: (accountId: string, limit = 50, offset = 0) =>
    requestJson<TransactionHistoryResponse>(
      `/api/v1/accounts/${encodeURIComponent(accountId)}/transactions?limit=${limit}&offset=${offset}`,
    ),

  getAccountAssessments: (accountId: string, limit = 40, offset = 0) =>
    requestJson<AssessmentHistoryResponse>(
      `/api/v1/accounts/${encodeURIComponent(accountId)}/assessments?limit=${limit}&offset=${offset}`,
    ),

  evaluateTransaction: (payload: TransactionEvaluateRequest) =>
    requestJson<TransactionEvaluateResponse>('/api/v1/transactions/evaluate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listAlerts: (params?: {
    status?: string
    risk_level?: string
    sort_by?: 'risk_score' | 'amount' | 'created_at'
    sort_order?: 'asc' | 'desc'
    limit?: number
    offset?: number
  }) => {
    const qs = new URLSearchParams()
    if (params?.status && params.status !== 'ALL') qs.set('status', params.status)
    if (params?.risk_level && params.risk_level !== 'ALL') qs.set('risk_level', params.risk_level)
    if (params?.sort_by) qs.set('sort_by', params.sort_by)
    if (params?.sort_order) qs.set('sort_order', params.sort_order)
    if (params?.limit) qs.set('limit', String(params.limit))
    if (params?.offset) qs.set('offset', String(params.offset))
    const queryStr = qs.toString()
    return requestJson<AlertListResponse>(`/api/v1/alerts${queryStr ? `?${queryStr}` : ''}`)
  },

  getAlertDetail: (alertId: string) =>
    requestJson<AlertDetailResponse>(`/api/v1/alerts/${encodeURIComponent(alertId)}`),

  submitAlertDecision: (alertId: string, payload: CreateAlertDecisionRequest) =>
    requestJson<AlertDetailResponse>(
      `/api/v1/alerts/${encodeURIComponent(alertId)}/decisions`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
}
