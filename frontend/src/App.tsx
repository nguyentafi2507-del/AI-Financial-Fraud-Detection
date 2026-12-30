import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  BarChart3,
  Bell,
  Check,
  Database,
  Home,
  Maximize2,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Smartphone,
  WifiOff,
} from 'lucide-react'
import { fraudApi } from './lib/api'
import type {
  AccountProfileResponse,
  AccountSummaryItem,
  AssessmentHistoryItem,
  HealthResponse,
  TransactionHistoryItem,
} from './types/api'
import { BehaviorScreen } from './components/BehaviorScreen'
import { BottomSheet } from './components/BottomSheet'
import { EvaluateScreen } from './components/EvaluateScreen'
import { HistoryScreen } from './components/HistoryScreen'
import { HomeScreen } from './components/HomeScreen'

type NavTab = 'home' | 'evaluate' | 'behavior' | 'history'

export default function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('home')
  const [evalPreset, setEvalPreset] = useState<'normal' | 'suspicious' | null>(null)
  const [desktopExpanded, setDesktopExpanded] = useState(false)

  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [accounts, setAccounts] = useState<AccountSummaryItem[]>([])
  const [selectedAccount, setSelectedAccount] = useState<string>('')
  const [profile, setProfile] = useState<AccountProfileResponse | null>(null)
  const [transactions, setTransactions] = useState<TransactionHistoryItem[]>([])
  const [assessments, setAssessments] = useState<AssessmentHistoryItem[]>([])

  const [bootError, setBootError] = useState<string | null>(null)
  const [loadingBoot, setLoadingBoot] = useState(true)
  const [loadingAccountData, setLoadingAccountData] = useState(false)

  const [accountSheetOpen, setAccountSheetOpen] = useState(false)
  const [healthSheetOpen, setHealthSheetOpen] = useState(false)
  const [accountSearch, setAccountSearch] = useState('')

  const loadBootstrap = useCallback(async () => {
    setLoadingBoot(true)
    setBootError(null)
    try {
      const [h, accts] = await Promise.all([fraudApi.getHealth(), fraudApi.listAccounts(100, 0)])
      setHealth(h)
      setAccounts(accts.items)
      if (accts.items.length > 0) {
        setSelectedAccount((prev) => {
          if (prev && accts.items.some((a) => a.account_id === prev)) return prev
          const nonCold = accts.items.find((a) => !a.account_id.includes('COLDSTART'))
          return (nonCold ?? accts.items[0]).account_id
        })
      }
    } catch (err) {
      setBootError(err instanceof Error ? err.message : 'Không thể kết nối tới backend API.')
    } finally {
      setLoadingBoot(false)
    }
  }, [])

  const loadAccountBundle = useCallback(async (acctId: string) => {
    if (!acctId) return
    setLoadingAccountData(true)
    try {
      const [prof, txns, hist] = await Promise.all([
        fraudApi.getAccountProfile(acctId),
        fraudApi.getAccountTransactions(acctId, 100, 0),
        fraudApi.getAccountAssessments(acctId, 50, 0),
      ])
      setProfile(prof)
      setTransactions(txns.items)
      setAssessments(hist.items)
    } catch (err) {
      setBootError(err instanceof Error ? err.message : 'Lỗi tải dữ liệu tài khoản.')
    } finally {
      setLoadingAccountData(false)
    }
  }, [])

  useEffect(() => {
    loadBootstrap()
  }, [loadBootstrap])

  useEffect(() => {
    if (selectedAccount) {
      loadAccountBundle(selectedAccount)
    }
  }, [selectedAccount, loadAccountBundle])

  const highRiskCount = useMemo(
    () => assessments.filter((a) => a.risk_level === 'HIGH_RISK').length,
    [assessments],
  )

  const filteredAccounts = useMemo(() => {
    const q = accountSearch.trim().toLowerCase()
    if (!q) return accounts
    return accounts.filter((a) => a.account_id.toLowerCase().includes(q))
  }, [accounts, accountSearch])

  const apiHealthy = health?.status === 'ok'

  const navItems: Array<{
    id: NavTab
    label: string
    icon: typeof Home
    badge?: number
  }> = [
    { id: 'home', label: 'Tổng quan', icon: Home },
    { id: 'evaluate', label: 'Kiểm tra', icon: Shield },
    { id: 'behavior', label: 'Đồ thị', icon: BarChart3 },
    { id: 'history', label: 'Cảnh báo', icon: Bell, badge: highRiskCount || undefined },
  ]

  return (
    <div className="min-h-[100dvh] bg-gradient-to-br from-slate-200/80 via-slate-100 to-teal-50/70 sm:py-5 sm:px-4 flex flex-col items-center justify-start">
      {/* Thanh chuyển đổi khung nhìn chỉ hiện trên màn hình máy tính */}
      <div className="hidden sm:flex w-full max-w-[780px] items-center justify-between mb-3 px-1">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1.5 font-bold text-slate-800">
            <ShieldCheck className="w-4 h-4 text-teal-600" />
            FraudShield AI
          </span>
          <span className="text-slate-300">|</span>
          <span>Giao diện ứng dụng di động (Mobile-first)</span>
        </div>

        <div className="inline-flex rounded-full bg-white/90 p-1 shadow-2xs border border-slate-200/80">
          <button
            type="button"
            onClick={() => setDesktopExpanded(false)}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
              !desktopExpanded
                ? 'bg-slate-900 text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Smartphone className="w-3.5 h-3.5" />
            Điện thoại
          </button>
          <button
            type="button"
            onClick={() => setDesktopExpanded(true)}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
              desktopExpanded
                ? 'bg-slate-900 text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Maximize2 className="w-3.5 h-3.5" />
            Mở rộng
          </button>
        </div>
      </div>

      {/* Khung ứng dụng Mobile App */}
      <div
        className={`w-full ${
          desktopExpanded ? 'sm:max-w-[780px]' : 'sm:max-w-[430px]'
        } min-h-[100dvh] sm:min-h-[820px] sm:h-[calc(100dvh-5.5rem)] sm:max-h-[900px] bg-slate-50 sm:rounded-[38px] sm:shadow-2xl sm:shadow-slate-900/15 sm:border-[6px] sm:border-slate-900/90 flex flex-col overflow-hidden relative transition-all duration-300`}
      >
        {/* Top App Bar */}
        <header className="sticky top-0 z-20 bg-white/90 backdrop-blur-md border-b border-slate-200/70 px-4 pt-3.5 pb-3 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-slate-900 to-teal-700 text-white flex items-center justify-center shadow-sm shrink-0">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <h1 className="text-sm font-extrabold text-slate-900 leading-tight truncate">
                FraudShield AI
              </h1>
              <button
                type="button"
                onClick={() => setAccountSheetOpen(true)}
                className="text-[11px] font-semibold text-teal-700 hover:text-teal-800 truncate block"
              >
                {selectedAccount || 'Đang tải tài khoản...'} ▾
              </button>
            </div>
          </div>

          <button
            type="button"
            onClick={() => setHealthSheetOpen(true)}
            className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1.5 text-[11px] font-bold border transition active:scale-95 ${
              bootError
                ? 'bg-rose-50 text-rose-700 border-rose-200'
                : apiHealthy
                  ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                  : 'bg-amber-50 text-amber-800 border-amber-200'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                bootError
                  ? 'bg-rose-500'
                  : apiHealthy
                    ? 'bg-emerald-500 animate-pulse'
                    : 'bg-amber-500'
              }`}
            />
            {bootError ? 'Mất kết nối' : apiHealthy ? 'AI Sẵn sàng' : 'Hạn chế'}
          </button>
        </header>

        {/* Nội dung màn hình chính */}
        <main className="flex-1 overflow-y-auto px-4 pt-4 pb-24 no-scrollbar">
          {bootError ? (
            <div className="rounded-3xl bg-white border border-rose-200 p-6 text-center shadow-xs mt-6">
              <div className="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center mx-auto">
                <WifiOff className="w-6 h-6" />
              </div>
              <h2 className="text-base font-bold text-slate-900 mt-3">Chưa kết nối được API</h2>
              <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{bootError}</p>
              <div className="mt-4 rounded-2xl bg-slate-900 text-teal-300 px-3 py-2.5 text-[11px] font-mono text-left overflow-x-auto">
                .\.venv\Scripts\uvicorn.exe api.main:app --reload
              </div>
              <button
                type="button"
                onClick={loadBootstrap}
                className="mt-4 inline-flex items-center gap-1.5 rounded-2xl bg-slate-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-slate-800 active:scale-95 transition"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Thử kết nối lại
              </button>
            </div>
          ) : loadingBoot ? (
            <div className="space-y-4 animate-pulse">
              <div className="h-48 rounded-[28px] bg-slate-200" />
              <div className="grid grid-cols-2 gap-3">
                <div className="h-16 rounded-2xl bg-slate-200" />
                <div className="h-16 rounded-2xl bg-slate-200" />
              </div>
              <div className="h-44 rounded-3xl bg-slate-200" />
            </div>
          ) : accounts.length === 0 ? (
            <div className="rounded-3xl bg-white border border-amber-200 p-6 text-center mt-6">
              <h2 className="text-sm font-bold text-slate-900">Chưa có tài khoản giả lập</h2>
              <p className="text-xs text-slate-600 mt-1">
                Hãy chạy lệnh nạp dữ liệu mẫu rồi nhấn tải lại:
              </p>
              <code className="block mt-3 rounded-xl bg-slate-900 text-teal-300 p-2.5 text-[11px]">
                python scripts/seed_demo_db.py
              </code>
            </div>
          ) : (
            <>
              {activeTab === 'home' && (
                <HomeScreen
                  accountId={selectedAccount}
                  profile={profile}
                  transactions={transactions}
                  assessments={assessments}
                  loading={loadingAccountData}
                  expanded={desktopExpanded}
                  onOpenAccountPicker={() => setAccountSheetOpen(true)}
                  onGoEvaluate={(preset) => {
                    setEvalPreset(preset ?? null)
                    setActiveTab('evaluate')
                  }}
                  onGoBehavior={() => setActiveTab('behavior')}
                />
              )}
              {activeTab === 'evaluate' && (
                <EvaluateScreen
                  accountId={selectedAccount}
                  profile={profile}
                  initialPreset={evalPreset}
                  onPresetConsumed={() => setEvalPreset(null)}
                  onEvaluationSuccess={() => {
                    loadAccountBundle(selectedAccount)
                  }}
                  onGoHistory={() => setActiveTab('history')}
                />
              )}
              {activeTab === 'behavior' && (
                <BehaviorScreen
                  profile={profile}
                  transactions={transactions}
                  loading={loadingAccountData}
                  expanded={desktopExpanded}
                />
              )}
              {activeTab === 'history' && (
                <HistoryScreen
                  assessments={assessments}
                  loading={loadingAccountData}
                  onGoEvaluate={() => setActiveTab('evaluate')}
                />
              )}
            </>
          )}
        </main>

        {/* Bottom Navigation Bar cố định chuẩn Mobile App */}
        <nav
          aria-label="Điều hướng chính"
          className="absolute bottom-0 inset-x-0 z-20 bg-white/95 backdrop-blur-md border-t border-slate-200/80 px-2 pt-2 pb-[max(0.65rem,env(safe-area-inset-bottom))]"
        >
          <div className="grid grid-cols-4 gap-1">
            {navItems.map((item) => {
              const Icon = item.icon
              const active = activeTab === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setActiveTab(item.id)}
                  className={`relative flex flex-col items-center justify-center py-1.5 rounded-2xl transition active:scale-95 ${
                    active ? 'text-teal-700' : 'text-slate-400 hover:text-slate-700'
                  }`}
                >
                  <div
                    className={`relative px-3.5 py-1 rounded-full transition ${
                      active ? 'bg-teal-50' : ''
                    }`}
                  >
                    <Icon className="w-5 h-5" strokeWidth={active ? 2.4 : 2} />
                    {item.badge !== undefined && item.badge > 0 && (
                      <span className="absolute -top-0.5 right-1 min-w-[16px] h-4 px-1 rounded-full bg-rose-500 text-white text-[10px] font-extrabold flex items-center justify-center">
                        {item.badge}
                      </span>
                    )}
                  </div>
                  <span className={`text-[10px] mt-0.5 ${active ? 'font-bold' : 'font-medium'}`}>
                    {item.label}
                  </span>
                </button>
              )
            })}
          </div>
        </nav>
      </div>

      {/* Bottom Sheet chọn tài khoản giả lập */}
      <BottomSheet
        open={accountSheetOpen}
        title="Chọn tài khoản giả lập"
        subtitle={`${accounts.length} tài khoản synthetic trong cơ sở dữ liệu`}
        onClose={() => setAccountSheetOpen(false)}
      >
        <div className="space-y-3">
          <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2.5">
            <Search className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="text"
              value={accountSearch}
              onChange={(e) => setAccountSearch(e.target.value)}
              placeholder="Tìm mã tài khoản (ví dụ C0000008, COLDSTART)..."
              className="w-full bg-transparent text-xs font-medium text-slate-800 outline-none"
            />
          </div>

          <div className="space-y-1.5">
            {filteredAccounts.map((acct) => {
              const isSelected = acct.account_id === selectedAccount
              const isCold = acct.account_id.includes('COLDSTART')
              return (
                <button
                  key={acct.account_id}
                  type="button"
                  onClick={() => {
                    setSelectedAccount(acct.account_id)
                    setAccountSheetOpen(false)
                    setAccountSearch('')
                  }}
                  className={`w-full flex items-center justify-between rounded-2xl px-3.5 py-3 border text-left transition ${
                    isSelected
                      ? 'bg-teal-50/80 border-teal-300 text-teal-950'
                      : 'bg-white border-slate-100 hover:bg-slate-50 text-slate-800'
                  }`}
                >
                  <div>
                    <p className="text-sm font-bold font-mono">{acct.account_id}</p>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      {isCold
                        ? 'Tài khoản mới (0 lịch sử — kiểm thử Cold-start)'
                        : 'Tài khoản có lịch sử giao dịch mô phỏng'}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {isCold && (
                      <span className="rounded-full bg-amber-100 text-amber-800 px-2 py-0.5 text-[10px] font-bold">
                        Cold-start
                      </span>
                    )}
                    {isSelected && <Check className="w-4 h-4 text-teal-600" />}
                  </div>
                </button>
              )
            })}
          </div>
        </div>
      </BottomSheet>

      {/* Bottom Sheet trạng thái hệ thống AI & DB */}
      <BottomSheet
        open={healthSheetOpen}
        title="Trạng thái hệ thống"
        subtitle="Kiểm tra kết nối trực tiếp từ FastAPI /health"
        onClose={() => setHealthSheetOpen(false)}
      >
        <div className="space-y-3">
          <div className="rounded-2xl border border-slate-100 bg-slate-50 p-3.5 space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-600 flex items-center gap-2 font-medium">
                <Activity className="w-4 h-4 text-teal-600" />
                Tổng trạng thái API
              </span>
              <span
                className={`font-bold px-2.5 py-0.5 rounded-full ${
                  apiHealthy ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                }`}
              >
                {health ? (apiHealthy ? 'Hoạt động tốt' : health.status) : 'Không kết nối'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 flex items-center gap-2 font-medium">
                <Database className="w-4 h-4 text-sky-600" />
                Cơ sở dữ liệu
              </span>
              <span className="font-bold text-slate-900">
                {health?.database === 'connected' ? 'Đã kết nối' : 'Chưa kết nối'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 font-medium pl-6">XGBoost Classifier</span>
              <span className="font-bold text-slate-900">
                {health?.models?.xgboost === 'loaded' ? 'Đã nạp' : 'Chưa nạp'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 font-medium pl-6">GRU Autoencoder</span>
              <span className="font-bold text-slate-900">
                {health?.models?.gru_autoencoder === 'loaded' ? 'Đã nạp' : 'Chưa nạp'}
              </span>
            </div>
          </div>

          <p className="text-[11px] text-slate-500 leading-relaxed">
            Hệ thống hoạt động theo mô hình hỗ trợ ra quyết định (decision support). Nếu thiếu model
            artifact, API sẽ từ chối trả điểm giả và báo lỗi 503 rõ ràng.
          </p>

          <button
            type="button"
            onClick={() => {
              loadBootstrap()
              if (selectedAccount) loadAccountBundle(selectedAccount)
            }}
            className="w-full flex items-center justify-center gap-2 rounded-2xl bg-slate-900 py-3 text-xs font-bold text-white hover:bg-slate-800 active:scale-[0.98] transition"
          >
            <RefreshCw className="w-4 h-4" />
            Làm mới trạng thái & dữ liệu
          </button>
        </div>
      </BottomSheet>
    </div>
  )
}
