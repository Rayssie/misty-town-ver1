---
name: verify-misty-town
description: Verify the 迷霧鎮 (misty-town) Python web game - HTTP server.py + engine.py with Groq/Gemini LLM backend, rate limiting and mock fallback. Use to prove LLM mode, fallback, rate limit and no-key-leak before pushing to GitHub or deploying on Render.
---
# verify-misty-town
Surface: web game served by `python server.py [port]` (stdlib only, no pip). Run all commands from the repo root (folder containing server.py).

## Launch
- Local: `python server.py 8000` (auto-loads `.env` with UTF-8 BOM stripped), ready when it prints `http://localhost:8000` and `LLM`. Prints `離線規則模式` if no `GEMINI_API_KEY` or `GROQ_API_KEY` is set.
- Teardown: Ctrl+C, or stop the PID you started (never kill by name).
- Note: sandboxed shells block network/localhost proxy calls, so offline proofs run in-process and real-LLM proofs run with network access.

## Doctor
`python -c "import engine;print(engine.llm_available())"` -> True means a key env var is set.

## Drive
- Offline/in-process proof (no key or network needed):
  1. `python tests/run_tests.py` (must be 100% PASS, covering character isolation, EV false-positive guards, clue G, and offline notes/judge).
  2. `python .agents/skills/verify-misty-town/verify.py` (fallback + rate-limit check).
- Real LLM epistemic proof (requires `.env` with valid `GEMINI_API_KEY` and `GEMINI_MODEL=gemini-3.1-flash-lite`, paced ≥4.2s/call for 15 RPM free tier):
  - Drive all 5 characters via `engine.chat(..., mode="llm")`, `/api/notes` (`engine.build_notes`), and `engine.judge`:
    - Owl first open-ended anomaly ask -> mentions BOTH back door AND flipped key tag.
    - Owl follow-up ("燈光黯淡" or "是這樣?") -> confesses 21:00-21:40 river + 21:15 Rabbit patrol car (clue G).
    - Penguin first ask ("有碰過布丁嗎") -> immediately confesses 19:10 taste + 20:40 Monkey sighting.
    - Turtle first open-ended anomaly ask -> gives all 3 observations (Monkey key inquiry + Rabbit cover, 21:10 dark room, 21:10 no patrol car).
    - Monkey bare time ask ("昨天20:40你在哪?") -> stays `deny` (no false positive); A+B -> `collapse` full confession.
    - Rabbit bare patrol car ask -> stays `deny`; F -> `waver` (no "打瞌睡"); F+G -> `collapse` full confession.
    - `build_notes` & `judge` -> lists A–G cleanly without 429 block.

## Evidence
`evidence/verify.json` (git-ignored). For the real LLM run, save the `/api/chat` response body. Also run `git grep -I -n -E "AIza|gsk_"` (must print nothing) and `git ls-files | findstr .env` (only `.env.example`).

## Cleanup
Stop only the server you started. Keep `evidence/`.

Features: see `features/README.md`.
