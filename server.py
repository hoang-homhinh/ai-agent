"""RD Office - server local cho dashboard phòng R&D ảo (Python stdlib).

Chạy:  python server.py                  (mặc định http://127.0.0.1:4777)
       python server.py --port 5000 --no-open

Server chỉ ĐỌC events.jsonl/STATUS.md/tài liệu; chỉ GHI inbox.jsonl và team.json (BR-15).
Không gọi mạng ra ngoài, không gọi model (BR-17).
"""
import argparse
import json
import mimetypes
import os
import re
import sys
import threading
import time
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from rdoffice import inbox as inbox_mod  # noqa: E402
from rdoffice import status_md, team as team_mod  # noqa: E402
from rdoffice.state import EventStore  # noqa: E402

DOC_RE = re.compile(r"^(?:[\w.-]+\.md|diagrams/[\w.-]+\.(?:md|puml))$")
PNG_RE = re.compile(r"^/doc/([\w.-]+)/diagrams/([\w.-]+)\.png$")
MAX_DOC = 2 * 1024 * 1024
MAX_PNG = 10 * 1024 * 1024
MAX_TEAM_BODY = 1024
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".mjs": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".json": "application/json; charset=utf-8",
         ".ico": "image/x-icon", ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2",
         ".map": "application/json; charset=utf-8"}
NO_BUILD = ("Chưa build giao diện.\n\nChạy: cd web && npm ci && npm run build\n"
            "Sau đó tải lại trang này. API vẫn hoạt động: /api/state, /api/health.\n")


class Ctx:
    """Cấu hình + trạng thái dùng chung của server."""

    def __init__(self, log, roots, stale_sec, web_dist, inbox_path, cursor_path, team_default, team_user):
        self.web_dist = web_dist
        self.inbox_path = inbox_path
        self.team_default, self.team_user = team_default, team_user
        self.store = EventStore(
            log, roots=roots, inbox_path=inbox_path, cursor_path=cursor_path, stale_sec=stale_sec,
            team_loader=lambda: team_mod.load_team(team_default, team_user))


