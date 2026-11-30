// Plain-assert checks for the two pure modules. Run: npm run check
import assert from 'node:assert/strict'
import { formatDay, formatInr } from './format.js'
import { STRINGS } from './text.js'

assert.equal(formatInr(100000), '₹1,00,000')
assert.equal(formatInr('1200.00'), '₹1,200')
assert.equal(formatInr('1250.50'), '₹1,250.50')
assert.equal(formatDay('2026-11-24T10:00:00', 'en-IN'), 'Tuesday, 24 Nov')
const keys = Object.keys(STRINGS.en).sort()
for (const [lang, strings] of Object.entries(STRINGS)) {
  assert.deepEqual(Object.keys(strings).sort(), keys, `text.js: ${lang} keys differ from en`)
}
console.log('format and text checks passed')

// play(): one voice at a time. A fake Audio that never ends on its own, like a long reply.
const playing = []
globalThis.Audio = class { constructor() { this.paused = false; playing.push(this) } play() { return Promise.resolve() } pause() { this.paused = true } }
const { play, stopAudio } = await import('./api.js')
const fake = { mime: 'audio/wav', b64: '' }
let firstDone = false
play(fake).then(() => { firstDone = true })
const second = play(fake) // "Say that again" tapped while speaking
await Promise.resolve()
assert.ok(playing[0].paused && firstDone, 'a new play() must stop and resolve the old one')
assert.ok(!playing[1].paused)
stopAudio() // closing the dialog
await second
assert.ok(playing[1].paused, 'stopAudio() must stop the current voice')
console.log('audio checks passed')

// flushQueue(): a dead account's entry doesn't block others; removal is by id, so an entry queued meanwhile survives.
const store = {}
globalThis.localStorage = { getItem: k => store[k] ?? null, setItem: (k, v) => { store[k] = String(v) } }
const { flushQueue } = await import('./api.js')
const q = id => ({ kind: 'expenses', entry: { client_id: id }, token: id })
store.vm_queue = JSON.stringify([q('dead'), q('a')])
globalThis.fetch = async (_, opts) => {
  if (opts.headers.Authorization === 'Bearer dead') return { ok: false, status: 401 }
  store.vm_queue = JSON.stringify([...JSON.parse(store.vm_queue), q('late')]) // queued while 'a' was sending
  globalThis.fetch = async () => ({ ok: false, status: 503 }) // then the server goes down
  return { ok: true, status: 201, json: async () => ({}) }
}
await flushQueue()
assert.deepEqual(JSON.parse(store.vm_queue).map(x => x.entry.client_id), ['dead', 'late'])
console.log('queue checks passed')
