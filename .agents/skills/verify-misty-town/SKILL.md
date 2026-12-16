---
name: verify-misty-town
description: Verify the 迷霧鎮 (misty-town) Python web game - HTTP server.py + engine.py with Groq/Gemini LLM backend, rate limiting and mock fallback. Use to prove LLM mode, fallback, rate limit and no-key-leak before pushing to GitHub or deploying on Render.
---
# verify-misty-town
Surface: web game served by `python server.py [port]` (stdlib only, no pip). Run all commands from the repo root (folder containing server.py).

## Launch
- Local: `$env:GROQ_API_KEY="<real key>"; python server.py 8000`, ready when it prints `http://localhost:8000` and `LLM`. Prints the mock-mode text if no key is seen.
- Teardown: Ctrl+C, or stop the PID you started (never kill by name).
- Note: sandboxed shells block urllib/curl to localhost/127.0.0.1 (proxy returns 400/403), so scripted proofs run in-process.

## Doctor
`python -c "import engine;print(engine.llm_available())"` -> True means a key env var is set.

## Drive
- Offline/in-process proof (no key or network needed): `python .agents/skills/verify-misty-town/verify.py`. It sets a FAKE key, checks `engine.chat` falls back to mock (`engine` field `mock(llm失敗:...)`), and checks the 6th request/min from one IP gets 429.
- Real LLM proof (needs the user's key, run in a normal terminal): start server with real key, POST `/api/chat` `{"char":"penguin","message":"你昨晚在哪?","history":[]}`; `engine` must be `"llm"`. GET `/api/info` must return `{"engine":"llm"}`.
- Render proof: open `https://<name>.onrender.com/api/info` from a phone on mobile data; expect `llm`. First load after sleep takes ~1 min.

## Evidence
`evidence/verify.json` (git-ignored). For the real LLM run, save the `/api/chat` response body. Also run `git grep -I -n -E "AIza|gsk_"` (must print nothing) and `git ls-files | findstr .env` (only `.env.example`).

## Cleanup
Stop only the server you started. Keep `evidence/`.

Features: see `features/README.md`.
