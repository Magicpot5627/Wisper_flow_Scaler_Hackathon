# Handoff: voice-first money tracker (as of 2026-11-30)

Read this first in a new session. Then read the spec and only the plan task you are working on.

## Where things are

| What | Path |
|---|---|
| Source of truth for the idea | `../The idea.docx` pages 2–5 (repo root) |
| Original handover / gameplan | `../gameplan.md` |
| Design spec (decisions + deviations) | `docs/superpowers/specs/2026-11-30-voice-money-tracker-design.md` |
| Implementation plan (13 tasks, full code) | `docs/superpowers/plans/2026-11-30-voice-money-tracker.md` |
| Backend (FastAPI + MySQL) | `backend/` (venv in `backend/.venv`) |
| Frontend (React + Vite) | `frontend/` (`node_modules` installed) |
| Secrets | `.env` (git-ignored; never print, never commit, never send to Codex/Gemini) |

All paths above are relative to `C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build\`.

## Rules the user set

- Everything we build lives in `project_build/`.
- **No git commits or pushes until the user says so.** The repo is a sparse checkout limited to the 4 planning files. At commit time, `/project_build/` must be added to the sparse rules. Ask first: widening the rules was blocked once.
- The user prefers delegating to their Codex (ChatGPT) and Antigravity (Gemini) helpers through the `subagents-chatgpt-gemini` skill:
  - Gemini for mechanical writing.
  - Codex `gpt-6.1-sol` for review and fixes.
  - Claude runs tests and makes the final call.
- Model for the app: `claude-opus-5-5` (the user's Max plan gives $100/month of API credit). Keep effort `low` and prompt caching on.

## Status

**Tasks 1–11: done, reviewed, verified in stub mode.**
- Backend: `85 passed, 1 skipped`. The skip is a date-dependent test that can't run on the 28th–31st.
- Frontend: `npm run check` and `npm run build` pass.
- A browser walkthrough covered every gameplan checklist item that works without real speech.

**Task 12 (real services): done.**
- ✅ `ANTHROPIC_API_KEY` is in `.env`. A live Claude check passed: Hinglish, Hindi, Tamil, Malayalam and English parse correctly, and answers come back in en/hi/ml.
- ✅ Prompt caching is on for the parse call: about $0.002 per voice command after the first in each 5 minutes.
- ✅ Stray `<thinking>`-style tags are stripped from answers.
- ✅ `SARVAM_API_KEY` added and `STUB_AI=0`. Sarvam text-to-speech returns audio/wav in en-IN, hi-IN and ml-IN (step 3 done).
- ✅ Step 5 failure paths (2026-11-30, done without spending credits):
  - Mic blocked (headless Chrome, `NotAllowedError`): Tap and talk opens the touch form; no `/api/voice` call.
  - Wrong Sarvam key and no Google key (second backend on :8001 with `SARVAM_API_KEY` overridden by an env var, temporary Vite on :5174, fake Chrome mic): Sarvam returns 403 for both speech-to-text and text-to-speech. `/api/voice` returns `retry` "Sorry, I could not hear that" with no audio, `/api/tts` returns `{audio: null}`, and there are no 500s. In the browser, the first failure shows the message, the second opens the touch form, and the form works.
  - Rate limit (stub backend on :8002): `/api/tts` calls 1–30 return 200 and call 31 returns 429.
- ✅ Step 4 (voice demo): the user tested it by voice on 2026-11-30. **Task 12 is done.**

**UI restyle (2026-11-30): done.** It uses the look of the old SplitSync app: the zip `whisperflow hackathon old app.zip` is in git at HEAD, hidden by the sparse checkout, and can be read with `git show HEAD:"whisperflow hackathon old app.zip"`.
- Palette: dark by default with teal `#00d4aa`, and a light theme when the system asks for one.
- Layout: a top bar with the app name, a home "hero" card with two tiles (you owe / owed to you, worked out on the phone from `/api/people`), a glowing talk button placed before Recent, soft cards, initial avatars on People, Settings sections as cards, and the selected choice shown as a teal outline plus ✓.
- Kept: the 20px body text, the 56px buttons and secondary text at 80% opacity.
- New `text.js` keys in all 5 languages: `app_name`, `you_owe_total`, `owed_to_you`, `recent`. The Indic strings still need a native speaker's check.
- `e2e.py` reads its base URL from the `E2E_BASE` variable (default `:5173`).

