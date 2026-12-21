# -*- coding: utf-8 -*-
"""啟動：python server.py  →  http://localhost:8000
設定環境變數 GEMINI_API_KEY 即使用真正的 LLM；否則使用離線規則模式。"""
import json, os, sys, time, collections, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import engine

WEB = os.path.join(engine.ROOT, "web")

# 自動載入 .env（去 BOM，僅補齊尚未設定的環境變數）
_env_path = os.path.join(engine.ROOT, ".env")
if os.path.isfile(_env_path):
    with open(_env_path, encoding="utf-8-sig") as _f:
        for _line in _f:
            _line = _line.strip()
            if "=" in _line and not _line.startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())

HITS = collections.defaultdict(collections.deque)  # 每 IP 每分鐘限流
LIMIT = int(os.environ.get("RATE_LIMIT", "30"))
GLOBAL_LIMIT = int(os.environ.get("GLOBAL_LIMIT", "60"))
NOTES_LAST = {}  # 每 IP /api/notes 冷卻時間戳
NOTES_COOLDOWN = float(os.environ.get("NOTES_COOLDOWN", "3"))
RATE_LOCK = threading.Lock()


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        b = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_HEAD(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/info":
            return self.send(200, json.dumps({"engine": "llm" if engine.llm_available() else "mock"}))
        if p.startswith("/api/files/"):  # 開發者模式：檢視各角色自己的檔案
            parts = p.split("/")
            if len(parts) == 5:
                _, _, _, c, f = parts
                if c in engine.CHARS and f in ("agent", "knowledge"):
                    return self.send(200, engine.read(c, f + ".md"), "text/plain; charset=utf-8")
            return self.send(404, "{}")
        if p == "/":
            p = "/index.html"
        fp = os.path.normpath(os.path.join(WEB, p.lstrip("/")))
        try:
            in_web = os.path.commonpath([WEB, fp]) == WEB
        except ValueError:
            in_web = False
        if in_web and os.path.isfile(fp):
            ext = fp.rsplit(".", 1)[-1].lower()
            ct_map = {
                "html": "text/html; charset=utf-8",
                "css": "text/css; charset=utf-8",
                "js": "text/javascript; charset=utf-8",
                "svg": "image/svg+xml; charset=utf-8",
                "png": "image/png",
                "jpg": "image/jpeg",
                "jpeg": "image/jpeg",
                "webp": "image/webp",
            }
            return self.send(200, open(fp, "rb").read(), ct_map.get(ext, "application/octet-stream"))
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        ip = self.headers.get("X-Forwarded-For", self.client_address[0]).split(",")[0].strip()
        now = time.time()
        with RATE_LOCK:
            if self.path == "/api/notes":
                if now - NOTES_LAST.get(ip, 0) < NOTES_COOLDOWN:
                    return self.send(429, json.dumps({"error": "筆記整理冷卻中，請稍候幾秒再試"}, ensure_ascii=False))
                NOTES_LAST[ip] = now
            else:
                for k in list(HITS.keys()):
                    dq = HITS[k]
                    while dq and now - dq[0] > 60:
                        dq.popleft()
                    if not dq:
                        del HITS[k]
                q = HITS[ip]
                if len(q) >= LIMIT or sum(len(v) for v in HITS.values()) > GLOBAL_LIMIT:
                    return self.send(429, json.dumps({"error": "請求太頻繁,請稍後再試"}, ensure_ascii=False))
                q.append(now)
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            if self.path == "/api/chat":
                r = engine.chat(d["char"], d["message"], d.get("history", []), d.get("mode", "auto"), bool(d.get("other_confessed", False)))
            elif self.path == "/api/notes":
                r = {"notes": engine.build_notes(d.get("transcripts", {}))}
            elif self.path == "/api/accuse":
                r = {"verdict": engine.judge(d["suspect"], d.get("reason", ""), d.get("transcripts", {}), d.get("accomplice", ""))}
            else:
                return self.send(404, "{}")
            self.send(200, json.dumps(r, ensure_ascii=False))
        except json.JSONDecodeError:
            self.send(400, json.dumps({"error": "無效的 JSON 請求格式"}, ensure_ascii=False))
        except Exception as e:
            self.send(500, json.dumps({"error": str(e)}, ensure_ascii=False))


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get("PORT", 8000))
    print(f"迷霧鎮 http://localhost:{port}  引擎：{'LLM' if engine.llm_available() else '離線規則模式'}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
