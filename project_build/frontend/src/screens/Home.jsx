import { useEffect, useState } from 'react'
import { api, speak } from '../api.js'
import { formatInr } from '../format.js'
import { t } from '../text.js'
import Entry from '../Entry.jsx'

export default function Home({ lang, refresh, onTalk, onForm }) {
  const [data, setData] = useState(null)
  const [failed, setFailed] = useState(false)
  const [people, setPeople] = useState([])
  const [n, setN] = useState(0)
  useEffect(() => {
    api('/home').then(d => {
      if (d.reminder) sessionStorage.setItem('vm_reminder', d.reminder) // the server sends it once a month; keep it for this visit
      setData(d); setFailed(false)
    }).catch(() => setFailed(true))
    api('/people').then(setPeople).catch(() => {}) // only for the two totals; the tiles hide if this fails
  }, [refresh])
  useEffect(() => { const id = setInterval(() => setN(i => i + 1), 4000); return () => clearInterval(id) }, [])
  const reminder = data?.reminder || sessionStorage.getItem('vm_reminder')
  const examples = t(lang, 'examples')
  const sum = sign => people.reduce((a, p) => a + Math.max(0, sign * Number(p.balance)), 0)
  return (
    <div className="screen home">
      <div className="hero">
        <h1 className="sentence">{data ? data.sentence : failed ? t(lang, 'could_not_load') : '…'}</h1>
        {people.length > 0 && (
          <div className="stats">
            <div className="stat"><strong className="neg">{formatInr(sum(-1))}</strong><span>{t(lang, 'you_owe_total')}</span></div>
            <div className="stat"><strong className="pos">{formatInr(sum(1))}</strong><span>{t(lang, 'owed_to_you')}</span></div>
          </div>
        )}
      </div>
      {reminder && (
        <div className="card reminder" role="status">
          <p>🔔 {reminder}</p>
          <button onClick={() => speak(reminder, lang)}>🔊 {t(lang, 'hear_it')}</button>
        </div>
      )}
      <div className="talk-area">
        <button className="talk" onClick={onTalk}><span aria-hidden>🎤</span>{t(lang, 'tap_talk')}</button>
        <p className="example">{t(lang, 'try')} “{examples[n % examples.length]}”</p>
        <button className="link" onClick={onForm}>✍️ {t(lang, 'use_buttons')}</button>
      </div>
      {data?.recent?.length > 0 && <>
        <h2 className="section-title">{t(lang, 'recent')}</h2>
        <ul className="entries">{data.recent.map(e => <Entry key={e.kind + e.id} e={e} lang={lang} />)}</ul>
      </>}
    </div>
  )
}
