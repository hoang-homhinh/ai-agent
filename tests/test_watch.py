"""Test watch_inbox.py (AC-09): stream/once/all/ack, cursor, heartbeat, không phát lại tin cũ."""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "watch_inbox.py")
sys.path.insert(0, ROOT)
from rdoffice import inbox  # noqa: E402


def msg(i, **kw):
    d = {"v": 1, "id": f"m26120100000{i}-000{i}", "ts": 1796000000 + i, "source": "dashboard", "kind": "chat",
         "feature": "f1", "role": None, "gate": None, "gate_label": None, "text": f"tin {i}\ndòng 2",
         "title": None, "attachments": [], "feature_suggest": None}
    d.update(kw)
    return d


def add(path, *ms):
    for m in ms:
        inbox.append_message(m, path)


def run(args, inbox_path, timeout=20):
    r = subprocess.run([sys.executable, "-I", SCRIPT, "--inbox", inbox_path] + args, capture_output=True,
                       timeout=timeout, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    out = r.stdout.decode("utf-8").replace("\r\n", "\n")
    return r.returncode, out, r.stderr.decode("utf-8")


class WatchTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "inbox.jsonl")
        self.cur = os.path.join(self.d, ".inbox_cursor.json")

    def test_once_and_cursor(self):
        add(self.p, msg(1), msg(2, kind="approve", gate=2, gate_label="Duyệt thiết kế", text="Duyệt"))
        with open(self.p, "ab") as f:
            f.write(b"{hong\n")
        rc, out, _ = run(["--once"], self.p)
        lines = out.splitlines()
        self.assertEqual(rc, 0)
        self.assertEqual(len(lines), 2)
        self.assertTrue(lines[0].startswith("[RD-INBOX] m261201000001-0001 | chat | feature=f1 | gate=- | role=- |"))
        self.assertIn("tin 1 ⏎ dòng 2", lines[0])
        self.assertIn("gate=2 Duyệt thiết kế", lines[1])
        self.assertIn("--ack m261201000002-0002", lines[1])
        self.assertTrue(os.path.exists(self.cur))
        rc, out, _ = run(["--once"], self.p)  # không phát lại
        self.assertEqual(out, "")
        add(self.p, msg(3))
        rc, out, _ = run(["--once"], self.p)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("m261201000003-0003", out)

    def test_all_does_not_touch_cursor(self):
        add(self.p, msg(1), msg(2))
        rc, out, _ = run(["--all"], self.p)
        self.assertEqual(len(out.splitlines()), 2)
        self.assertFalse(os.path.exists(self.cur))
        rc, out, _ = run(["--all"], self.p)
        self.assertEqual(len(out.splitlines()), 2)

    def test_ack_prints_full_and_writes_nothing(self):
        add(self.p, msg(1, text="a\nb\nc"), msg(2, kind="new_request", title="Tiêu đề", text="mô tả",
                                               feature_suggest="my-f", attachments=["x.xlsx"]))
        before = os.listdir(self.d)
        rc, out, _ = run(["--ack", "m261201000001-0001", "m261201000002-0002", "m000000000000-ffff"], self.p)
        self.assertEqual(rc, 0)
        self.assertIn("ACK m261201000001-0001", out)
        self.assertIn("text:\na\nb\nc", out)
        self.assertIn("title: Tiêu đề", out)
        self.assertIn("không tìm thấy", out)
        self.assertEqual(os.listdir(self.d), before)

    def test_new_request_line(self):
        add(self.p, msg(1, kind="new_request", title="T", text="mô tả", feature_suggest="my-f",
                        attachments=["a", "b"], feature=None))
        rc, out, _ = run(["--all"], self.p)
        self.assertIn('title="T" | suggest=my-f | attach=a;b | text="mô tả"', out)

    def test_stream_live_heartbeat_and_restart(self):
        add(self.p, msg(1))
        env = dict(os.environ, PYTHONIOENCODING="utf-8")

        def start():
            pr = subprocess.Popen([sys.executable, "-I", "-u", SCRIPT, "--inbox", self.p], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=env)
            q = queue.Queue()
            threading.Thread(target=lambda: [q.put(x.decode("utf-8")) for x in pr.stdout], daemon=True).start()
            return pr, q

        pr, q = start()
        try:
            self.assertIn("m261201000001-0001", q.get(timeout=10))
            t0 = time.time()
            add(self.p, msg(2))
            line = q.get(timeout=5)
            self.assertIn("m261201000002-0002", line)
            self.assertLess(time.time() - t0, 3)
            for _ in range(50):
                c = json.load(open(self.cur, encoding="utf-8")) if os.path.exists(self.cur) else {}
                if c.get("heartbeat") and c.get("offset") == os.path.getsize(self.p):
                    break
                time.sleep(0.2)
            self.assertAlmostEqual(c["heartbeat"], time.time(), delta=8)
            self.assertEqual(c["offset"], os.path.getsize(self.p))
        finally:
            pr.kill()
            pr.wait()
        add(self.p, msg(3))
        pr, q = start()
        try:
            first = q.get(timeout=10)
            self.assertIn("m261201000003-0003", first)  # chỉ tin mới, không phát lại 1-2
            with self.assertRaises(queue.Empty):
                q.get(timeout=2)
        finally:
            pr.kill()
            pr.wait()


if __name__ == "__main__":
    unittest.main()
