// Talks to the backend (same origin, Vite proxies /api). Also the offline queue and audio playback.
const TOKEN = 'vm_token'
const QUEUE = 'vm_queue'

export const token = () => localStorage.getItem(TOKEN)

export async function api(path, { method = 'GET', body, form, authToken = token() } = {}) {
  const headers = {}
  if (authToken) headers.Authorization = `Bearer ${authToken}`
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const res = await fetch('/api' + path, {
    method, headers, body: form ?? (body !== undefined ? JSON.stringify(body) : undefined),
  })
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`)
    err.status = res.status
    throw err
  }
  if (res.status === 204) return null
  return res.json().catch(() => { // a reply arrived, so this is not "offline"
    const err = new Error('Bad reply from server')
    err.status = res.status
    throw err
  })
}

export async function ensureGuest(language) {
  if (token()) return
  const { token: newToken } = await api('/guest', { method: 'POST', body: { language } })
  localStorage.setItem(TOKEN, newToken)
}

const readQueue = () => JSON.parse(localStorage.getItem(QUEUE) || '[]')
const writeQueue = q => localStorage.setItem(QUEUE, JSON.stringify(q))

// ponytail: localStorage queue, not IndexedDB; fine for a handful of offline entries
export const queuedCount = () => readQueue().length

export async function saveEntry(kind, entry) {
  const stamped = { ...entry, client_id: entry.client_id || crypto.randomUUID(), [kind === 'settlements' ? 'settled_at' : 'spent_at']: new Date().toISOString() }
  const authToken = token()
  try {
    const saved = await api('/' + kind, { method: 'POST', body: stamped, authToken })
    if (queuedCount()) flushQueue() // the server is reachable again: send anything left from before
    return { saved }
  } catch (err) {
    if (err.status) throw err // the server answered with an error: show it
    writeQueue([...readQueue(), { kind, entry: stamped, token: authToken }]) // no connection: keep it on the phone
    return { queued: true }
  }
}

let flushing = false
export async function flushQueue() {
  if (flushing) return
  flushing = true
  try {
    for (const item of readQueue()) {
      try {
        await api('/' + item.kind, { method: 'POST', body: item.entry, authToken: item.token ?? token() })
      } catch (err) {
        if (err.status === 401) continue // that account is gone: keep the entry, but don't let it block the others
        if (err.status !== 422) return // offline, server down or rate-limited: keep it and retry later
        // 422: the entry itself is invalid, drop it so the queue cannot jam
      }
      // remove by id, not "the first one": another tab may have changed the queue meanwhile
      writeQueue(readQueue().filter(x => x.entry.client_id !== item.entry.client_id))
    }
  } finally {
    flushing = false
  }
}

// One voice at a time: a new play() or stopAudio() cuts off whatever is speaking (and resolves its promise).
let stopCurrent = null
let generation = 0 // bumped by stopAudio(), so a reply still downloading won't start speaking afterwards
export const stopAudio = () => { generation++; stopCurrent?.() }

export function play(audio) {
  stopAudio()
  return new Promise(resolve => {
    if (!audio) return resolve()
    const a = new Audio(`data:${audio.mime};base64,${audio.b64}`)
    const end = () => {
      a.onended = a.onerror = null
      a.pause()
      if (stopCurrent === end) stopCurrent = null
      resolve()
    }
    stopCurrent = end
    a.onended = a.onerror = end
    a.play().catch(end)
  })
}

export async function speak(text, language) {
  const my = generation
  try {
    const r = await api('/tts', { method: 'POST', body: { text, language } })
    if (my === generation) await play(r.audio ? { b64: r.audio, mime: r.mime } : null)
  } catch { /* text is already on screen */ }
}
