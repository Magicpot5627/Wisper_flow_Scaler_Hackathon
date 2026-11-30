import { useRef, useState } from 'react'
import { ensureGuest } from '../api.js'
import { LANGS, t } from '../text.js'

// Language first (each name in its own script), then one screen explaining the microphone. The guest account is silent.
export default function FirstLaunch({ onDone }) {
  const [lang, setLang] = useState(null)
  const [error, setError] = useState(false)
  const busy = useRef(false) // double tap would create two guest accounts

  if (!lang) return (
    <div className="app"><header className="topbar"><span className="logo" aria-hidden>💸</span><span className="name">{t('en-IN', 'app_name')}</span></header><div className="screen">
      <h1>{t('en-IN', 'choose_language')} · भाषा चुनें</h1>
      {LANGS.map(([code, name]) => (
        <button key={code} className="big" lang={code.slice(0, 2)}
          onClick={async () => {
            if (busy.current) return
            busy.current = true
            try { await ensureGuest(code); setLang(code) } catch { setError(true) } finally { busy.current = false }
          }}>{name}</button>
      ))}
      {error && <p className="error" role="alert">{t('en-IN', 'could_not_load')}</p>}
    </div></div>
  )

  const allow = async () => {
    try { (await navigator.mediaDevices.getUserMedia({ audio: true })).getTracks().forEach(tr => tr.stop()) } catch { /* buttons still work */ }
    onDone()
  }
  return (
    <div className="app" lang={lang.slice(0, 2)}><header className="topbar"><span className="logo" aria-hidden>💸</span><span className="name">{t(lang, 'app_name')}</span></header><div className="screen">
      <h1>🎤 {t(lang, 'mic_title')}</h1>
      <p>{t(lang, 'mic_explain')}</p>
      <button className="big primary" onClick={allow}>{t(lang, 'mic_allow')}</button>
      <button className="big" onClick={onDone}>{t(lang, 'mic_skip')}</button>
    </div></div>
  )
}
