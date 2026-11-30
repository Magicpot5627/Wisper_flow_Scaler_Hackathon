import { formatDay, formatInr } from './format.js'
import { t } from './text.js'

export const CAT_ICON = { food: '🍚', travel: '🚌', bills: '💡', health: '💊', shopping: '🛍️', other: '📦' }

// Icon + words + colour class, never colour alone.
export function balanceLabel(balance, lang) {
  const b = Number(balance)
  if (b > 0) return ['⬇️', t(lang, 'owes_you', { amount: formatInr(b) }), 'pos']
  if (b < 0) return ['⬆️', t(lang, 'you_owe', { amount: formatInr(-b) }), 'neg']
  return ['✅', t(lang, 'settled'), '']
}

export default function Entry({ e, lang, children }) {
  const settlement = e.kind === 'settlement'
  const title = settlement
    ? t(lang, e.direction === 'they_paid_me' ? 'paid_you_back' : 'you_paid_back', { name: e.person })
    : (e.item || t(lang, 'cat_' + e.category)) + (e.shop ? ` · ${e.shop}` : '')
  const sub = settlement
    ? (e.item ? `“${e.item}”` : null) // the reason: "for dinner"
    : e.person ? t(lang, e.paid_by === 'me' ? 'with_name' : 'paid_by_name', { name: e.person }) : null
  return (
    <li className="entry">
      <span className="icon" aria-hidden>{settlement ? '🤝' : CAT_ICON[e.category]}</span>
      <div className="what">
        <strong>{title}</strong>
        {sub && <span>{sub}</span>}
        <span>{formatDay(e.date, lang)}</span>
      </div>
      <strong className="amount">{formatInr(e.amount)}</strong>
      {children}
    </li>
  )
}
