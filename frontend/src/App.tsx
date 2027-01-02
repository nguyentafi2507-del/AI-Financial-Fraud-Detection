import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Building2,
  Check,
  Database,
  History,
  LogOut,
  Maximize2,
  RefreshCw,
  Search,
  Shield,
  ShieldCheck,
  Smartphone,
  UserCheck,
  WifiOff,
} from 'lucide-react'
import { fraudApi, setApiAuthToken } from './lib/api'
import type {
  AccountProfileResponse,
  AssessmentHistoryItem,
  AuthSession,
  DemoAccountCard,
  HealthResponse,
  TransactionHistoryItem,
} from './types/api'
import { AlertsScreen } from './components/AlertsScreen'
import { BehaviorScreen } from './components/BehaviorScreen'
import { BottomSheet } from './components/BottomSheet'
import { EvaluateScreen } from './components/EvaluateScreen'
import { HistoryScreen } from './components/HistoryScreen'
import { LoginScreen } from './components/LoginScreen'

type NavTab = 'alerts' | 'evaluate' | 'behavior' | 'history'

const SESSION_STORAGE_KEY = 'fraudshield_analyst_session_v2'

function loadSavedSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(SESSION_STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as AuthSession
    if (parsed && parsed.token && parsed.username) {
      setApiAuthToken(parsed.token)
      return parsed
    }
    return null
  } catch {
    return null
  }
}

