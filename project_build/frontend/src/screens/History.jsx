import { useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { t } from '../text.js'
import Entry from '../Entry.jsx'

export default function History({ lang, refresh, onChange }) {
  const [items, setItems] = useState(null)
  const [failed, setFailed] = useState(null) // text key of the last error, or null
  const [asking, setAsking] = useState(null)
  const deleting = useRef(false)
  useEffect(() => { api('/history').then(x => { setItems(x); setFailed(null) }).catch(() => setFailed('could_not_load')) }, [refresh])

  if (asking) return ( // big in-app confirmation, never the browser's confirm()
    <div className="screen">
      <h1>{t(lang, 'delete_confirm')}</h1>
      <ul className="entries"><Entry e={asking} lang={lang} /></ul>
      <button className="big danger" onClick={async () => {
        if (deleting.current) return // double tap: one delete only
        deleting.current = true
        try {
          await api(`/${asking.kind}s/${asking.id}`, { method: 'DELETE' })
          onChange() // reloads the list
        } catch { setFailed('went_wrong') } // nothing changed, so no reload to hide this
        deleting.current = false
        setAsking(null)
      }}>🗑️ {t(lang, 'yes_delete')}</button>
      <button className="big" onClick={() => setAsking(null)}>{t(lang, 'keep_it')}</button>
    </div>
  )
  return (
    <div className="screen">
      <h1>{t(lang, 'tab_history')}</h1>
      {failed && <p className="error" role="alert">{t(lang, failed)}</p>}
      {items?.length === 0 && <p>{t(lang, 'history_empty')}</p>}
      <ul className="entries">
        {items?.map(e => (
          <Entry key={e.kind + e.id} e={e} lang={lang}>
            <button className="small danger" onClick={() => setAsking(e)}>🗑️ {t(lang, 'delete')}</button>
          </Entry>
        ))}
      </ul>
    </div>
  )
}
