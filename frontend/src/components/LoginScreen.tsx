import { useState } from 'react'
import {
  AlertCircle,
  ArrowRight,
  Building2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  ShieldCheck,
  Sparkles,
  User,
  UserCheck,
  UserCog,
  UserPlus,
  Users,
} from 'lucide-react'
import { fraudApi } from '../lib/api'
import type { AuthSession, DemoAccountCard } from '../types/api'

interface LoginScreenProps {
  demoAccounts: DemoAccountCard[]
  loadingDemo: boolean
  onAuthenticated: (session: AuthSession) => void
}

export function LoginScreen({
  demoAccounts,
  loadingDemo,
  onAuthenticated,
}: LoginScreenProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [displayName, setDisplayName] = useState('')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState<'analyst' | 'admin'>('analyst')
  const [showPassword, setShowPassword] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [demoLoadingRole, setDemoLoadingRole] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setErrorMsg(null)

    const cleanUser = username.trim()
    if (!cleanUser || !password) {
      setErrorMsg('Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu.')
      return
    }
    if (mode === 'register' && displayName.trim().length < 2) {
      setErrorMsg('Vui lòng nhập họ tên chuyên viên (tối thiểu 2 ký tự).')
      return
    }

    setSubmitting(true)
    try {
      const session =
        mode === 'register'
          ? await fraudApi.register({
              display_name: displayName.trim(),
              username: cleanUser,
              password,
              role,
            })
          : await fraudApi.login({
              username: cleanUser,
              password,
            })
      onAuthenticated(session)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Đăng nhập không thành công.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDemoRoleLogin = async (demoRole: 'analyst' | 'admin') => {
    setErrorMsg(null)
    setDemoLoadingRole(demoRole)
    try {
      const session = await fraudApi.login({ demo_role: demoRole })
      onAuthenticated(session)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể mở phiên mẫu.')
    } finally {
      setDemoLoadingRole(null)
    }
  }

  const handleDemoCustomerLogin = async (accountId: string) => {
    setErrorMsg(null)
    setDemoLoadingRole(accountId)
    try {
      const session = await fraudApi.login({ demo_account_id: accountId })
      onAuthenticated(session)
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Không thể mở hồ sơ khách hàng mẫu.')
    } finally {
      setDemoLoadingRole(null)
    }
  }

  const featuredCustomers = (() => {
    const established = demoAccounts.filter((d) => !d.is_cold_start).slice(0, 2)
    const cold = demoAccounts.find((d) => d.is_cold_start)
    return cold ? [...established, cold] : demoAccounts.slice(0, 3)
  })()

  return (
    <div className="max-w-[540px] mx-auto space-y-5 animate-fade-in pb-6">
      {/* Thẻ chào mừng nội bộ ngân hàng */}
      <section className="relative overflow-hidden rounded-[28px] bg-gradient-to-br from-slate-900 via-teal-900 to-emerald-900 p-6 text-white shadow-lg shadow-slate-900/15">
        <div
          className="pointer-events-none absolute -top-12 -right-12 w-44 h-44 rounded-full bg-emerald-400/20 blur-2xl"
          aria-hidden="true"
        />
        <div className="relative flex items-center gap-3.5">
          <div className="w-12 h-12 rounded-2xl bg-white/15 backdrop-blur-sm flex items-center justify-center shrink-0">
            <Building2 className="w-6 h-6 text-emerald-200" />
          </div>
          <div>
            <p className="text-[11px] font-bold text-emerald-200 uppercase tracking-wider">
              Cổng nội bộ · Bộ phận Kiểm soát Rủi ro
            </p>
            <h2 className="text-xl font-extrabold tracking-tight mt-0.5">
              FraudShield Analyst Workbench
            </h2>
          </div>
        </div>
        <p className="relative text-xs text-teal-100/90 mt-3 leading-relaxed">
          Hệ thống hỗ trợ chuyên viên ngân hàng rà soát cảnh báo giao dịch bất thường, xem giải thích AI trực quan và lưu nhật ký quyết định minh bạch.
        </p>
      </section>

      {/* Vào nhanh 1 chạm theo vai trò nội bộ */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-3">
        <div>
          <h3 className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-teal-600" />
            Vào nhanh bằng tài khoản nội bộ mẫu (1 chạm)
          </h3>
          <p className="text-[11px] text-slate-500 mt-0.5">
            Dùng thử đầy đủ hàng đợi cảnh báo, giải thích AI và nhật ký phê duyệt
          </p>
        </div>

        <div className="grid sm:grid-cols-2 gap-2.5">
          <button
            type="button"
            disabled={Boolean(demoLoadingRole)}
            onClick={() => handleDemoRoleLogin('analyst')}
            className="flex items-center justify-between gap-2.5 rounded-2xl border border-teal-200 bg-teal-50/70 hover:bg-teal-100/70 px-3.5 py-3 text-left transition active:scale-[0.99] disabled:opacity-60"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-xl bg-teal-600 text-white flex items-center justify-center shrink-0">
                <UserCheck className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-extrabold text-slate-900 truncate">Chuyên viên rủi ro</p>
                <p className="text-[11px] text-teal-800 truncate">analyst_demo · Rà soát</p>
              </div>
            </div>
            {demoLoadingRole === 'analyst' ? (
              <Loader2 className="w-4 h-4 animate-spin text-teal-700 shrink-0" />
            ) : (
              <ArrowRight className="w-4 h-4 text-teal-700 shrink-0" />
            )}
          </button>

          <button
            type="button"
            disabled={Boolean(demoLoadingRole)}
            onClick={() => handleDemoRoleLogin('admin')}
            className="flex items-center justify-between gap-2.5 rounded-2xl border border-indigo-200 bg-indigo-50/70 hover:bg-indigo-100/70 px-3.5 py-3 text-left transition active:scale-[0.99] disabled:opacity-60"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shrink-0">
                <UserCog className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-extrabold text-slate-900 truncate">Trưởng nhóm rủi ro</p>
                <p className="text-[11px] text-indigo-800 truncate">admin_demo · Quản trị</p>
              </div>
            </div>
            {demoLoadingRole === 'admin' ? (
              <Loader2 className="w-4 h-4 animate-spin text-indigo-700 shrink-0" />
            ) : (
              <ArrowRight className="w-4 h-4 text-indigo-700 shrink-0" />
            )}
          </button>
        </div>
      </section>

      {/* Form Đăng nhập / Tạo tài khoản chuyên viên */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-4">
        <div className="grid grid-cols-2 rounded-2xl bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => {
              setMode('login')
              setErrorMsg(null)
            }}
            className={`py-2 rounded-xl text-xs font-bold transition ${
              mode === 'login'
                ? 'bg-white text-slate-900 shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            Đăng nhập nội bộ
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('register')
              setErrorMsg(null)
            }}
            className={`py-2 rounded-xl text-xs font-bold transition ${
              mode === 'register'
                ? 'bg-white text-slate-900 shadow-2xs'
                : 'text-slate-500 hover:text-slate-800'
            }`}
          >
            Tạo tài khoản mới
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3">
          {mode === 'register' && (
            <>
              <div>
                <label htmlFor="auth-fullname" className="block text-xs font-bold text-slate-600 mb-1.5">
                  Họ và tên chuyên viên
                </label>
                <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 focus-within:border-teal-500 focus-within:bg-white transition">
                  <UserPlus className="w-4 h-4 text-slate-400 shrink-0" />
                  <input
                    id="auth-fullname"
                    type="text"
                    value={displayName}
                    onChange={(e) => setDisplayName(e.target.value)}
                    placeholder="Ví dụ: Lê Hoàng Anh"
                    className="w-full bg-transparent text-sm font-medium text-slate-900 outline-none placeholder:text-slate-400"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-600 mb-1.5">Vai trò công việc</label>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    type="button"
                    onClick={() => setRole('analyst')}
                    className={`py-2 px-3 rounded-xl text-xs font-bold border transition ${
                      role === 'analyst'
                        ? 'bg-teal-50 text-teal-800 border-teal-400'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    Chuyên viên phân tích
                  </button>
                  <button
                    type="button"
                    onClick={() => setRole('admin')}
                    className={`py-2 px-3 rounded-xl text-xs font-bold border transition ${
                      role === 'admin'
                        ? 'bg-indigo-50 text-indigo-800 border-indigo-400'
                        : 'bg-slate-50 text-slate-600 border-slate-200'
                    }`}
                  >
                    Trưởng nhóm (Admin)
                  </button>
                </div>
              </div>
            </>
          )}

          <div>
            <label htmlFor="auth-username" className="block text-xs font-bold text-slate-600 mb-1.5">
              Tên đăng nhập
            </label>
            <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 focus-within:border-teal-500 focus-within:bg-white transition">
              <User className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                id="auth-username"
                type="text"
                autoComplete="username"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Ví dụ: hoanganh_risk"
                className="w-full bg-transparent text-sm font-medium text-slate-900 outline-none placeholder:text-slate-400"
              />
            </div>
          </div>

          <div>
            <label htmlFor="auth-password" className="block text-xs font-bold text-slate-600 mb-1.5">
              Mật khẩu
            </label>
            <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5 focus-within:border-teal-500 focus-within:bg-white transition">
              <Lock className="w-4 h-4 text-slate-400 shrink-0" />
              <input
                id="auth-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete={mode === 'register' ? 'new-password' : 'current-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Nhập mật khẩu (tối thiểu 4 ký tự)"
                className="w-full bg-transparent text-sm font-medium text-slate-900 outline-none placeholder:text-slate-400"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                aria-label={showPassword ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}
                className="text-slate-400 hover:text-slate-600 p-0.5"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          {errorMsg && (
            <div className="flex items-start gap-2 rounded-2xl border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
              <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="w-full flex items-center justify-center gap-2 rounded-2xl bg-teal-600 py-3 px-4 text-sm font-bold text-white shadow-md shadow-teal-600/20 hover:bg-teal-700 disabled:opacity-60 active:scale-[0.99] transition"
          >
            {submitting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Đang xác thực...
              </>
            ) : (
              <>
                <ShieldCheck className="w-4 h-4" />
                {mode === 'register' ? 'Tạo tài khoản & Vào làm việc' : 'Đăng nhập bàn làm việc'}
              </>
            )}
          </button>
        </form>
      </section>

      {/* Mở nhanh hồ sơ khách hàng mẫu */}
      <section className="rounded-3xl bg-white border border-slate-200/80 p-4 shadow-2xs space-y-2.5">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-bold text-slate-700 flex items-center gap-1.5">
            <Users className="w-3.5 h-3.5 text-slate-500" />
            Hoặc mở thẳng hồ sơ khách hàng mẫu ({demoAccounts.length})
          </h3>
        </div>
        {loadingDemo ? (
          <div className="h-12 rounded-2xl bg-slate-100 animate-pulse" />
        ) : (
          <div className="space-y-1.5">
            {featuredCustomers.map((demo) => (
              <button
                key={demo.account_id}
                type="button"
                disabled={Boolean(demoLoadingRole)}
                onClick={() => handleDemoCustomerLogin(demo.account_id)}
                className="w-full flex items-center justify-between gap-2 rounded-2xl border border-slate-100 bg-slate-50/70 hover:bg-slate-100 px-3 py-2 text-left transition"
              >
                <div className="min-w-0">
                  <p className="text-xs font-bold text-slate-800 truncate">{demo.display_name}</p>
                  <p className="text-[11px] text-slate-500 truncate">{demo.subtitle}</p>
                </div>
                <span className="text-[11px] font-bold text-teal-700 shrink-0">Mở hồ sơ →</span>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
