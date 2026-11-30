import { useEffect, useRef, useState } from 'react'
import { api, saveEntry, stopAudio } from '../api.js'
import { record } from '../recorder.js'
import { formatInr } from '../format.js'
import { t } from '../text.js'
import Entry, { balanceLabel } from '../Entry.jsx'

export default function People({ lang, stub, refresh, onChange, draft, onDraftUsed }) {
  const [people, setPeople] = useState(null)
  const [name, setName] = useState('')
  const [error, setError] = useState(null) // text key
  const [settling, setSettling] = useState(null)
  const [viewing, setViewing] = useState(null)
  const [hearing, setHearing] = useState(false)
  const rec = useRef(null) // the name recording; a second tap stops it early
  const busy = useRef(false)
  useEffect(() => () => rec.current?.stop(), [])
  useEffect(() => {
    api('/people').then(list => {
      setPeople(list)
      const p = draft && list.find(x => x.name === draft.person)
      if (p) setSettling({ ...p, draft }) // came from voice: open their settle-up with what was said
      if (draft) onDraftUsed()
    }).catch(() => {})
  }, [refresh, draft])

  if (settling) return <SettleForm lang={lang} person={settling} onClose={() => { setSettling(null); onChange() }} />
  if (viewing) return <PersonView lang={lang} person={viewing} onBack={() => setViewing(null)} onSettle={() => { setSettling(viewing); setViewing(null) }} />
  const sayName = async () => {
    if (busy.current) return rec.current?.stop()
    busy.current = true; setError(null); stopAudio()
    try {
      rec.current = await record(); setHearing(true)
      const { blob, heard } = await rec.current.done
      rec.current = null; setHearing(false)
      if (!heard) throw new Error('quiet')
      const form = new FormData()
      form.append('audio', blob, 'name.webm')
      const { text } = await api('/transcribe', { method: 'POST', form })
      const clean = (text || '').replace(/[.,!?।]+$/u, '').trim().slice(0, 50) // speech-to-text adds a full stop
      if (!clean) throw new Error('empty')
      setName(clean) // shown in the box: the user checks it and taps Add
    } catch { rec.current = null; setHearing(false); setError('name_not_heard') }
    busy.current = false
  }
  const add = async e => {
    e.preventDefault()
    if (!name.trim()) return
    setError(null)
    try { await api('/people', { method: 'POST', body: { name: name.trim() } }) } catch (err) {
      if (err.status !== 409) { setError('could_not_save'); return }
    }
    setName(''); onChange()
  }
  return (
    <div className="screen">
      <h1>{t(lang, 'tab_people')}</h1>
      {people?.length === 0 && <p>{t(lang, 'no_people')}</p>}
      <ul className="people">
        {people?.map(p => {
          const [icon, label, cls] = balanceLabel(p.balance, lang)
          return (
            <li key={p.id}>
              <span className="avatar" aria-hidden>{[...p.name][0].toUpperCase()}</span>
              <div className="who">
                <strong>{p.name}</strong>
                <span className={cls}><span aria-hidden>{icon}</span> {label}</span>
              </div>
              <div className="row2">
                <button onClick={() => setViewing(p)}>📋 {t(lang, 'details')}</button>
                <button onClick={() => setSettling(p)}>🤝 {t(lang, 'paid_back')}</button>
              </div>
            </li>
          )
        })}
      </ul>
      <form onSubmit={add} className="screen" style={{ padding: 0 }}>
        <label>{t(lang, 'add_person')}<input value={name} maxLength={50} onChange={e => setName(e.target.value)} /></label>
        <div className="row2">
          {!stub && <button type="button" className={`big ${hearing ? 'primary' : ''}`} onClick={sayName}>🎤 {t(lang, hearing ? 'listening' : 'say_name')}</button>}
          <button className="big">➕ {t(lang, 'add')}</button>
        </div>
        {error && <p className="error" role="alert">{t(lang, error)}</p>}
      </form>
    </div>
  )
}

