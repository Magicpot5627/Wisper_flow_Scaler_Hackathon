# Voice-first money tracker

Say what you spent or who owes whom ("Ravi gave me 300 for dinner") in English, Hindi, Telugu, Tamil, Malayalam or Kannada. The app records it, keeps balances per person, and answers questions out loud.

FastAPI + MySQL backend, React (Vite) frontend. The code is in `project_build/`.

## Run

```
docker compose up --build
```

Then open http://localhost:3000.

No keys or `.env` file are needed. Without keys the app runs in **demo mode**: you type the sentence instead of speaking it, and a built-in parser understands it.

To use real voice, copy `.env.example` to `.env` next to `docker-compose.yml`, add `SARVAM_API_KEY` and `ANTHROPIC_API_KEY`, and run the command again.
