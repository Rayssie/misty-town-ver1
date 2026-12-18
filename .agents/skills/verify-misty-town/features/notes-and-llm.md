# Detective Notes & Real-LLM Epistemic Verification

## Sub-features
- `/api/notes` exempted from chat rate-limit bucket (`server.py`) so mid-game note refreshes never hit local HTTP 429.
- Frontend notes caching (`web/app.js` `lastNotesKey`) avoids redundant `/api/notes` calls when no new chat turns occurred.
- Real-LLM epistemic consistency across all 5 characters (Owl, Penguin, Turtle, Monkey, Rabbit) + `build_notes` + `judge`.

## How to get to it (user POV)
1. Start `python server.py 8000` and open `http://localhost:8000`.
2. Interrogate all 5 characters, then click 「📒 偵探筆記」 -> 「整理筆記」.
3. Click 「⚖️ 提出指控」 to submit suspect, accomplice, and reasoning.

## Driving it with Python harness
- Run `python tests/run_tests.py` for deterministic offline checks.
- Run a paced real-LLM playthrough script calling `engine.chat(..., mode="llm")`, `engine.build_notes(transcripts)`, and `engine.judge(...)` with `time.sleep(4.2)` between calls, saving evidence to `evidence/verify.json`.

## Gotchas
- Gemini free tier (`gemini-3.1-flash-lite`) enforces ~15 RPM; unpaced burst tests will hit HTTP 429 and fall back to mock.
- Never commit or print `.env` API keys; verify with `git grep -I -n -E "AIza|gsk_"`.
