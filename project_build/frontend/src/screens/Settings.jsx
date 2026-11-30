import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { LANGS, t } from '../text.js'

let pending = Promise.resolve() // settings changes go to the server one at a time, in tap order

export default function Settings({ settings, onSave }) {
  const lang = settings.language
  const [link, setLink] = useState(null)
  const [copied, setCopied] = useState(false)
  useEffect(() => { api('/helper-link').then(r => setLink(r.token)).catch(() => {}) }, [])
  const put = patch => (pending = pending.then(() => api('/settings', { method: 'PUT', body: patch }).then(onSave).catch(() => {})))
  const url = link && `${location.origin}/shared/${link}`
  const pick = (value, current) => (value === current ? 'on' : '')
  return (
    <div className="screen settings">
      <h1>{t(lang, 'tab_settings')}</h1>
      <section className="card">
        <h2>{t(lang, 'language')}</h2>
        <div className="choices">{LANGS.map(([code, name]) => (
          <button key={code} lang={code.slice(0, 2)} className={pick(code, lang)} onClick={() => put({ language: code })}>{name}</button>
        ))}</div>
      </section>
      <section className="card">
        <h2>{t(lang, 'speech_speed')}</h2>
        <div className="choices">{[[0.7, 'slower'], [0.85, 'normal'], [1.0, 'faster']].map(([v, key]) => (
          <button key={key} className={pick(v, settings.speech_rate)} onClick={() => put({ speech_rate: v })}>{t(lang, key)}</button>
        ))}</div>
      </section>
      <section className="card">
        <h2>{t(lang, 'text_size')}</h2>
        <div className="choices">{['large', 'extra-large'].map(v => (
          <button key={v} className={pick(v, settings.text_size)} onClick={() => put({ text_size: v })}>{t(lang, v)}</button>
        ))}</div>
      </section>
      <section className="card">
        <h2>{t(lang, 'reminder')}</h2>
        <label>{t(lang, 'reminder_day')}
          <select value={settings.reminder_day ?? ''} onChange={e => put({ reminder_day: e.target.value ? Number(e.target.value) : null })}>
            <option value="">{t(lang, 'off')}</option>
            {Array.from({ length: 28 }, (_, i) => i + 1).map(d => <option key={d} value={d}>{d}</option>)}
          </select>
        </label>
      </section>
      <section className="card">
        <h2>{t(lang, 'family_link')}</h2>
        <p>{t(lang, 'family_explain')}</p>
        {link ? (
          <>
            <p className="url">{url}</p>
            <button className="big" onClick={async () => { await navigator.clipboard.writeText(url); setCopied(true) }}>📋 {t(lang, copied ? 'copied' : 'copy')}</button>
            {navigator.share && <button className="big" onClick={() => navigator.share({ url }).catch(() => {})}>📤 {t(lang, 'share')}</button>}
            <button className="big danger" onClick={async () => { await api('/helper-link', { method: 'DELETE' }); setLink(null); setCopied(false) }}>⛔ {t(lang, 'turn_off')}</button>
          </>
        ) : (
          <button className="big" onClick={async () => setLink((await api('/helper-link', { method: 'POST' })).token)}>➕ {t(lang, 'create_link')}</button>
        )}
      </section>
    </div>
  )
}
