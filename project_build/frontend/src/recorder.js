// Records one utterance: starts at once, stops after ~1.5 s of quiet (Web Audio AnalyserNode). No holding the button.
// threshold is the calibration knob: raise it if room noise keeps recording going, lower it for soft voices.
export async function record({ silenceMs = 1500, noSpeechMs = 7000, maxMs = 15000, threshold = 12 } = {}) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  let ctx
  try {
    return begin(stream, ctx = new AudioContext(), { silenceMs, noSpeechMs, maxMs, threshold })
  } catch (err) { // e.g. no MediaRecorder: give the microphone back before the touch form opens
    stream.getTracks().forEach(tr => tr.stop())
    ctx?.close()
    throw err
  }
}

function begin(stream, ctx, { silenceMs, noSpeechMs, maxMs, threshold }) {
  const rec = new MediaRecorder(stream)
  const chunks = []
  rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data) }
  const analyser = ctx.createAnalyser()
  analyser.fftSize = 2048
  ctx.createMediaStreamSource(stream).connect(analyser)
  const buf = new Uint8Array(analyser.fftSize)
  const start = performance.now()
  let lastSound = start
  let heard = false

  const done = new Promise(resolve => {
    rec.onstop = () => {
      stream.getTracks().forEach(tr => tr.stop())
      ctx.close()
      navigator.vibrate?.(60)
      resolve({ blob: new Blob(chunks, { type: rec.mimeType || 'audio/webm' }), heard })
    }
  })
  const tick = () => {
    if (rec.state !== 'recording') return
    analyser.getByteTimeDomainData(buf)
    let peak = 0
    for (const v of buf) peak = Math.max(peak, Math.abs(v - 128))
    const now = performance.now()
    if (peak > threshold) { lastSound = now; heard = true }
    if ((heard && now - lastSound > silenceMs) || (!heard && now - start > noSpeechMs) || now - start > maxMs) return rec.stop()
    setTimeout(tick, 50)
  }
  rec.start()
  navigator.vibrate?.(60)
  tick()
  return { done, stop: () => { if (rec.state === 'recording') rec.stop() } }
}