**After Task 13 (2026-11-30): user-requested features. Done and committed.**
- **A reason on settle-ups.** `settlements.item` stores the reason ("Ravi gave me 300 for dinner"). It is added on startup by an `ALTER` in `main.py` when missing. It is read back with `settle_they_for` / `settle_you_for`, shown in lists as “dinner”, and the touch settle form has an optional "What was it for?" box.
- **Person Details page** (like SplitSync). It uses `GET /api/history?person_id=` and shows each entry's reason and what it did to the balance.
- **Voice add-person.** `POST /api/transcribe` returns `{text}`. People has a 🎤 "Say the name" button: the name fills the box and the user taps Add. It is hidden in stub mode.
- **Responsive layout.**
  - 720px and wider: two-up lists, a 3-column choice grid, and dialogs as centred pop-ups.
  - 1024px and wider: a sidebar nav, the summary card and talk button side by side, and Settings in a grid.
  - The `.shell` class marks the main app.
- **Kannada (`kn-IN`) as the 6th language.** Gemini wrote the first draft, which Claude reviewed. The backend strings sit at the end of `templates.py` (`KN_T`, `KN_CATEGORY_WORDS`) and a test guards them. Kannada yes/no words are in `dialog.py`. It needs a native speaker's check.
- **Checks.** Backend: 90 passed. E2E: 25/25, including a new scenario for the settle reason and the Details page.
- **Restart needed.** The :8000 backend must be restarted to serve the new routes. Claude was not allowed to stop a server it did not start.

**Task 13 (phone tunnel): done.** The user tested it on a phone and it works. `vite.config.js` now has `allowedHosts: ['.trycloudflare.com']`. `npx --yes cloudflared tunnel --url http://localhost:5173` works, and the URL serves both the page and `/api`. The URL changes on every run. Next: the user tests on a phone (voice and the family link).



## How to run

```powershell
# backend (port 8000)
cd C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build\backend; .venv\Scripts\python -m uvicorn main:app --port 8000
# frontend (port 5173, proxies /api to 8000)
cd C:\Users\GaMeZ\Testing_Grounds\wispr_hackathon\project_build\frontend; npm run dev
# tests
cd ...\backend; .venv\Scripts\python -m pytest -q -p no:warnings
cd ...\frontend; npm run check; npm run build
# demo data: prints http://localhost:5173/#token=... (adds a new demo user each run)
cd ...\backend; .venv\Scripts\python seed.py
```

- Claude Code's background shells get killed when the PC is low on memory. If the servers die, ask the user to run them in their own PowerShell windows.
- MySQL: the user `voice` and the databases `voice_money` and `voice_money_test` exist. The password is only in `.env`.
- The tests drop and recreate tables in `voice_money_test` only; `conftest.py` refuses any database not ending in `_test`.
- In stub mode (`STUB_AI=1`) the voice screen shows a text box instead of the microphone, and an English-only regex parser stands in for Claude.

### Live Claude check script

To re-run the Claude check, run the snippet below as a `.py` file from `backend/` with `PYTHONIOENCODING=utf-8`. It costs about 2 cents.

```python
import os, sys; from datetime import date
os.environ["STUB_AI"] = "0"; os.environ.setdefault("SARVAM_API_KEY", "x")
import understand as u
print(u.parse("Ravi ne 500 diye for sabzi", ["Ravi"], date.today()))
print(u.write_answer("How much did I spend this month?", {"question": "spend_total", "from": "2026-11-01", "to": "2026-11-30", "category": None, "shop": None, "total": "6,200"}, "ml-IN"))
```

## Changes made after the plan was written

These are not in the plan's code. Keep them; tests cover the backend ones.

**Backend**
- `tests/conftest.py`: refuses a test database whose name doesn't end in `_test`.
- `money.similarity`: no divide-by-zero on two different one-letter names.
- `main.py`:
  - `ExpenseIn.split` defaults to `None`. Omitted plus a person means `equal`; an explicit `"none"` is kept.
  - Blank person names are rejected.
  - `client_id` is accepted on expenses and settlements, so saves are idempotent: each table has a unique (`user_id`, `client_id`).
