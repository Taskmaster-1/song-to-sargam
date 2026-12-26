"""Local page + reader. Listens on 127.0.0.1 only; recordings are read in memory and never written to disk or sent anywhere."""
import io, json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import melody as M

PORT = 5303; HERE = Path(__file__).resolve().parent; STATIC = HERE / "static"; SAMPLES = HERE.parent / "samples"
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".wav": "audio/wav"}
LIMIT = 40_000_000; MAX_S = 60; one = threading.Lock()


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def out(self, code, body, kind="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; media-src 'self' blob:; img-src 'self' data:; style-src 'self' 'unsafe-inline'")
        self.end_headers(); self.wfile.write(body)
    def ours(self):                                              # other websites must not be able to use this server
        o = self.headers.get("Origin"); return self.headers.get("Host") in HOSTS and (o is None or o in {"http://" + h for h in HOSTS})
    def do_GET(self):
        if not self.ours(): return self.out(403, {"error": "Not allowed."})
        p = self.path.split("?")[0]; p = "/index.html" if p == "/" else p
        base, rel = (SAMPLES, p[9:]) if p.startswith("/samples/") else (STATIC, p[1:])
        f = (base / rel).resolve()
        if base.resolve() not in f.parents or not f.is_file() or f.suffix not in TYPES: return self.out(404, {"error": "Not found."})
        self.out(200, f.read_bytes(), TYPES[f.suffix])
    def do_POST(self):
        try: n = int(self.headers.get("Content-Length", 0))
        except ValueError: n = 0
        self.close_connection = True
        if not self.ours(): return self.out(403, {"error": "Not allowed."})
        kind = {"/read/voice": "voice", "/read/harmonium": "harmonium"}.get(self.path)
        if not kind or not 0 < n <= LIMIT: return self.out(400, {"error": "That request could not be read."})
        body = self.rfile.read(n)
        try: x = M.load(io.BytesIO(body), 0, MAX_S)
        except Exception: return self.out(400, {"error": "This file could not be read as audio."})
        t = time.time()
        with one: r = M.read(x, kind) if len(x) > M.SR // 2 else dict(notes=[], cents=0, sa=[], seconds=len(x) / M.SR, crowded=False)
        self.out(200, dict(r, took=round(time.time() - t, 1)))


if __name__ == "__main__":
    s = ThreadingHTTPServer(("127.0.0.1", PORT), H); print(f"Open http://127.0.0.1:{PORT}  (Ctrl+C to stop)", flush=True)
    try: s.serve_forever()
    except KeyboardInterrupt: s.server_close()
