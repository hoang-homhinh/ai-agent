"""Test tích hợp server.py trên cổng ngẫu nhiên, dữ liệu trong thư mục tạm (AC-07, AC-12, AC-13, AC-21)."""
import hashlib
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import server  # noqa: E402

STATUS = ("- Branch: feature/f1\n- Bước hiện tại: ⛔ chờ duyệt\n- Bước tiếp theo: x\n\n"
          "| Bước | Vai | Trạng thái | Ngày | Ghi chú |\n|---|---|---|---|---|\n"
          "| 1 | BrSE/BA | ✅ | | |\n| ⛔ | Duyệt requirement | chưa | | |\n")


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tempfile.mkdtemp()
        fd = os.path.join(cls.d, "docs", "rd", "f1")
        os.makedirs(os.path.join(fd, "diagrams"))
        with open(os.path.join(fd, "STATUS.md"), "w", encoding="utf-8") as f:
            f.write(STATUS)
        with open(os.path.join(fd, "01_requirement.md"), "w", encoding="utf-8") as f:
            f.write("# Yêu cầu\n")
        with open(os.path.join(fd, "diagrams", "a.png"), "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n")
        with open(os.path.join(cls.d, "secret.md"), "w", encoding="utf-8") as f:
            f.write("bí mật")
        cls.dist = os.path.join(cls.d, "dist")
        cls.team_default = os.path.join(cls.d, "team.default.json")
        with open(server.team_mod.DEFAULT_PATH, encoding="utf-8") as f, \
                open(cls.team_default, "w", encoding="utf-8") as g:
            g.write(f.read())
        cls.team_user = os.path.join(cls.d, "team.json")
        cls.inbox = os.path.join(cls.d, "inbox.jsonl")
        cls.log = os.path.join(cls.d, "events.jsonl")
        cls.srv = server.make_server(0, cls.log, [cls.d], 1800, cls.dist, cls.inbox,
                                     os.path.join(cls.d, ".cur.json"), cls.team_default, cls.team_user)
        cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.th.start()
        cls.H = f"127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def req(self, method, path, body=None, headers=None, host=None, origin="ok", ctype="ok"):
        h = {"Host": host or self.H}
        if method in ("POST", "PUT"):
            if origin == "ok":
                h["Origin"] = f"http://{self.H}"
            elif origin:
                h["Origin"] = origin
            if ctype == "ok":
                h["Content-Type"] = "application/json"
            elif ctype:
                h["Content-Type"] = ctype
        h.update(headers or {})
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest(method, path, skip_host=True)
        for k, v in h.items():
            c.putheader(k, v)
        data = None
        if body is not None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            c.putheader("Content-Length", str(len(data)))
        c.endheaders(data)
        r = c.getresponse()
        raw = r.read()
        c.close()
        return r.status, r.getheader("Content-Type"), raw

    def j(self, *a, **k):
        st, _, raw = self.req(*a, **k)
        return st, json.loads(raw.decode("utf-8"))

    def test_health_and_state(self):
        st, d = self.j("GET", "/api/health")
        self.assertEqual((st, d["app"]), (200, "rd-office"))
        st, d = self.j("GET", "/api/state")  # chưa có events.jsonl
        self.assertEqual(st, 200)
        self.assertIn("no_log", [w["code"] for w in d["warnings"]])
        self.assertEqual([f["name"] for f in d["features"]], ["f1"])
        self.assertEqual(d["team"]["rd-3-dev"]["name"], "Minh")
        st, d = self.j("GET", "/api/state?feature=f1")
        self.assertEqual(d["status"]["active_gate"], 1)
        self.assertEqual(len(d["rooms"]), 8)
        self.assertEqual(d["folder"]["at"], "pm")
        # tạo log -> tiếp tục chạy (AC-13)
        with open(self.log, "w", encoding="utf-8") as f:
            f.write(json.dumps({"ts": 1, "hook_event_name": "Stop", "session_id": "s"}) + "\n")
        self.srv.ctx.store.refresh(force=True)
        st, d = self.j("GET", "/api/state")
        self.assertEqual(d["server"]["events_total"], 1)
        os.remove(self.log)
        st, d = self.j("GET", "/api/state")
        self.assertEqual(st, 200)

    def test_host_origin_ctype(self):
        self.assertEqual(self.req("GET", "/api/health", host="evil.com")[0], 403)
        self.assertEqual(self.req("GET", "/api/health", host=f"localhost:{self.port}")[0], 200)
        body = {"kind": "chat", "text": "x"}
        self.assertEqual(self.req("POST", "/api/inbox", body, origin="http://evil.com")[0], 403)
        self.assertEqual(self.req("POST", "/api/inbox", body, origin=None)[0], 403)
        self.assertEqual(self.req("POST", "/api/inbox", body, ctype="text/plain")[0], 415)
        self.assertEqual(self.req("PUT", "/api/team", {"role": "pm", "name": "x"}, origin="http://evil.com")[0], 403)

    def test_doc_traversal(self):
        st, d = self.j("GET", "/api/doc?feature=f1&path=01_requirement.md")
        self.assertEqual((st, d["text"].strip()), (200, "# Yêu cầu"))
        for p in ("../../secret.md", "..%2F..%2Fsecret.md", "diagrams/../../../secret.md", "x.py", "../../hook.py"):
            self.assertEqual(self.req("GET", "/api/doc?feature=f1&path=" + p)[0], 404, p)
        self.assertEqual(self.req("GET", "/api/doc?feature=nope&path=01_requirement.md")[0], 404)
        self.assertEqual(self.req("GET", "/doc/f1/diagrams/a.png")[0], 200)
        self.assertEqual(self.req("GET", "/doc/f1/diagrams/..%2F..%2Fsecret.png")[0], 404)
        self.assertEqual(self.req("GET", "/doc/f1/diagrams/..%2F..%2Fhook.py")[0], 404)
        self.assertEqual(self.req("GET", "/doc/f1/diagrams/zzz.png")[0], 404)

    def md5(self):
        with open(os.path.join(self.d, "docs", "rd", "f1", "STATUS.md"), "rb") as f:
            return hashlib.md5(f.read()).hexdigest()

    def test_inbox_post(self):
        before = self.md5()
        st, d = self.j("POST", "/api/inbox", {"kind": "chat", "text": "Xin chào"})
        self.assertEqual(st, 201)
        self.assertRegex(d["id"], r"^m\d{12}-[0-9a-f]{4}$")
        st, d = self.j("POST", "/api/inbox", {"kind": "approve", "feature": "f1", "gate": 1, "text": "ok"})
        self.assertEqual(st, 201)
        self.assertEqual(self.j("POST", "/api/inbox", {"kind": "approve", "feature": "f1", "gate": 2})[0], 400)
        self.assertEqual(self.j("POST", "/api/inbox", {"kind": "chat", "text": ""})[0], 400)
        self.assertEqual(self.req("POST", "/api/inbox", b"{khong json")[0], 400)
        self.assertEqual(self.req("POST", "/api/inbox", b"x" * 17000)[0], 413)
        with open(self.inbox, encoding="utf-8") as f:
            lines = [json.loads(x) for x in f if x.strip()]
        self.assertEqual([m["kind"] for m in lines], ["chat", "approve"])
        self.assertEqual(lines[1]["gate_label"], "Duyệt requirement")
        after = self.md5()
        self.assertEqual(before, after)  # AC-07: không đụng STATUS.md
        self.srv.ctx.store.refresh(force=True)
        st, d = self.j("GET", "/api/state?feature=f1")
        self.assertEqual(d["gate_box"]["index"], 1)
        self.assertTrue(d["gate_box"]["pending_approve_id"])
        self.assertEqual([m["status"] for m in d["chat"]["messages"]], ["sent", "sent"])

    def test_team_put(self):
        st, d = self.j("PUT", "/api/team", {"role": "rd-3-dev", "name": "  Hùng "})
        self.assertEqual((st, d["team"]["rd-3-dev"]["name"]), (200, "Hùng"))
        with open(self.team_user, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["rd-3-dev"]["name"], "Hùng")
        self.assertFalse(os.path.exists(self.team_user + ".tmp"))
        self.assertEqual(self.j("GET", "/api/state")[1]["team"]["rd-3-dev"]["name"], "Hùng")
        for body in ({"role": "rd-3-dev", "name": ""}, {"role": "rd-3-dev", "name": "x" * 25},
                     {"role": "rd-9-lạ", "name": "A"}, [1]):
            self.assertEqual(self.j("PUT", "/api/team", body)[0], 400, body)
        self.assertEqual(self.req("PUT", "/api/team", b"x" * 2000)[0], 413)
        with open(self.team_user, "w", encoding="utf-8") as f:  # hỏng -> vẫn chạy
            f.write("{hỏng")
        st, d = self.j("GET", "/api/state")
        self.assertEqual(d["team"]["rd-3-dev"]["name"], "Minh")
        self.assertIn("team_invalid", [w["code"] for w in d["warnings"]])
        os.remove(self.team_user)

    def test_static(self):
        st, ct, raw = self.req("GET", "/")  # chưa có dist
        self.assertEqual(st, 200)
        self.assertIn("Chưa build", raw.decode("utf-8"))
        os.makedirs(os.path.join(self.dist, "assets"))
        with open(os.path.join(self.dist, "index.html"), "w", encoding="utf-8") as f:
            f.write("<html>ok</html>")
        with open(os.path.join(self.dist, "assets", "a.js"), "w", encoding="utf-8") as f:
            f.write("1")
        st, ct, raw = self.req("GET", "/")
        self.assertEqual((st, raw), (200, b"<html>ok</html>"))
        st, ct, _ = self.req("GET", "/assets/a.js")
        self.assertTrue(ct.startswith("text/javascript"))
        self.assertEqual(self.req("GET", "/assets/..%2F..%2Fsecret.md")[0], 404)
        self.assertEqual(self.req("GET", "/..%2Fsecret.md")[0], 404)
        self.assertEqual(self.req("GET", "/assets/none.js")[0], 404)


if __name__ == "__main__":
    unittest.main()
