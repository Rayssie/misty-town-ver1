# rate-limit
## Sub-features
Per-IP limit (`RATE_LIMIT`, default 12/min) and global cap (`GLOBAL_LIMIT`) on all POSTs; returns 429.
## How to get to it (user POV)
Send many messages quickly; the game shows a "too frequent" error.
## Driving it with HTTP / verify.py
verify.py sets RATE_LIMIT=5 and expects codes `[200]*5 + [429]*3`.
## Gotchas
Behind Render the client IP comes from `X-Forwarded-For` (already read by server.py).
