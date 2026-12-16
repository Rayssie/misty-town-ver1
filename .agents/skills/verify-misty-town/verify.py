import os, io, json, sys; sys.path.insert(0, os.getcwd())
os.environ["GROQ_API_KEY"] = "gsk_FAKE_FOR_VERIFY"; os.environ["RATE_LIMIT"] = "5"
import engine, server
out = {"llm_available": engine.llm_available()}
r = engine.chat("penguin", "你昨晚在哪?", [], "auto")
out["chat_engine"] = r["engine"]
class Fake:
    def __init__(s): s.headers = {"Content-Length": "0"}; s.client_address = ("1.2.3.4", 1); s.path = "/api/chat"; s.rfile = io.BytesIO(b""); s.code = None
    def send(s, code, body, ctype=None): s.code = code
codes = []
for _ in range(8):
    f = Fake(); f.rfile = io.BytesIO(json.dumps({"char": "owl", "message": "hi"}).encode()); f.headers = {"Content-Length": str(len(f.rfile.getvalue()))}
    server.H.do_POST(f); codes.append(f.code)
out["ratelimit_codes"] = codes
out["key_in_repo_files"] = [fn for fn in os.listdir("web") if "gsk_" in open("web/" + fn, encoding="utf-8").read()]
json.dump(out, open("evidence/verify.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2); print(out)

