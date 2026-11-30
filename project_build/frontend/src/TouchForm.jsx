import { useEffect, useRef, useState } from 'react'
import { api, saveEntry } from './api.js'
import { formatInr } from './format.js'
import { t } from './text.js'
import { CAT_ICON } from './Entry.jsx'

const CATS = ['food', 'travel', 'bills', 'health', 'shopping', 'other']

// Backup path: one question per screen. Amount -> Category -> With someone? -> Who paid? -> How to share -> Check.
export default function TouchForm({ lang, draft = {}, onClose }) {
  const [f, setF] = useState({
    amount: draft.amount ? String(Number(draft.amount)) : '',
    category: draft.category || null, item: draft.item || null, shop: draft.shop || null,
    person: draft.person || null, paid_by: draft.paid_by || 'me', split: draft.split === 'full' ? 'full' : 'equal',
  })
  const [step, setStep] = useState('amount')
  const [people, setPeople] = useState([])
  const [newName, setNewName] = useState('')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const saving = useRef(false)
  const overlay = useRef(null)
  const alive = useRef(true)
  const timer = useRef(null)
  useEffect(() => { overlay.current?.focus(); return () => { alive.current = false; clearTimeout(timer.current) } }, [])
  useEffect(() => { api('/people').then(setPeople).catch(() => {}) }, [])

  const set = patch => setF(x => ({ ...x, ...patch }))
  const changedAt = useRef(0) // a double tap on Next must not also pick the tile that appears under the finger
  const go = s => { setMsg(null); changedAt.current = performance.now(); setStep(s) }
  const amount = Number(f.amount)
  const name = f.person
  const fullLabel = () => (f.paid_by === 'me' ? t(lang, 'split_full_they', { name }) : t(lang, 'split_full_me'))

  async function save() {
    if (saving.current) return
    saving.current = true; setBusy(true)
    const entry = {
      amount: amount.toFixed(2), category: f.category || 'other', item: f.item, shop: f.shop,
      person_name: name, paid_by: name ? f.paid_by : 'me', split: name ? f.split : 'none',
      spoken_text: draft.spoken_text || null, input_method: draft.spoken_text ? 'voice' : 'touch',
    }
    try {
      const r = await saveEntry('expenses', entry)
      if (!alive.current) return // cancelled meanwhile: don't close whatever is open now
      setMsg(t(lang, r.queued ? 'offline_saved' : 'saved')); setStep('done')
      timer.current = setTimeout(onClose, 2500)
    } catch { if (alive.current) { saving.current = false; setBusy(false); setMsg(t(lang, 'could_not_save')) } }
  }

  let body
  if (step === 'amount') body = <>
    <label>{t(lang, 'form_amount')}
      <input inputMode="decimal" autoFocus value={f.amount} onChange={e => set({ amount: e.target.value.replace(/[^\d.]/g, '').match(/^\d*\.?\d{0,2}/)[0] })} />
    </label>
    <button className="big primary" onClick={() => (amount > 0 ? go('category') : setMsg(t(lang, 'enter_amount')))}>{t(lang, 'next')} ➡️</button>
  </>
  else if (step === 'category') body = <>
    <h2>{t(lang, 'form_category')}</h2>
    <div className="tiles">{CATS.map(c => (
      <button key={c} className={f.category === c ? 'on' : ''} onClick={() => { set({ category: c, item: c === f.category ? f.item : null }); go('with') }}>
        <span aria-hidden>{CAT_ICON[c]}</span>{t(lang, 'cat_' + c)}
      </button>
    ))}</div>
  </>
  else if (step === 'with') body = <>
    <h2>{t(lang, 'form_with')}</h2>
    <button className="big" onClick={() => { set({ person: null }); go('check') }}>🙋 {t(lang, 'just_me')}</button>
    {people.map(p => <button key={p.id} className="big" onClick={() => { set({ person: p.name }); go('who') }}>👤 {p.name}</button>)}
    <label>{t(lang, 'new_name')}<input value={newName} maxLength={50} onChange={e => setNewName(e.target.value)} /></label>
    <button className="big" disabled={!newName.trim()} onClick={() => { set({ person: newName.trim() }); go('who') }}>{t(lang, 'next')} ➡️</button>
  </>
  else if (step === 'who') body = <>
    <h2>{t(lang, 'form_who_paid')}</h2>
    <button className="big" onClick={() => { set({ paid_by: 'me' }); go('split') }}>🙋 {t(lang, 'me')}</button>
    <button className="big" onClick={() => { set({ paid_by: 'them' }); go('split') }}>👤 {t(lang, 'they_did', { name })}</button>
  </>
  else if (step === 'split') body = <>
    <h2>{t(lang, 'form_split')}</h2>
    <button className="big" onClick={() => { set({ split: 'equal' }); go('check') }}>➗ {t(lang, 'split_equal')}</button>
    <button className="big" onClick={() => { set({ split: 'full' }); go('check') }}>💯 {fullLabel()}</button>
  </>
  else if (step === 'check') body = <>
    <h2>{t(lang, 'check_title')}</h2>
    <dl className="summary">
      <dt>{t(lang, 'summary_amount')}</dt><dd>{formatInr(amount)}</dd>
      <dt>{t(lang, 'summary_for')}</dt><dd>{CAT_ICON[f.category || 'other']} {f.item || t(lang, 'cat_' + (f.category || 'other'))}</dd>
      {name && <>
        <dt>{t(lang, 'summary_with')}</dt><dd>{name}</dd>
        <dt>{t(lang, 'summary_paid_by')}</dt><dd>{f.paid_by === 'me' ? t(lang, 'me') : t(lang, 'they_did', { name })}</dd>
        <dt>{t(lang, 'summary_split')}</dt><dd>{f.split === 'equal' ? t(lang, 'split_equal') : fullLabel()}</dd>
      </>}
    </dl>
    <button className="big primary" disabled={busy} onClick={() => (amount > 10000 ? go('big') : save())}>✅ {t(lang, 'yes_save')}</button>
    <button className="big" onClick={() => go('amount')}>✏️ {t(lang, 'change')}</button>
  </>
  else if (step === 'big') body = <>
    <h2>{t(lang, 'big_check', { amount: formatInr(amount) })}</h2>
    <button className="big primary" disabled={busy} onClick={save}>✅ {t(lang, 'yes')}</button>
    <button className="big" onClick={() => go('amount')}>✏️ {t(lang, 'no')}</button>
  </>
  else body = <p className="reply" role="status">{msg}</p>

  return (
    <div ref={overlay} tabIndex={-1} className="overlay" role="dialog" aria-modal="true" aria-label={t(lang, 'use_buttons')}>
      <div className="screen" onClickCapture={e => { if (performance.now() - changedAt.current < 400) { e.stopPropagation(); e.preventDefault() } }}>
        {body}
        {msg && step !== 'done' && <p className="error" role="alert">{msg}</p>}
        {step !== 'done' && <button className="big cancel" onClick={onClose}>{t(lang, 'cancel')}</button>}
      </div>
    </div>
  )
}