export default function App() {
  const [session, setSession] = useState<AuthSession | null>(loadSavedSession)
  const [selectedAccountId, setSelectedAccountId] = useState<string>(
    () => loadSavedSession()?.account_id ?? '',
  )
  const [activeTab, setActiveTab] = useState<NavTab>('alerts')
  const [evalPreset, setEvalPreset] = useState<'normal' | 'suspicious' | null>(null)
  const [pendingAlertId, setPendingAlertId] = useState<string | null>(null)
  const [desktopExpanded, setDesktopExpanded] = useState(true)

  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountCard[]>([])
  const [profile, setProfile] = useState<AccountProfileResponse | null>(null)
  const [transactions, setTransactions] = useState<TransactionHistoryItem[]>([])
  const [assessments, setAssessments] = useState<AssessmentHistoryItem[]>([])
  const [openAlertsCount, setOpenAlertsCount] = useState<number>(0)

  const [bootError, setBootError] = useState<string | null>(null)
  const [loadingBoot, setLoadingBoot] = useState(true)
  const [loadingAccountData, setLoadingAccountData] = useState(false)

  const [customerSheetOpen, setCustomerSheetOpen] = useState(false)
  const [healthSheetOpen, setHealthSheetOpen] = useState(false)
  const [accountSearch, setAccountSearch] = useState('')

  const handleAuthenticated = useCallback((nextSession: AuthSession) => {
    setApiAuthToken(nextSession.token)
    setSession(nextSession)
    if (nextSession.account_id) {
      setSelectedAccountId(nextSession.account_id)
    }
    try {
      localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(nextSession))
    } catch {
      // ignore storage quota errors
    }
    setActiveTab('alerts')
    setCustomerSheetOpen(false)
  }, [])

  const handleLogout = useCallback(() => {
    setApiAuthToken(null)
    setSession(null)
    setProfile(null)
    setTransactions([])
    setAssessments([])
    setCustomerSheetOpen(false)
    try {
      localStorage.removeItem(SESSION_STORAGE_KEY)
    } catch {
      // ignore
    }
  }, [])

  const loadBootstrap = useCallback(async () => {
    setLoadingBoot(true)
    setBootError(null)
    try {
      const [h, demos] = await Promise.all([
        fraudApi.getHealth(),
        fraudApi.listDemoAccounts(50),
      ])
      setHealth(h)
      setDemoAccounts(demos.items)
      setSelectedAccountId((prev) => prev || demos.items[0]?.account_id || '')
    } catch (err) {
      setBootError(
        err instanceof Error
          ? err.message
          : 'Không thể kết nối tới máy chủ. Vui lòng thử lại sau ít phút.',
      )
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
      const msg = err instanceof Error ? err.message : ''
      if (msg.includes('does not exist') || msg.includes('ACCOUNT_NOT_FOUND')) {
        setProfile(null)
        setTransactions([])
        setAssessments([])
      } else {
        setBootError(msg || 'Không thể tải dữ liệu khách hàng.')
      }
    } finally {
      setLoadingAccountData(false)
    }
  }, [])

  useEffect(() => {
    loadBootstrap()
  }, [loadBootstrap])

  useEffect(() => {
    if (session && selectedAccountId && !bootError) {
      loadAccountBundle(selectedAccountId)
    }
  }, [session, selectedAccountId, bootError, loadAccountBundle])

  const selectedCustomer = useMemo(
    () => demoAccounts.find((d) => d.account_id === selectedAccountId) ?? null,
    [demoAccounts, selectedAccountId],
  )
  const customerDisplayName = selectedCustomer?.display_name ?? selectedAccountId ?? 'Khách hàng mẫu'

  const filteredDemos = useMemo(() => {
    const q = accountSearch.trim().toLowerCase()
    if (!q) return demoAccounts
    return demoAccounts.filter(
      (a) =>
        a.display_name.toLowerCase().includes(q) || a.account_id.toLowerCase().includes(q),
    )
  }, [demoAccounts, accountSearch])

  const apiHealthy = health?.status === 'ok'
  const modelsReady =
    health?.models?.xgboost === 'loaded' && health?.models?.gru_autoencoder === 'loaded'

  const handleOpenAlertFromAnywhere = useCallback((alertId: string) => {
    setPendingAlertId(alertId)
    setActiveTab('alerts')
  }, [])

  const handleInspectCustomer = useCallback((accountId: string) => {
    setSelectedAccountId(accountId)
    setActiveTab('behavior')
  }, [])

  const navItems: Array<{
    id: NavTab
    label: string
    icon: typeof Bell
    badge?: number
  }> = [
    {
      id: 'alerts',
      label: 'Hàng đợi cảnh báo',
      icon: Bell,
      badge: openAlertsCount > 0 ? openAlertsCount : undefined,
    },
    { id: 'evaluate', label: 'Kiểm tra GD', icon: Shield },
    { id: 'behavior', label: 'Hồ sơ & Đồ thị', icon: BarChart3 },
    { id: 'history', label: 'Lịch sử chấm điểm', icon: History },
  ]

  return (
    <div className="min-h-[100dvh] bg-gradient-to-br from-slate-200/70 via-slate-100 to-teal-50/70 sm:py-4 sm:px-4 flex flex-col items-center justify-start">
      {/* Thanh chế độ hiển thị trên máy tính */}
      <div className="hidden sm:flex w-full max-w-[1040px] items-center justify-between mb-2.5 px-1">
        <div className="flex items-center gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1.5 font-extrabold text-slate-800">
            <Building2 className="w-4 h-4 text-teal-600" />
            FraudShield Analyst Workbench
          </span>
          <span className="text-slate-300">|</span>
          <span>Hệ thống nội bộ hỗ trợ chuyên viên phân tích rủi ro ngân hàng</span>
        </div>

        <div className="inline-flex rounded-full bg-white/90 p-1 shadow-2xs border border-slate-200/80">
          <button
            type="button"
            onClick={() => setDesktopExpanded(true)}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
              desktopExpanded
                ? 'bg-teal-600 text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Maximize2 className="w-3.5 h-3.5" />
            Bàn làm việc
          </button>
          <button
            type="button"
            onClick={() => setDesktopExpanded(false)}
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${
              !desktopExpanded
                ? 'bg-teal-600 text-white shadow-2xs'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Smartphone className="w-3.5 h-3.5" />
            Gọn (Mobile)
          </button>
        </div>
      </div>

      {/* Khung ứng dụng chính */}
      <div
        className={`w-full ${
          desktopExpanded ? 'sm:max-w-[1040px]' : 'sm:max-w-[440px]'
        } h-[100dvh] sm:h-[calc(100dvh-4.5rem)] sm:min-h-[740px] bg-slate-50 sm:rounded-[30px] sm:shadow-2xl sm:shadow-slate-900/12 sm:border sm:border-slate-300/80 flex flex-col overflow-hidden relative transition-all duration-300`}
      >
        {/* Header + Thanh điều hướng cố định luôn hiện trên đầu màn hình */}
        <div className="sticky top-0 z-30 shrink-0 bg-white/95 backdrop-blur-md border-b border-slate-200/80 shadow-2xs">
          <header className="px-4 pt-3 pb-2.5 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-2xl bg-gradient-to-br from-slate-900 to-teal-700 text-white flex items-center justify-center shadow-sm shrink-0">
                <ShieldCheck className="w-5 h-5 text-emerald-300" />
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-1.5">
                  <h1 className="text-sm font-extrabold text-slate-900 leading-tight truncate">
                    FraudShield
                  </h1>
                  {session && (
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                        session.role === 'admin'
                          ? 'bg-indigo-100 text-indigo-800'
                          : 'bg-teal-100 text-teal-800'
                      }`}
                    >
                      {session.role === 'admin' ? 'Trưởng nhóm' : 'Chuyên viên'}
                    </span>
                  )}
                </div>
                {session ? (
                  <p className="text-[11px] font-semibold text-slate-600 truncate">
                    {session.display_name}
                  </p>
                ) : (
                  <p className="text-[11px] text-slate-500 truncate">
                    Cổng rà soát giao dịch nội bộ
                  </p>
                )}
              </div>
            </div>

            <div className="flex items-center gap-1.5 shrink-0">
              {session && selectedAccountId && (
                <button
                  type="button"
                  onClick={() => setCustomerSheetOpen(true)}
                  className="hidden md:inline-flex items-center gap-1.5 rounded-full bg-slate-100 hover:bg-teal-50 border border-slate-200 hover:border-teal-300 px-3 py-1.5 text-[11px] font-bold text-slate-700 transition"
                >
                  <UserCheck className="w-3.5 h-3.5 text-teal-600" />
                  <span className="max-w-[160px] truncate">{customerDisplayName}</span>
                  <span>▾</span>
                </button>
              )}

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
                {bootError ? 'Mất kết nối' : apiHealthy ? 'AI sẵn sàng' : 'Chưa tải AI'}
              </button>

              {session && (
                <button
                  type="button"
                  onClick={handleLogout}
                  title="Đăng xuất"
                  aria-label="Đăng xuất"
                  className="p-2 rounded-full text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              )}
            </div>
          </header>

          {/* Thanh 4 tab cố định ở trên đầu — luôn hiển thị trên màn hình */}
          <nav aria-label="Điều hướng chính" className="px-3 pb-2.5 pt-1 border-t border-slate-100">
            <div className="grid grid-cols-4 gap-1.5 rounded-2xl bg-slate-100/90 p-1">
              {navItems.map((item) => {
                const Icon = item.icon
                const active = Boolean(session) && activeTab === item.id
                return (
                  <button
                    key={item.id}
                    type="button"
                    disabled={!session}
                    onClick={() => setActiveTab(item.id)}
                    className={`relative flex items-center justify-center gap-1.5 py-2 px-1.5 rounded-xl text-[11px] sm:text-xs transition active:scale-[0.98] ${
                      active
                        ? 'bg-white text-teal-700 font-extrabold shadow-xs'
                        : session
                          ? 'text-slate-600 font-semibold hover:text-slate-900 hover:bg-white/60'
                          : 'text-slate-400 font-medium opacity-60 cursor-not-allowed'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" strokeWidth={active ? 2.4 : 2} />
                    <span className="truncate">{item.label}</span>
                    {session && item.badge !== undefined && item.badge > 0 && (
                      <span className="min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-extrabold flex items-center justify-center shadow-2xs">
                        {item.badge}
                      </span>
                    )}
                  </button>
                )
              })}
            </div>
          </nav>
        </div>

        {/* Banner cảnh báo trung thực khi mô hình AI chưa được tải (trạng thái 503) */}
        {!bootError && health && !modelsReady && (
          <div className="mx-4 mt-3 flex items-start gap-2.5 rounded-2xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
            <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
            <span>
              <strong>Chế độ hạn chế:</strong> Chưa tải đủ mô hình AI (XGBoost/GRU). Bạn vẫn xem được lịch sử và hồ sơ khách hàng, nhưng chức năng chấm điểm mới sẽ báo lỗi 503 cho đến khi có artifact mô hình.
            </span>
          </div>
        )}

        {/* Vùng nội dung chính */}
        <main className="flex-1 overflow-y-auto px-4 pt-4 pb-8 no-scrollbar">
          {bootError ? (
            <div className="rounded-3xl bg-white border border-rose-200 p-6 text-center shadow-xs mt-6 max-w-md mx-auto">
              <div className="w-12 h-12 rounded-2xl bg-rose-50 text-rose-600 flex items-center justify-center mx-auto">
                <WifiOff className="w-6 h-6" />
              </div>
              <h2 className="text-base font-bold text-slate-900 mt-3">Chưa kết nối được máy chủ</h2>
              <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{bootError}</p>
              <button
                type="button"
                onClick={loadBootstrap}
                className="mt-4 inline-flex items-center gap-1.5 rounded-2xl bg-teal-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-teal-700 active:scale-95 transition"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                Thử kết nối lại
              </button>
            </div>
          ) : !session ? (
            <LoginScreen
              demoAccounts={demoAccounts}
              loadingDemo={loadingBoot}
              onAuthenticated={handleAuthenticated}
            />
          ) : (
            <>
              {activeTab === 'alerts' && (
                <AlertsScreen
                  analystName={`${session.display_name} (${session.username})`}
                  sampleAccountId={selectedAccountId}
                  initialOpenAlertId={pendingAlertId}
                  onConsumedInitialAlert={() => setPendingAlertId(null)}
                  onGoEvaluate={() => {
                    setEvalPreset('suspicious')
                    setActiveTab('evaluate')
                  }}
                  onSelectCustomerAccount={handleInspectCustomer}
                  onAlertStatsChange={(openCount) => setOpenAlertsCount(openCount)}
                />
              )}
              {activeTab === 'evaluate' && (
                <EvaluateScreen
                  accountId={selectedAccountId}
                  customerDisplayName={customerDisplayName}
                  profile={profile}
                  initialPreset={evalPreset}
                  onPresetConsumed={() => setEvalPreset(null)}
                  onOpenCustomerPicker={() => setCustomerSheetOpen(true)}
                  onEvaluationSuccess={() => {
                    loadAccountBundle(selectedAccountId)
                  }}
                  onOpenAlert={handleOpenAlertFromAnywhere}
                  onGoHistory={() => setActiveTab('history')}
                />
              )}
              {activeTab === 'behavior' && (
                <BehaviorScreen
                  accountId={selectedAccountId}
                  customerDisplayName={customerDisplayName}
                  profile={profile}
                  transactions={transactions}
                  loading={loadingAccountData}
                  expanded={desktopExpanded}
                  onOpenCustomerPicker={() => setCustomerSheetOpen(true)}
                />
              )}
              {activeTab === 'history' && (
                <HistoryScreen
                  accountId={selectedAccountId}
                  customerDisplayName={customerDisplayName}
                  assessments={assessments}
                  loading={loadingAccountData}
                  onOpenCustomerPicker={() => setCustomerSheetOpen(true)}
                  onOpenAlert={handleOpenAlertFromAnywhere}
                  onGoEvaluate={() => setActiveTab('evaluate')}
                />
              )}
            </>
          )}
        </main>
      </div>

      {/* Bottom Sheet chọn khách hàng mẫu để kiểm tra / xem hồ sơ */}
      <BottomSheet
        open={customerSheetOpen}
        title="Chọn khách hàng mẫu để phân tích"
        subtitle="Chuyển nhanh giữa các hồ sơ khách hàng PaySim mà không cần đăng xuất"
        onClose={() => setCustomerSheetOpen(false)}
      >
        <div className="space-y-3">
          <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50 px-3 py-2.5">
            <Search className="w-4 h-4 text-slate-400 shrink-0" />
            <input
              type="text"
              value={accountSearch}
              onChange={(e) => setAccountSearch(e.target.value)}
              placeholder="Tìm tên hoặc mã tài khoản khách hàng..."
              className="w-full bg-transparent text-xs font-medium text-slate-800 outline-none"
            />
          </div>

          <div className="space-y-1.5">
            {filteredDemos.map((demo) => {
              const isSelected = selectedAccountId === demo.account_id
              return (
                <button
                  key={demo.account_id}
                  type="button"
                  onClick={() => {
                    setSelectedAccountId(demo.account_id)
                    setCustomerSheetOpen(false)
                    setAccountSearch('')
                  }}
                  className={`w-full flex items-center justify-between rounded-2xl px-3.5 py-3 border text-left transition ${
                    isSelected
                      ? 'bg-teal-50/80 border-teal-300 text-teal-950'
                      : 'bg-white border-slate-100 hover:bg-slate-50 text-slate-800'
                  }`}
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div
                      className={`w-8 h-8 rounded-xl flex items-center justify-center shrink-0 ${
                        demo.is_cold_start
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-teal-100 text-teal-700'
                      }`}
                    >
                      <UserCheck className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold truncate">{demo.display_name}</p>
                      <p className="text-[11px] text-slate-500 mt-0.5 truncate">
                        {demo.account_id} · {demo.subtitle}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                        demo.is_cold_start
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-emerald-100 text-emerald-800'
                      }`}
                    >
                      {demo.badge}
                    </span>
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
        title="Trạng thái hệ thống & Mô hình AI"
        subtitle="Kiểm tra trực tiếp sức khỏe API, cơ sở dữ liệu và mô hình"
        onClose={() => setHealthSheetOpen(false)}
      >
        <div className="space-y-3">
          <div className="rounded-2xl border border-slate-100 bg-slate-50 p-3.5 space-y-2.5 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-slate-600 flex items-center gap-2 font-medium">
                <Activity className="w-4 h-4 text-teal-600" />
                Trạng thái chung
              </span>
              <span
                className={`font-bold px-2.5 py-0.5 rounded-full ${
                  apiHealthy ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
                }`}
              >
                {health ? (apiHealthy ? 'Sẵn sàng phục vụ' : 'Chế độ hạn chế') : 'Mất kết nối'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 flex items-center gap-2 font-medium">
                <Database className="w-4 h-4 text-sky-600" />
                Cơ sở dữ liệu giao dịch & cảnh báo
              </span>
              <span className="font-bold text-slate-900">
                {health?.database === 'connected' ? 'Đã kết nối' : 'Chưa kết nối'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 font-medium pl-6">Mô hình XGBoost + TreeSHAP</span>
              <span className="font-bold text-slate-900">
                {health?.models?.xgboost === 'loaded' ? 'Đã nạp' : 'Chưa nạp'}
              </span>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-slate-600 font-medium pl-6">Mô hình GRU Autoencoder</span>
              <span className="font-bold text-slate-900">
                {health?.models?.gru_autoencoder === 'loaded' ? 'Đã nạp' : 'Chưa nạp'}
              </span>
            </div>
          </div>

          <p className="text-[11px] text-slate-500 leading-relaxed">
            Hệ thống đóng vai trò hỗ trợ ra quyết định (Decision Support) cho chuyên viên phân tích rủi ro ngân hàng — không tự động khóa tài khoản hay kết luận khẳng định gian lận.
          </p>

          <button
            type="button"
            onClick={() => {
              loadBootstrap()
              if (selectedAccountId) loadAccountBundle(selectedAccountId)
            }}
            className="w-full flex items-center justify-center gap-2 rounded-2xl bg-teal-600 py-3 text-xs font-bold text-white hover:bg-teal-700 active:scale-[0.98] transition"
          >
            <RefreshCw className="w-4 h-4" />
            Kiểm tra lại kết nối
          </button>
        </div>
      </BottomSheet>
    </div>
  )
}
