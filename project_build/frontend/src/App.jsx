import { useEffect, useRef, useState } from 'react'
import { api, flushQueue, queuedCount, token } from './api.js'
import { t } from './text.js'
import FirstLaunch from './screens/FirstLaunch.jsx'
import Home from './screens/Home.jsx'
import People from './screens/People.jsx'
import History from './screens/History.jsx'
import Settings from './screens/Settings.jsx'
import FamilyView from './screens/FamilyView.jsx'
import VoiceFlow from './VoiceFlow.jsx'
import TouchForm from './TouchForm.jsx'

const TABS = [['home', '🏠'], ['people', '👥'], ['history', '📜'], ['settings', '⚙️']]

export default function App() {
  if (location.pathname.startsWith('/shared/')) return <FamilyView token={location.pathname.split('/')[2]} />
  return <MainApp />
}

function MainApp() {
  const [settings, setSettingsState] = useState(() => JSON.parse(localStorage.getItem('vm_settings') || 'null'))
  const settingsRef = useRef(settings)
  const [hasToken, setHasToken] = useState(!!token())
  const [tab, setTab] = useState('home')
  const [overlay, setOverlay] = useState(null) // {type: 'voice'} | {type: 'form', draft}
  const [online, setOnline] = useState(navigator.onLine)
  const [stub, setStub] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [settleDraft, setSettleDraft] = useState(null) // a voice settle-up handed to the People tab
  const bump = () => setRefresh(r => r + 1)

  const setSettings = s => { settingsRef.current = s; localStorage.setItem('vm_settings', JSON.stringify(s)); setSettingsState(s) }
  const loadSettings = () => api('/settings').then(setSettings).catch(err => {
    if (err.status === 401) {
      localStorage.removeItem('vm_token'); localStorage.removeItem('vm_settings')
      settingsRef.current = null; setHasToken(false); setSettingsState(null)
    }
  })

  useEffect(() => {
    if (hasToken) loadSettings()
    api('/health').then(h => setStub(h.stub)).catch(() => {})
    flushQueue().then(bump)
    const on = () => { setOnline(true); flushQueue().then(bump); if (token() && !settingsRef.current) loadSettings() }
    const off = () => setOnline(false)
    addEventListener('online', on)
    addEventListener('offline', off)
    const retry = setInterval(() => { if (queuedCount()) flushQueue().then(bump) }, 30000) // the server may come back without an 'online' event
    return () => { removeEventListener('online', on); removeEventListener('offline', off); clearInterval(retry) }
  }, [])

  if (!hasToken) return <FirstLaunch onDone={() => { setHasToken(true); loadSettings() }} />
  if (!settings) return <div className="app"><div className="screen"><p>…</p><button className="big" onClick={loadSettings}>Try again</button></div></div>

  const lang = settings.language
  const done = () => { setOverlay(null); bump() }
  const openForm = draft => {
    if (draft?.kind === 'settlement') { setOverlay(null); setTab('people'); setSettleDraft(draft) } // settle-ups are entered on the People tab, pre-filled
    else setOverlay({ type: 'form', draft: draft || {} })
  }
  const talk = () => (online ? setOverlay({ type: 'voice' }) : openForm({}))

  return (
    <div className={`app shell size-${settings.text_size}`} lang={lang.slice(0, 2)}>
      <header className="topbar" inert={!!overlay}><span className="logo" aria-hidden>💸</span><span className="name">{t(lang, 'app_name')}</span></header>
      {!online && <p className="banner" role="status">{t(lang, 'offline')}</p>}
      <main inert={!!overlay}>
        {tab === 'home' && <Home lang={lang} refresh={refresh} onTalk={talk} onForm={() => openForm({})} />}
        {tab === 'people' && <People lang={lang} stub={stub} refresh={refresh} onChange={bump} draft={settleDraft} onDraftUsed={() => setSettleDraft(null)} />}
        {tab === 'history' && <History lang={lang} refresh={refresh} onChange={bump} />}
        {tab === 'settings' && <Settings settings={settings} onSave={setSettings} />}
      </main>
      <nav className="tabs" inert={!!overlay}>
        {TABS.map(([key, icon]) => (
          <button key={key} className={tab === key ? 'on' : ''} aria-current={tab === key ? 'page' : undefined} onClick={() => setTab(key)}>
            <span aria-hidden>{icon}</span>{t(lang, 'tab_' + key)}
          </button>
        ))}
      </nav>
      {overlay?.type === 'voice' && <VoiceFlow lang={lang} stub={stub} onClose={done} onForm={openForm} />}
      {overlay?.type === 'form' && <TouchForm lang={lang} draft={overlay.draft} onClose={done} />}
    </div>
  )
}
