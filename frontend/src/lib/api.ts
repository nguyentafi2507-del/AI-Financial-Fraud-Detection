import type {
  AccountListResponse,
  AccountProfileResponse,
  AssessmentHistoryResponse,
  HealthResponse,
  TransactionEvaluateRequest,
  TransactionEvaluateResponse,
  TransactionHistoryResponse,
} from '../types/api'

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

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
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, {
      headers: {
        'Content-Type': 'application/json',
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
}
