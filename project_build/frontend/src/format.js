// Ported from SplitSync utils.js: Indian ₹ grouping and real dates (never "3d ago").
export function formatInr(amount) {
  const n = Number(amount)
  return '₹' + n.toLocaleString('en-IN', { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 })
}

export function formatDay(iso, lang = 'en-IN') {
  return new Date(iso).toLocaleDateString(lang, { weekday: 'long', day: 'numeric', month: 'short' })
}