function SettleForm({ lang, person, onClose }) {
  const balance = Number(person.balance)
  const said = person.draft || {}
  const [direction, setDirection] = useState(said.direction || (balance < 0 ? 'i_paid_them' : 'they_paid_me'))
  const [amount, setAmount] = useState(said.amount ? String(Number(said.amount)) : balance ? String(Math.abs(balance)) : '')
  const [reason, setReason] = useState(said.item || '')
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const [big, setBig] = useState(false)
  const saving = useRef(false)
  const alive = useRef(true)
  const timer = useRef(null)
  useEffect(() => () => { alive.current = false; clearTimeout(timer.current) }, [])
  const save = async (confirmed = false) => {
    if (saving.current) return
    const a = Number(amount)
    if (!(a > 0)) return setMsg(t(lang, 'enter_amount'))
    if (a > 10000 && !confirmed) { setMsg(null); return setBig(true) }
    saving.current = true; setBusy(true)
    try {
      const r = await saveEntry('settlements', { person_id: person.id, amount: a.toFixed(2), direction, item: reason.trim() || null, input_method: said.spoken_text ? 'voice' : 'touch', spoken_text: said.spoken_text || null })
      if (!alive.current) return // cancelled meanwhile: don't close whatever is open now
      if (r.queued) { setMsg(t(lang, 'offline_saved')); timer.current = setTimeout(onClose, 2500) } else onClose()
    } catch { if (alive.current) { saving.current = false; setBusy(false); setMsg(t(lang, 'could_not_save')) } }
  }
  return (
    <div className="screen">
      <h1>🤝 {person.name}</h1>
      {big ? <>
        <h2>{t(lang, 'big_check', { amount: formatInr(Number(amount)) })}</h2>
        {msg && <p className="error" role="alert">{msg}</p>}
        <button className="big primary" disabled={busy} onClick={() => save(true)}>✅ {t(lang, 'yes')}</button>
        <button className="big" onClick={() => { setBig(false); setMsg(null) }}>✏️ {t(lang, 'no')}</button>
      </> : <>
      <div className="choices">
        <button className={direction === 'they_paid_me' ? 'on' : ''} onClick={() => setDirection('they_paid_me')}>{t(lang, 'they_paid_me', { name: person.name })}</button>
        <button className={direction === 'i_paid_them' ? 'on' : ''} onClick={() => setDirection('i_paid_them')}>{t(lang, 'i_paid_them', { name: person.name })}</button>
      </div>
      <label>{t(lang, 'form_amount')}<input inputMode="decimal" value={amount} onChange={e => setAmount(e.target.value.replace(/[^\d.]/g, '').match(/^\d*\.?\d{0,2}/)[0])} /></label>
      <label>{t(lang, 'form_reason')}<input value={reason} maxLength={60} onChange={e => setReason(e.target.value)} /></label>
      {msg && <p className="error" role="alert">{msg}</p>}
      <button className="big primary" disabled={busy} onClick={() => save()}>✅ {t(lang, 'save')}</button>
      </>}
      <button className="big cancel" onClick={onClose}>{t(lang, 'cancel')}</button>
    </div>
  )
}

function PersonView({ lang, person, onBack, onSettle }) {
  const [items, setItems] = useState(null)
  useEffect(() => { api(`/history?person_id=${person.id}`).then(setItems).catch(() => setItems([])) }, [person.id])
  const [icon, label, cls] = balanceLabel(person.balance, lang)
  return (
    <div className="screen">
      <div className="person-head">
        <span className="avatar" aria-hidden>{[...person.name][0].toUpperCase()}</span>
        <div className="who"><h1>{person.name}</h1><span className={cls}><span aria-hidden>{icon}</span> {label}</span></div>
      </div>
      <button className="big primary" onClick={onSettle}>🤝 {t(lang, 'paid_back')}</button>
      {items?.length === 0 && <p>{t(lang, 'person_empty', { name: person.name })}</p>}
      <ul className="entries">
        {items?.map(e => {
          // what this entry did to the balance, like SplitSync's "Ravi owes you ₹250"
          const effect = e.kind === 'expense' && balanceLabel(e.paid_by === 'me' ? e.amount - e.my_share : -e.my_share, lang)
          return (
            <Entry key={e.kind + e.id} e={e} lang={lang}>
              {effect && <span className={`effect ${effect[2]}`}><span aria-hidden>{effect[0]}</span> {effect[1]}</span>}
            </Entry>
          )
        })}
      </ul>
      <button className="big cancel" onClick={onBack}>⬅️ {t(lang, 'back')}</button>
    </div>
  )
}
