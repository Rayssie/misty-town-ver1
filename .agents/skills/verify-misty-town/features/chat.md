# chat
## Sub-features
Per-character dialogue (penguin, owl, monkey, turtle) via `/api/chat`; LLM when a key is set, mock otherwise.
## How to get to it (user POV)
Open the site, pick an animal, type a question.
## Driving it with HTTP / verify.py
`engine.chat(char, msg, [], "auto")` or POST `/api/chat`. Proof: `engine == "llm"` with a real key; `mock(llm失敗:...)` with a bad key.
## Gotchas
Real LLM proof needs the user's Groq key and network; unverified in sandbox.
