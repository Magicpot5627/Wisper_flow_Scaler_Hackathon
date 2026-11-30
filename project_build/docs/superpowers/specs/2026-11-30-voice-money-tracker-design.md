# Voice-first money tracker: design

Date: 2026-11-30
Sources: `The idea.docx` (pages 2-5, source of truth), `gameplan.md` (detailed spec). This document records only the decisions those files leave open; where it is silent, follow `gameplan.md`.

## Scope

The full `gameplan.md` build order, steps 1-11. Development and testing run locally on the laptop (MySQL 8.0 service, Python 3.14, Node 24), viewed in a phone-width browser column. Phone testing over an HTTPS tunnel comes after everything works locally.

API keys (Sarvam, Anthropic, Google Cloud) may not exist yet. `STUB_AI=1` in `.env` replaces all three with fake responses so every path is testable without keys.

## Repository layout

Everything we build lives in `project_build/` at the repo root. The planning files (`gameplan.md`, the `.txt` files, `The idea.docx`) stay at the root. Nothing is committed until the user says so; at that point the sparse-checkout rules need `/project_build/` added.

```
project_build/
  .gitignore       .env, node_modules/, __pycache__/, dist/, .venv/
  .env.example     every setting name, no values
  docs/            this spec and the implementation plan
  backend/
    main.py        FastAPI app, all routes
    db.py          reads .env, MySQL engine, session per request
    models.py      tables from gameplan 6.1
    money.py       pure functions: my_share, balance with a person, name matching
    questions.py   fixed SQL per question intent, pandas forecast
    speech.py      STT and TTS: Sarvam -> Google -> failure (or stub)
    understand.py  Claude: parse transcript, write answer sentence (or stub)
    templates.py   confirmation and prompt sentences in the 5 languages
    seed.py        3 months of demo data, people Ravi / Meena / Arjun
    tests/         pytest
  frontend/        React + Vite, plain JavaScript, plain CSS
```

## Backend decisions

- **Guest auth:** `POST /api/guest` creates a user and returns a random 32-byte token. Only its SHA-256 hash is stored (`users.token_hash`). Every request looks the user up by hash. No JWT, no passwords, no expiry.
- **Schema:** `create_all()` at startup. No migration tool.
- **Config:** required settings (`DATABASE_URL`, and the three API keys unless `STUB_AI=1`) are read from `.env`; the server refuses to start and names any that are missing. `.env` lives in `project_build/` and is listed in `project_build/.gitignore`.
- **Isolation:** every query filters by the current user; every `person_id` / `expense_id` / `settlement_id` in a request is checked to belong to that user (404 otherwise).
- **Writes:** one commit per request, rollback on error, no commits inside helpers.
- **Money:** `DECIMAL(12,2)` everywhere; Python `Decimal` in code.
- **Rate limits:** `slowapi` on `/api/voice` and `/api/tts`.
- **Audio** is never stored; only the transcript (`spoken_text`).
- **New person on save:** if a draft's person name matches nobody, saving the expense or settlement creates that person.

## Voice flow

The phone keeps the half-finished entry (the *draft*); the server is stateless.

`POST /api/voice` (multipart):
- `audio`, `language`
- `draft`: JSON, or empty at the start of a conversation
- `expect`: `anything` | `yes_no` | `big_yes_no` | a field name (`amount`, `person`, `category`, ...)

Response:
```
{ transcript, intent, draft, missing: [...], choices: [...],
  reply_text, reply_audio (base64), big_check_text, answer,
  next: confirm | ask | choose_person | answer | save | undo | repeat | retry }
```

Server steps for one turn:
1. STT: Sarvam Saaras v4, fallback Google, timeout ~8 s each.
2. If `expect` is `yes_no` / `big_yes_no`: match a short yes/no word list in the 5 languages first; call Claude only if no match.
3. Otherwise Claude (`claude-opus-5-5`, structured output, effort low) parses with the `gameplan.md` 7.3 schema. The prompt includes today's date, the user's people and the field being asked for.
4. Merge parsed fields into the draft. Fuzzy-match the person (Dice bigram, ported from `stringSimilarity`); two close scores → `next: choose_person` with `choices`. Defaults: category `other`, `paid_by` `me`, `split` `equal` when a person is named. Amount is required for expenses; person, amount and direction for settlements.
5. Reply text comes from fixed templates in the 5 languages for confirmations and "ask for X" prompts. When the amount is over 10,000 the response also carries `big_check_text`. Numbers are written as "1,200 rupees", never "₹".
6. For question intents: run the fixed query (`questions.py`), then a second short Claude call writes one sentence using only those numbers; `next: answer`.
7. TTS: Sarvam Bulbul v3, fallback Google. If both fail, `reply_audio` is null and the text is still shown.