class Handler(BaseHTTPRequestHandler):
    server_version = "RDOffice/1"

    def log_message(self, *a):
        pass

    # ---- tiện ích
    @property
    def ctx(self):
        return self.server.ctx

    def _origins(self):
        port = self.server.server_address[1]
        return {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    def _hosts(self):
        port = self.server.server_address[1]
        return {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _send(self, code, body, ctype, cache="no-store"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", cache)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _guard(self, write):
        """Kiểm Host (mọi route) và Origin + Content-Type (route ghi). True nếu được đi tiếp."""
        if (self.headers.get("Host") or "") not in self._hosts():
            self._json(403, {"error": "Host không hợp lệ"})
            return False
        if write:
            if (self.headers.get("Origin") or "") not in self._origins():
                self._json(403, {"error": "Origin không hợp lệ"})
                return False
            if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
                self._json(415, {"error": "Cần Content-Type: application/json"})
                return False
        return True

    def _body(self, limit):
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0:
            self._json(400, {"error": "Content-Length sai"})
            return None
        if n > limit:
            self._json(413, {"error": "Nội dung quá lớn"})
            return None
        raw = self.rfile.read(n)
        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            self._json(400, {"error": "JSON không hợp lệ"})
            return None

    def _safe(self, fn):
        try:
            fn()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:  # không lộ stacktrace ra client
            traceback.print_exc()
            try:
                self._json(500, {"error": "Lỗi nội bộ của server"})
            except Exception:
                pass

    # ---- GET
    def do_GET(self):
        self._safe(self._get)

    do_HEAD = do_GET

    def _get(self):
        if not self._guard(False):
            return
        u = urlsplit(self.path)
        path, q = unquote(u.path), parse_qs(u.query)
        one = lambda k: (q.get(k) or [None])[0] or None  # noqa: E731
        if path == "/api/health":
            return self._json(200, {"app": "rd-office", "v": 1, "pid": os.getpid()})
        if path == "/api/state":
            store = self.ctx.store
            store.refresh()
            return self._json(200, store.build_state(one("feature"), one("session"), time.time()))
        if path == "/api/doc":
            return self._doc(one("feature"), one("path"))
        m = PNG_RE.match(path)
        if m:
            return self._png(m.group(1), m.group(2))
        if path.startswith("/api/"):
            return self._json(404, {"error": "Không có route này"})
        return self._static(path)

    def _feature_dir(self, feature):
        known, _ = status_md.discover_features(self.ctx.store.roots())
        info = known.get(feature or "")
        return info["dir"] if info else None

    @staticmethod
    def _inside(p, base):
        try:
            rp, rb = os.path.realpath(p), os.path.realpath(base)
            return os.path.commonpath([os.path.normcase(rp), os.path.normcase(rb)]) == os.path.normcase(rb)
        except ValueError:
            return False

    def _doc(self, feature, rel):
        fdir = self._feature_dir(feature)
        if not fdir or not rel or not DOC_RE.match(rel):
            return self._json(404, {"error": "Không tìm thấy tài liệu"})
        p = os.path.join(fdir, *rel.split("/"))
        if not self._inside(p, fdir) or not os.path.isfile(p) or os.path.getsize(p) > MAX_DOC:
            return self._json(404, {"error": "Không tìm thấy tài liệu"})
        with open(p, "rb") as f:
            text = f.read().decode("utf-8", "replace")
        return self._json(200, {"feature": feature, "path": rel, "text": text, "mtime": os.path.getmtime(p)})

    def _png(self, feature, name):
        fdir = self._feature_dir(feature)
        if not fdir:
            return self._json(404, {"error": "Không tìm thấy ảnh"})
        p = os.path.join(fdir, "diagrams", name + ".png")
        if not self._inside(p, fdir) or not os.path.isfile(p) or os.path.getsize(p) > MAX_PNG:
            return self._json(404, {"error": "Không tìm thấy ảnh"})
        with open(p, "rb") as f:
            return self._send(200, f.read(), "image/png", "no-cache")

    def _static(self, path):
        dist = self.ctx.web_dist
        if not os.path.isdir(dist):
            if path in ("/", "/index.html"):
                return self._send(200, NO_BUILD, "text/plain; charset=utf-8")
            return self._json(404, {"error": "Chưa build giao diện"})
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        p = os.path.join(dist, *rel.split("/"))
        if not self._inside(p, dist) or not os.path.isfile(p):
            return self._json(404, {"error": "Không tìm thấy"})
        ext = os.path.splitext(p)[1].lower()
        ctype = TYPES.get(ext) or mimetypes.guess_type(p)[0] or "application/octet-stream"
        if rel == "index.html":
            cache = "no-store"
        elif rel.startswith("assets/"):
            cache = "public, max-age=31536000, immutable"
        else:
            cache = "no-cache"
        with open(p, "rb") as f:
            self._send(200, f.read(), ctype, cache)

    # ---- POST / PUT
    def do_POST(self):
        self._safe(self._post)

    def do_PUT(self):
        self._safe(self._put)

    def _post(self):
        if not self._guard(True):
            return
        if urlsplit(self.path).path != "/api/inbox":
            return self._json(404, {"error": "Không có route này"})
        body = self._body(inbox_mod.MAX_BODY)
        if body is None:
            return
        store = self.ctx.store
        store.refresh(force=True)
        feats, _ = status_md.discover_features(store.roots())
        gates = {}
        for n, info in feats.items():
            st = status_md.parse_status(info["status_path"])
            if st and st["active_gate"]:
                row = next((r for r in st["rows"] if r["kind"] == "gate" and r["gate"] == st["active_gate"]), None)
                gates[n] = (st["active_gate"], row["label"] if row else "")
        try:
            clean = inbox_mod.validate_message(body, set(feats), gates)
        except inbox_mod.ValidationError as ex:
            return self._json(400, {"error": str(ex)})
        sid = None
        try:
            sid = store.build_state(clean["feature"], None, time.time())["lead"]["session"]
        except Exception:
            traceback.print_exc()
        msg = inbox_mod.append_message(inbox_mod.make_message(clean, sid), self.ctx.inbox_path)
        return self._json(201, {"id": msg["id"], "ts": msg["ts"]})

    def _put(self):
        if not self._guard(True):
            return
        if urlsplit(self.path).path != "/api/team":
            return self._json(404, {"error": "Không có route này"})
        body = self._body(MAX_TEAM_BODY)
        if body is None:
            return
        if not isinstance(body, dict):
            return self._json(400, {"error": "Body phải là object JSON"})
        try:
            t = team_mod.save_team(body.get("role"), body.get("name"), self.ctx.team_default, self.ctx.team_user)
        except ValueError as ex:
            return self._json(400, {"error": str(ex)})
        return self._json(200, {"team": t})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False  # Windows: SO_REUSEADDR cho phép 2 tiến trình cùng cổng


def make_server(port=4777, log=None, roots=None, stale_sec=1800, web_dist=None, inbox_path=None,
                cursor_path=None, team_default=None, team_user=None):
    log = log or os.path.join(HERE, "events.jsonl")
    ctx = Ctx(log, roots or [HERE], stale_sec, web_dist or os.path.join(HERE, "web", "dist"),
              inbox_path or os.path.join(HERE, "inbox.jsonl"),
              cursor_path or os.path.join(HERE, ".inbox_cursor.json"),
              team_default or team_mod.DEFAULT_PATH, team_user or team_mod.USER_PATH)
    srv = Server(("127.0.0.1", port), Handler)
    srv.ctx = ctx
    return srv


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="RD Office - dashboard phòng R&D")
    ap.add_argument("--port", type=int, default=4777)
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--log", default=os.path.join(HERE, "events.jsonl"))
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--stale-min", type=float, default=30)
    args = ap.parse_args()
    try:
        srv = make_server(args.port, args.log, [os.path.abspath(r) for r in args.root] or [HERE],
                          int(args.stale_min * 60))
    except OSError:
        print(f"Cổng {args.port} đang bận – có thể RD Office đã chạy (mở http://127.0.0.1:{args.port}) "
              f"hoặc dùng --port")
        sys.exit(2)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"RD Office đang chạy: {url}  (Ctrl+C để dừng)")
    if not args.no_open:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
