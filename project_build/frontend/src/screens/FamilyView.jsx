import { useEffect, useState } from 'react'
import Entry, { balanceLabel } from '../Entry.jsx'
import { t } from '../text.js'

// Read-only page for a trusted family member. No buttons that change anything.
export default function FamilyView({ token }) {
  const [d, setD] = useState(null)
  const [bad, setBad] = useState(false)
  useEffect(() => {
    fetch(`/api/shared/${token}`).then(r => (r.ok ? r.json() : Promise.reject(r))).then(setD).catch(() => setBad(true))
  }, [token])
  const lang = d?.language || 'en-IN'
  return (
    <div className="app" lang={lang.slice(0, 2)}><main><div className="screen">
      {bad ? <h1>{t(lang, 'link_broken')}</h1> : !d ? <p>…</p> : (
        <>
          <h1>{t(lang, 'family_title')}{d.name ? ` · ${d.name}` : ''}</h1>
          <p className="sentence">{d.sentence}</p>
          <h2>{t(lang, 'tab_people')}</h2>
          <ul className="people">{d.people.map(p => {
            const [icon, label, cls] = balanceLabel(p.balance, lang)
            return <li key={p.id}><strong>{p.name}</strong><span className={cls}><span aria-hidden>{icon}</span> {label}</span></li>
          })}</ul>
          <h2>{t(lang, 'tab_history')}</h2>
          <ul className="entries">{d.history.map(e => <Entry key={e.kind + e.id} e={e} lang={lang} />)}</ul>
        </>
      )}
    </div></main></div>
  )
}