The phone acts on `next`:
- **Save:** "yes" or the YES, SAVE button. If the amount is over 10,000 and the second check hasn't been answered, show and speak `big_check_text` first (expect `big_yes_no`). Then `POST /api/expenses` or `/api/settlements`.
- **Undo:** "Saved. UNDO" banner for 15 s; voice "undo" or the button deletes that saved id.
- **Two failed tries** (`retry`, or the same field still missing after asking) → touch form pre-filled from the draft.
- **Say that again:** replays the last audio locally.

## Frontend decisions

```
frontend/src/
  main.jsx, App.jsx   first-launch gate, 4 bottom tabs, /shared/<token> family view
  api.js              fetch with token; offline queue in localStorage, flushed on `online` and app open
  recorder.js         MediaRecorder + AnalyserNode silence stop (~1.5 s)
  VoiceFlow.jsx       full-screen overlay driven by `next`
  TouchForm.jsx       one question per screen, optional pre-fill
  screens/            FirstLaunch, Home, People, History, Settings, FamilyView
  text.js             all UI strings in en / hi / te / ta / ml
  format.js           Indian ₹ format, "Tuesday, 24 Nov", ordinals
  styles.css
```

- No router library and no state library.
- The whole UI is in the chosen language.
- On a laptop the app renders as a centred column about 420px wide.
- Offline: failed saves go to the queue with "Saved on this phone, will send when online"; the mic button is replaced by the touch form while offline.
- System font stack (covers Indic scripts); no web fonts.
- Design rules from `gameplan.md` section 8: 20px+ body, 56px+ buttons, high contrast, icons with words, dialogs close only via Cancel, `prefers-reduced-motion`, spoken answers in an `aria-live` region.

## Errors

| Failure | Behaviour |
|---|---|
| Sarvam STT fails or times out | Google tried; if both fail, "Sorry, I could not hear that." counts as a failed try |
| Claude fails | Same as a failed try |
| TTS fails | Reply shown as text without audio |
| No internet | Touch form + offline queue |
| Mic permission refused | Tap and talk opens the touch form |
| Save fails (server error) | "Could not save. Try again." The draft is kept |
| Missing config at startup | Server exits naming the missing setting |

## Testing

Backend (pytest, separate test database `*_test`):
- `money.py`: `my_share` four cases; balances compared with the old `calcDirectBalance` run in Node on the same inputs; fuzzy matching ("Ravi ji", "Ravee", ambiguous Ravi/Ravindra).
- API: two guest tokens are isolated; foreign ids are rejected; dates survive a round trip; delete/undo removes exactly one row.
- Questions: every intent's number equals a direct SQL sum on the seed data; forecast with under three months of data says so.
- Voice in stub mode: draft merge, missing-field prompt, choose person, big-amount check, retry path.

Frontend: a plain-assert check script for `format.js`; screens checked by hand against the `gameplan.md` section 11 checklist.

## Decisions made while writing the plan

- **`dialog.py`** holds one voice turn's logic (yes/no words, merging fields into the draft, defaults, person matching), so it is testable without audio.
- **`GET /api/history`** returns expenses and settlements together, newest first, with optional `date_from` and `date_to`. It replaces the gameplan's `GET /api/expenses`.
- **`expenses.item`** is a new nullable column for the thing bought ("groceries"), so read-backs say "for groceries" rather than "for food".
- **`POST /api/draft`** re-runs the draft step without audio. The app uses it after the user taps one of two close names.
- **The Google key is optional**: only the Sarvam and Anthropic keys are required when `STUB_AI=0`.
- **No CORS setup**: the Vite dev server proxies `/api`, so the app and API share one origin.
- **Test mode typing**: `GET /api/health` reports `stub`; in stub mode the voice screen shows a text box instead of recording.
- **Location** is not captured yet. The `lat`/`lng` columns exist; add a "use my location" setting when needed.

## Open items for people, not code

- A native speaker should review the Hindi, Telugu, Tamil and Malayalam templates and UI text.
- Get the Sarvam, Anthropic and Google Cloud keys.
