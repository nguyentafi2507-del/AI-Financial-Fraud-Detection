import { ArrowDownRight, ArrowUpRight, Sparkles } from 'lucide-react'
import type { FeatureContributionItem } from '../types/api'

interface ShapBarsProps {
  contributions: FeatureContributionItem[]
  title?: string
}

export function ShapBars({
  contributions,
  title = 'Yếu tố ảnh hưởng mạnh nhất tới điểm AI (TreeSHAP)',
}: ShapBarsProps) {
  if (!contributions || contributions.length === 0) {
    return null
  }

  const maxAbs = Math.max(...contributions.map((c) => Math.abs(c.shap_value)), 0.01)

  return (
    <section className="rounded-3xl bg-white border border-slate-200/70 p-4 shadow-2xs space-y-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-extrabold text-slate-900 flex items-center gap-1.5">
          <Sparkles className="w-3.5 h-3.5 text-teal-600" />
          {title}
        </h3>
        <div className="flex items-center gap-2 text-[10px] font-semibold">
          <span className="inline-flex items-center gap-1 text-rose-600">
            <span className="w-2 h-2 rounded-full bg-rose-500" />
            Tăng rủi ro
          </span>
          <span className="inline-flex items-center gap-1 text-emerald-600">
            <span className="w-2 h-2 rounded-full bg-emerald-500" />
            Giảm rủi ro
          </span>
        </div>
      </div>

      <div className="space-y-2.5">
        {contributions.map((item) => {
          const isRiskUp = item.shap_value >= 0
          const widthPct = Math.max(Math.round((Math.abs(item.shap_value) / maxAbs) * 100), 6)
          return (
            <div key={item.feature} className="space-y-1">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="font-semibold text-slate-800 truncate">{item.label_vi}</span>
                <span
                  className={`inline-flex items-center gap-0.5 font-extrabold tabular-nums shrink-0 ${
                    isRiskUp ? 'text-rose-600' : 'text-emerald-600'
                  }`}
                >
                  {isRiskUp ? (
                    <ArrowUpRight className="w-3.5 h-3.5" />
                  ) : (
                    <ArrowDownRight className="w-3.5 h-3.5" />
                  )}
                  {item.shap_value > 0 ? `+${item.shap_value.toFixed(2)}` : item.shap_value.toFixed(2)}
                </span>
              </div>
              <div className="h-2 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full transition-all duration-500 ${
                    isRiskUp ? 'bg-rose-500' : 'bg-emerald-500'
                  }`}
                  style={{ width: `${widthPct}%` }}
                />
              </div>
              <p className="text-[11px] text-slate-500 leading-snug">{item.summary_vi}</p>
            </div>
          )
        })}
      </div>
    </section>
  )
}