- `templates.py`:
  - Three Malayalam strings had Tamil letters (Gemini's copying error); they are fixed, and a test guards against it.
  - New key `ask_direction`.
- `dialog.py`:
  - NaN and Infinity amounts are rejected; junk types in a draft are dropped.
  - Yes/no words only decide replies of 3 words or fewer.
  - A settlement asks for its direction instead of defaulting to "they paid me".
- `questions.match_shop` returns a list. Equally matching shops (for example two branches) are summed together.
- `speech.py`: the Google speech-to-text fallback is used only for webm audio.
- `understand.py`:
  - Parse prompt caching.
  - Tag stripping on answers.
  - "And N more." when more than 3 people owe.
  - A direction hint in the parse prompt.

**Frontend**
- `api.js`:
  - Offline queue items carry their own token and a `client_id`.
  - Only a 422 drops a queued item.
  - The queue is re-read after each send.
  - Bad JSON counts as an error, not as being offline.
- `VoiceFlow.jsx`:
  - Ignores replies after the dialog closes.
  - Stale "listen after speaking" callbacks are cancelled.
  - A user tap on the mic clears the 15-second auto-close.
  - "Say that again" stops the mic, then resumes it if an answer is awaited.
- `TouchForm.jsx` and `People.jsx`:
  - Double-tap guard.
  - Amounts allow at most 2 decimal places.
  - A settle-up over ₹10,000 asks twice.
  - Adding a person shows an error on failure.
- `App.jsx`:
  - "Try again" when settings fail to load.
  - `inert` background while a dialog is open.
- Double-tap / overlap fixes (Task 12, after the live voice test):
  - `api.js` `play()` plays one voice at a time; `stopAudio()` is called when listening starts and when the voice dialog closes. `check.js` tests it.
  - Voice undo can only send one delete. A second "yes" during the over-₹10,000 question no longer reopens the mic.
  - History: one delete per tap, a delete failure says "went wrong", and a successful reload clears the error.
  - First launch: a double tap on a language makes one guest account.
- Full bug pass (Codex gpt-6.1-sol reviews of frontend + backend, findings verified and fixed):
  - **UX: the mic no longer opens by itself after "Saved" or at the "Shall I save it?" / big-amount questions.** The user taps YES or the mic. It still auto-listens after "ask", "choose person" and "retry".
  - Backend: "yes, 500" / "no, it was 500" at confirm fixes the draft and reads it back (`quick_yes_no` ignores replies with digits). A question mid-entry keeps `draft` and `expect`. `dialog.complete` clips item/shop/person to the save limits, caps amounts at 10 crore, keeps numeric amounts and drops non-string names. An empty `client_id` or a year outside 2000–2100 returns 422. A twin request with the same `client_id` returns the existing row instead of a 500.
  - Frontend: one save at a time in VoiceFlow; nothing happens after Close; the listening button can cancel a pending mic start; the recorder releases the mic if setup fails; a pending "Hear it" can't start speaking into a recording. The offline queue removes entries by id, a dead account's entry no longer blocks others, and it retries every 30 s while entries wait. A voice settle-up opens the person's settle form pre-filled. Old save timers can't close a newer form. Settings changes are sent in tap order. Changing the category in the touch form clears the spoken item.
- Claude bug pass (browser E2E + a fresh Claude backend review):
  - **E2E browser suite: `project_build/e2e/e2e.py`** (24 scenarios: double taps, voice flow typed in stub mode, big amounts, corrections, offline, family link, settings). Run: start backend with `STUB_AI=1` and `RATE_LIMIT=1000/minute`, frontend on 5173, then `python e2e.py` from a venv with `pip install playwright` (uses installed Chrome, `slow_mo=450` = human speed). Costs no credits.
  - Found by E2E: a double tap on YES landed on Close (it slid up into place). Fix: Close/Cancel pinned to the bottom of overlays, and VoiceFlow/TouchForm ignore taps for 400 ms after the screen changes (also stops a double-tapped Next picking a category). Empty favicon added (console 404).
  - Backend fixes from the review: "How much does Ravi owe?" no longer answers with Ravindra and says "Ravi is settled up"; shop totals include every equally matching branch (not just 2); extreme-timezone dates return 422, not 500; compare-months respects the asked category and forecast without a category covers everything; tag stripping keeps the words inside tags (`<b>500</b>`); 1–2 letter names no longer count as substring matches; "no problem" means yes; invalid `paid_by`/`direction`/`category` in a draft are dropped; `/api/guest` is rate-limited.
  - Not changed: a spoken partial name ("Ravi" when only Ravindra exists) still matches Ravindra; it is read back before saving. "How much did I spend with Ravi?" still gives the overall total.
  - Not fixed (accepted): the rate limit is per server process (we run one), and dates use the server's local time (the server is in India).

## Known gaps (triaged "fine for now")

- Answers fall back to English if Claude fails.
- The forecast accepts a first month that began mid-month.
- The monthly reminder isn't atomic across simultaneous `/api/home` calls.
- Two simultaneous creations of the same new person can return a 500.
- The stub parser has quirks (stub mode only).
- `people` has `ON DELETE CASCADE`, but there is no feature for deleting a person.
- Location (`lat`/`lng`) isn't captured.
- The Hindi, Telugu, Tamil and Malayalam text needs a native speaker's check.

## Notes for Task 13 and the demo

- Wispr Flow's API needs separate approval (enterprise@wisprflow.ai) and 16 kHz WAV input. Not used. The user may ask the hackathon organisers about API access.
- Task 13 changes `frontend/vite.config.js` `server.allowedHosts` to `['.trycloudflare.com']` and runs `npx cloudflared tunnel --url http://localhost:5173`.
