import { useEffect, useRef, useState } from 'react'
import { api, play, saveEntry, stopAudio } from './api.js'
import { record } from './recorder.js'
import { t } from './text.js'

// Full-screen voice conversation. The server is stateless: this component keeps the draft
// and follows `next` from /api/voice. In stub mode a text box replaces the microphone.
export default function VoiceFlow({ lang, stub, onClose, onForm }) {
  const [phase, setPhase] = useState('start')
  const [mic, setMic] = useState(false)
  const [reply, setReply] = useState('')
  const [choices, setChoices] = useState([])
  const [typed, setTyped] = useState('')
  const s = useRef({ draft: {}, expect: 'anything', tries: 0, lastAsk: null, audio: null, bigText: null,
                     saved: null, rec: null, turn: 0, closed: false, saving: false, phase: 'start', prev: 'start' }).current
  const timer = useRef(null)
  const overlay = useRef(null)

  useEffect(() => {
    overlay.current?.focus()
    listen()
    return () => { s.closed = true; s.turn++; s.rec?.stop(); clearTimeout(timer.current); stopAudio() }
  }, [])

  const changedAt = useRef(0) // a double tap must not land on the button that just appeared under the finger
  const go = p => { s.phase = p; changedAt.current = performance.now(); setPhase(p) }
  const speakThen = next => {
    const turn = s.turn
    return play(s.audio).then(() => { if (!s.closed && s.turn === turn && next) next() })
  }

  async function listen(fromUser = false) {
    if (fromUser) clearTimeout(timer.current)
    stopAudio() // never record our own voice
    const my = ++s.turn
    setMic(true)
    if (stub) return // the typed form below sends instead
    s.rec = null // until this turn's recorder is ready, the stop button cancels the turn instead
    try {
      const rec = await record()
      if (my !== s.turn) return rec.stop()
      s.rec = rec
      const { blob, heard } = await rec.done
      if (my !== s.turn || s.closed) return
      setMic(false)
      if (heard) send(blob)
      else { s.audio = null; failTry(t(lang, 'not_heard')) }
    } catch {
      if (my === s.turn && !s.closed) { setMic(false); onForm(s.draft) } // no microphone: use the touch form
    }
  }
  function stopListening() { s.turn++; s.rec?.stop(); s.rec = null; setMic(false) }

  function sendTyped(e) {
    e.preventDefault()
    if (!typed.trim()) return
    s.turn++; setMic(false)
    send(new Blob([typed.trim()], { type: 'text/plain' }))
    setTyped('')
  }

  async function send(blob) {
    clearTimeout(timer.current)
    s.prev = s.phase
    go('thinking')
    const form = new FormData()
    form.append('audio', blob, stub ? 'typed.txt' : 'speech.webm')
    form.append('draft', JSON.stringify(s.draft))
    form.append('expect', s.expect)
    try { handle(await api('/voice', { method: 'POST', form })) }
    catch (err) { setReply(t(lang, err.status ? 'went_wrong' : 'offline')); go('error') }
  }

  function failTry(text) {
    s.tries += 1
    if (s.tries >= 2) return onForm(s.draft) // two failed tries: the touch form, with what we understood
    setReply(text); go('retry'); speakThen(listen)
  }

  function handle(res) {
    if (s.closed) return
    if (res.next === 'repeat') { go(s.prev); return replay() }
    if (res.next === 'undo') return undo()
    if (res.draft) s.draft = res.draft
    if (res.next === 'save') return yes()
    if (res.next === 'form') return onForm(s.draft)
    s.audio = res.reply_audio ? { b64: res.reply_audio, mime: res.reply_mime } : null
    if (res.next === 'retry') return failTry(res.reply_text)
    setReply(res.reply_text)
    if (res.next === 'ask') {
      if (s.lastAsk === res.expect && ++s.tries >= 2) return onForm(s.draft)
      s.lastAsk = res.expect; s.expect = res.expect; go('ask'); return speakThen(listen)
    }
    if (res.next === 'choose_person') { s.expect = 'person'; setChoices(res.choices); go('choose'); return speakThen(listen) }
    if (res.next === 'confirm') {
      s.expect = 'yes_no'; s.bigText = res.big_check_text; s.tries = 0; s.lastAsk = null
      go('confirm'); return speakThen(null) // no auto-listen: a stray "yes" nearby must not save. Tap YES or the mic.
    }
    s.expect = res.expect || 'anything'; go('answer'); speakThen(null) // 'answer' (a half-finished entry keeps its expect)
  }

  async function yes() {
    if (s.closed) return
    stopListening()
    if (Number(s.draft.amount) > 10000 && s.bigText && s.expect !== 'big_yes_no') { // big amounts: ask twice
      s.expect = 'big_yes_no'; s.audio = null
      setReply(s.bigText); go('big')
      try {
        const r = await api('/tts', { method: 'POST', body: { text: s.bigText, language: lang } })
        if (r.audio) s.audio = { b64: r.audio, mime: r.mime }
      } catch { /* the question is on screen */ }
      if (s.closed || s.phase !== 'big') return // a second "yes" tap already moved on to saving
      return speakThen(null) // same as confirm: wait for a tap
    }
    save()
  }

  async function save() {
    if (s.closed || s.saving) return // one save at a time (a tap and a spoken "yes" can race)
    s.saving = true
    stopListening()
    go('thinking')
    const d = s.draft
    const kind = d.kind === 'settlement' ? 'settlements' : 'expenses'
    const entry = kind === 'settlements'
      ? { amount: d.amount, person_name: d.person, direction: d.direction, item: d.item, spoken_text: d.spoken_text, input_method: 'voice' }
      : { amount: d.amount, category: d.category, item: d.item, shop: d.shop, person_name: d.person,
          paid_by: d.paid_by, split: d.split, spoken_text: d.spoken_text, input_method: 'voice' }
    try {
      const r = await saveEntry(kind, entry)
      if (s.closed) return // closed while saving: no timers, no screen updates
      s.saved = r.saved ? { kind, id: r.saved.id } : null
      s.draft = {}; s.expect = 'anything'; s.tries = 0; s.audio = null
      setReply(t(lang, r.queued ? 'offline_saved' : 'saved')); go('saved')
      timer.current = setTimeout(onClose, 15000)
      // No auto-listen here: background noise would replace "Saved" with "could not hear". Undo is a button; a new entry is a tap.
    } catch { if (!s.closed) { setReply(t(lang, 'could_not_save')); go('save_error') } } // the draft is kept
    finally { s.saving = false }
  }

  async function undo() {
    stopListening(); clearTimeout(timer.current)
    const saved = s.saved
    if (!saved) { setReply(t(lang, 'nothing_to_undo')); return go('answer') }
    s.saved = null; go('thinking') // a second tap finds nothing to send
    try {
      await api(`/${saved.kind}/${saved.id}`, { method: 'DELETE' })
      if (!s.closed) { setReply(t(lang, 'undone')); go('answer') }
    } catch { s.saved = saved; if (!s.closed) { setReply(t(lang, 'went_wrong')); go('error') } }
  }

  function choose(name) {
    stopListening(); go('thinking')
    s.draft = { ...s.draft, person: name, person_ok: true }
    api('/draft', { method: 'POST', body: { draft: s.draft } }).then(res => { if (s.closed) return; handle(res) }).catch(() => { if (!s.closed) onForm(s.draft) })
  }

  function replay() {
    stopListening()
    return speakThen(['ask', 'choose', 'retry'].includes(s.phase) ? listen : null)
  }

  const canReplay = s.audio && ['ask', 'choose', 'confirm', 'big', 'answer', 'retry'].includes(phase)
  return (
    <div ref={overlay} tabIndex={-1} className="overlay" role="dialog" aria-modal="true" aria-label={t(lang, 'tap_talk')}>
      <div className="screen" onClickCapture={e => { if (performance.now() - changedAt.current < 400) { e.stopPropagation(); e.preventDefault() } }}>
        <p className="reply" aria-live="polite">{phase === 'thinking' ? `⏳ ${t(lang, 'thinking')}` : reply}</p>
        {phase === 'choose' && <div className="choices">{choices.map(c => <button key={c} className="big" onClick={() => choose(c)}>👤 {c}</button>)}</div>}
        {(phase === 'confirm' || phase === 'big') && <>
          <button className="big primary" onClick={yes}>✅ {t(lang, 'yes_save')}</button>
          <button className="big" onClick={() => { stopListening(); onForm(s.draft) }}>✏️ {t(lang, 'no_change')}</button>
        </>}
        {phase === 'saved' && s.saved && <button className="big" onClick={undo}>↩️ {t(lang, 'undo')}</button>}
        {phase === 'save_error' && <button className="big primary" onClick={save}>🔁 {t(lang, 'try_again')}</button>}
        {canReplay && <button className="big" onClick={replay}>🔊 {t(lang, 'say_again')}</button>}
        {mic && stub && (
          <form className="screen" style={{ padding: 0 }} onSubmit={sendTyped}>
            <label>{t(lang, 'type_instead')}<input autoFocus value={typed} onChange={e => setTyped(e.target.value)} /></label>
            <button className="big primary">{t(lang, 'send')}</button>
          </form>
        )}
        {mic && !stub && <button className="mic on" onClick={() => (s.rec ? s.rec.stop() : stopListening())}><span className="ring" aria-hidden />🎤 {t(lang, 'listening')}</button>}
        {!mic && phase !== 'thinking' && <button className="mic" onClick={() => listen(true)}>🎤 {t(lang, 'tap_talk')}</button>}
        <button className="big cancel" onClick={() => { stopListening(); onClose() }}>{t(lang, 'close')}</button>
      </div>
    </div>
  )
}
