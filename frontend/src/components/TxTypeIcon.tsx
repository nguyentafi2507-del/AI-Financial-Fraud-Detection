import {
  ArrowDownLeft,
  ArrowUpRight,
  Banknote,
  CreditCard,
  ShoppingBag,
} from 'lucide-react'
import type { TransactionType } from '../types/api'

interface TxTypeIconProps {
  type: TransactionType
  size?: 'sm' | 'md'
}

export function TxTypeIcon({ type, size = 'md' }: TxTypeIconProps) {
  const box = size === 'sm' ? 'w-9 h-9 rounded-xl' : 'w-11 h-11 rounded-2xl'
  const icon = size === 'sm' ? 'w-4 h-4' : 'w-5 h-5'

  switch (type) {
    case 'TRANSFER':
      return (
        <div className={`${box} bg-sky-50 text-sky-600 flex items-center justify-center shrink-0`}>
          <ArrowUpRight className={icon} />
        </div>
      )
    case 'PAYMENT':
      return (
        <div className={`${box} bg-indigo-50 text-indigo-600 flex items-center justify-center shrink-0`}>
          <ShoppingBag className={icon} />
        </div>
      )
    case 'CASH_OUT':
      return (
        <div className={`${box} bg-amber-50 text-amber-600 flex items-center justify-center shrink-0`}>
          <Banknote className={icon} />
        </div>
      )
    case 'CASH_IN':
      return (
        <div className={`${box} bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0`}>
          <ArrowDownLeft className={icon} />
        </div>
      )
    default:
      return (
        <div className={`${box} bg-slate-100 text-slate-600 flex items-center justify-center shrink-0`}>
          <CreditCard className={icon} />
        </div>
      )
  }
}
