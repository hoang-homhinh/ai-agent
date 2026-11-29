"""Unit test: status_md, describe, inbox (validate + status), tokens."""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from rdoffice import inbox, status_md  # noqa: E402
from rdoffice.describe import classify_prompt, describe  # noqa: E402
from rdoffice.tokens import TokenReader, derive_path  # noqa: E402

REAL_STATUS = os.path.join(ROOT, "docs", "rd", "rd-office-dashboard", "STATUS.md")


class StatusTest(unittest.TestCase):
    def test_real_status(self):
        st = status_md.parse_status(REAL_STATUS)
        self.assertIsNotNone(st)
        self.assertEqual(st["branch"], "feature/rd-office-dashboard")
        roles = [r for r in st["rows"] if r["kind"] == "role"]
        gates = [r for r in st["rows"] if r["kind"] == "gate"]
        self.assertEqual([r["role"] for r in roles], list(range(1, 9)))
        self.assertGreaterEqual(len(gates), 2)
        self.assertEqual(roles[3]["state"], "skipped")  # vai 4 bỏ qua
        self.assertEqual(roles[0]["state"], "done")
        self.assertEqual(gates[0]["label"], "Duyệt requirement")

    def test_norm_state(self):
        n = status_md.norm_state
        self.assertEqual(n("⏭ bỏ qua"), "skipped")
        self.assertEqual(n("✅ xong"), "done")
        self.assertEqual(n("⏳ đang làm"), "running")
        self.assertEqual(n("❌ lỗi"), "failed")
        self.assertEqual(n("FAIL"), "failed")
        self.assertEqual(n(""), "todo")
        self.assertEqual(n("chưa"), "todo")
        self.assertEqual(n("khác"), "other")

    def test_verdict_last_wins_and_gate(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "STATUS.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("- Branch: b\n- Bước hiện tại: ⛔ chờ duyệt\n- Bước tiếp theo: x\n\n"
                    "| Bước | Vai | Trạng thái | Ngày | Ghi chú |\n|---|---|---|---|---|\n"
                    "| 5 | Review | ✅ | | FAIL vòng 1, PASS vòng 2 |\n"
                    "| ⛔ | Duyệt requirement | ✅ | | |\n| ⛔ | Duyệt thiết kế | chưa | | |\n"
                    "| lạ | dòng lạ | x | | |\n")
        st = status_md.parse_status(p)
        self.assertEqual(st["rows"][0]["verdict"], "PASS")
        self.assertEqual(st["active_gate"], 2)
        self.assertEqual(len(st["rows"]), 3)
        self.assertEqual(status_md.gate_file("Duyệt thiết kế", 2), "02_spec.md")
        self.assertIsNone(status_md.parse_status(os.path.join(d, "none.md")))

    def test_discover(self):
        feats, conf = status_md.discover_features([ROOT, ROOT])
        self.assertIn("rd-office-dashboard", feats)
        self.assertEqual(conf, [])


class DescribeTest(unittest.TestCase):
    def test_tools_in_real_events(self):
        log = os.path.join(ROOT, "events.jsonl")
        if not os.path.exists(log):
            self.skipTest("không có events.jsonl")
        seen = set()
        with open(log, encoding="utf-8") as f:
            for ln in f:
                try:
                    e = json.loads(ln)
                except ValueError:
                    continue
                t = e.get("tool_name")
                if t and t not in seen:
                    seen.add(t)
                    out = describe(t, e.get("tool_input"))
                    self.assertTrue(isinstance(out, str) and out, t)
        self.assertIn("Bash", seen)

    def test_samples(self):
        self.assertEqual(describe("Read", {"file_path": "C:\\a\\b.md"}), "Đọc b.md")
        self.assertEqual(describe("Bash", {"command": "ls -la"}), "ls -la")
        self.assertEqual(describe("Bash", {"description": "Chạy test"}), "Chạy test")
        self.assertIn("Giao việc", describe("Agent", {"description": "Bước 1"}))
        self.assertTrue(describe("SendMessage", {}))
        self.assertTrue(describe("Monitor", {}))
        self.assertEqual(describe("LạHoắc", None), "LạHoắc")

    def test_classify(self):
        self.assertEqual(classify_prompt('<agent-message from="a">\n[Subagent hand-back] x'), "handback")
        self.assertEqual(classify_prompt("<task-notification>x"), "system")
        self.assertEqual(classify_prompt("<system-reminder>x"), "system")
        self.assertEqual(classify_prompt("Duyệt đi"), "pm")
        self.assertEqual(classify_prompt(None), "pm")


class InboxTest(unittest.TestCase):
    KF = ("f1", "f2")
    GATES = {"f1": (2, "Duyệt thiết kế")}

    def v(self, body):
        return inbox.validate_message(body, self.KF, self.GATES)

    def bad(self, body):
        with self.assertRaises(inbox.ValidationError):
            self.v(body)

    def test_chat(self):
        self.assertEqual(self.v({"kind": "chat", "text": " hi "})["text"], "hi")
        self.assertEqual(self.v({"kind": "chat", "text": "x", "role": 3, "feature": "f1"})["role"], "rd-3-dev")
        self.assertEqual(self.v({"kind": "chat", "text": "x", "role": "rd-5-reviewer"})["role"], "rd-5-reviewer")
        self.bad({"kind": "chat", "text": ""})
        self.bad({"kind": "chat", "text": "x" * 4001})
        self.bad({"kind": "chat", "text": "x", "feature": "nope"})
        self.bad({"kind": "chat", "text": "x", "role": "rd-9-x"})
        self.bad({"kind": "chat", "text": "x", "role": 9})
        self.bad({"kind": "lạ", "text": "x"})
        self.bad([])

    def test_new_request(self):
        ok = self.v({"kind": "new_request", "title": "T", "text": "mô tả", "feature_suggest": "my-feature",
                     "attachments": ["a.xlsx"]})
        self.assertIsNone(ok["feature"])
        self.assertEqual(ok["feature_suggest"], "my-feature")
        self.bad({"kind": "new_request", "title": "", "text": "x"})
        self.bad({"kind": "new_request", "title": "T", "text": ""})
        self.bad({"kind": "new_request", "title": "T" * 121, "text": "x"})
        self.bad({"kind": "new_request", "title": "T", "text": "x", "feature_suggest": "Sai Mẫu"})
        self.bad({"kind": "new_request", "title": "T", "text": "x", "attachments": ["a"] * 6})
        self.bad({"kind": "new_request", "title": "T", "text": "x", "attachments": ["a" * 301]})

    def test_approve(self):
        ok = self.v({"kind": "approve", "feature": "f1", "gate": 2})
        self.assertEqual((ok["gate"], ok["gate_label"]), (2, "Duyệt thiết kế"))
        self.assertEqual(self.v({"kind": "approve", "feature": "f1"})["gate"], 2)
        self.bad({"kind": "approve", "feature": "f1", "gate": 1})  # chốt đã đổi
        self.bad({"kind": "approve", "feature": "f2", "gate": 1})  # f2 không có chốt
        self.bad({"kind": "approve", "gate": 2})
        self.bad({"kind": "approve", "feature": "f1", "text": "x" * 4001})

    def test_feedback(self):
        self.assertEqual(self.v({"kind": "feedback", "feature": "f1", "text": "sửa"})["gate"], 2)
        self.assertIsNone(self.v({"kind": "feedback", "feature": "f2", "text": "sửa"})["gate"])
        self.bad({"kind": "feedback", "feature": "f1", "text": ""})
        self.bad({"kind": "feedback", "text": "sửa"})

    def test_redo_stop(self):
        self.assertEqual(self.v({"kind": "redo", "feature": "f1", "role": "rd-3-dev", "text": "lý do"})["role"],
                         "rd-3-dev")
        self.bad({"kind": "redo", "feature": "f1", "role": "rd-3-dev", "text": ""})
        self.bad({"kind": "redo", "feature": "f1", "role": "rd-0-x", "text": "a"})
        self.bad({"kind": "redo", "feature": "f1", "text": "a"})
        self.assertIsNone(self.v({"kind": "stop", "feature": "f1", "role": 2})["text"])
        self.bad({"kind": "stop", "feature": "f1"})
        self.bad({"kind": "stop", "role": "rd-2-architect"})

    def test_id_and_append(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "inbox.jsonl")
        m = inbox.make_message(self.v({"kind": "chat", "text": "Xin chào ✅"}), "s1", now=1796000000.5)
        self.assertRegex(m["id"], inbox.ID_RE.pattern)
        inbox.append_message(m, p)
        inbox.append_message(inbox.make_message(self.v({"kind": "chat", "text": "2"})), p)
        with open(p, "ab") as f:
            f.write(b"{hong\n")
        st = inbox.InboxStore(p, os.path.join(d, "c.json"))
        msgs = st.refresh()
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["text"], "Xin chào ✅")
        self.assertEqual(msgs[0]["source"], "dashboard")

    def test_status_and_pending(self):
        main = [{"ts": 110, "name": "PreToolUse", "session": "s1", "command": "x --ack m1-aaaa"},
                {"ts": 130, "name": "Stop", "session": "s2", "text": "khác phiên"},
                {"ts": 140, "name": "Stop", "session": "s1", "text": "Xong…"}]
        msg = {"id": "m1-aaaa", "ts": 100}
        r = inbox.message_status(msg, main)
        self.assertEqual((r["status"], r["reply"]["text"], r["reply"]["truncated"]), ("replied", "Xong…", True))
        self.assertEqual(inbox.message_status({"id": "m2-bbbb", "ts": 100}, main)["status"], "sent")
        self.assertEqual(inbox.message_status({"id": "m1-aaaa", "ts": 500}, main)["status"], "sent")
        ap = [{"id": "m1-aaaa", "kind": "approve", "feature": "f", "gate": 2}]
        self.assertIsNone(inbox.pending_approve_id(ap, {"m1-aaaa": {"status": "replied"}}, "f", 2, "todo"))
        self.assertEqual(inbox.pending_approve_id(ap, {"m1-aaaa": {"status": "received"}}, "f", 2, "todo"), "m1-aaaa")
        self.assertIsNone(inbox.pending_approve_id(ap, {"m1-aaaa": {"status": "received"}}, "f", 2, "done"))


class TokensTest(unittest.TestCase):
    def test_derive_and_outside_root(self):
        self.assertEqual(derive_path("C:/x/s.jsonl", "a1"), "C:/x/s/subagents/agent-a1.jsonl")
        d = tempfile.mkdtemp()
        o = tempfile.mkdtemp()
        p = os.path.join(o, "t.jsonl")
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps({"timestamp": "2026-11-30T00:53:30Z", "message": {
                "id": "a", "model": "m", "usage": {"input_tokens": 1}}}) + "\n")
        self.assertIsNone(TokenReader([d]).for_run(p, 0, 9e9, 9e9))  # ngoài thư mục cho phép
        self.assertEqual(TokenReader([o]).for_run(p, 1796000000, None, 1796000100)["new"], 1)
        self.assertIsNone(TokenReader([o]).for_run(os.path.join(o, "none.jsonl"), 0, 1, 1))


if __name__ == "__main__":
    unittest.main()


class ResumeStartTest(unittest.TestCase):
    """Stop không có Start mới: start = ts của SendMessage gần nhất gửi tới agent đó (nếu có `to`)."""

    def build(self, with_to):
        from rdoffice.state import EventStore
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "docs", "rd", "f"))
        with open(os.path.join(d, "docs", "rd", "f", "STATUS.md"), "w", encoding="utf-8") as f:
            f.write("- Branch: b\n- Bước hiện tại: 1\n- Bước tiếp theo: x\n\n| Bước | Vai | Trạng thái | Ngày | Ghi chú |\n"
                    "|---|---|---|---|---|\n| 1 | BA | ⏳ | | |\n")
        T = 1796000000
        sm = {"tool_input": {"to": "a1"} if with_to else {}}
        evs = [
            {"ts": T, "hook_event_name": "SubagentStart", "session_id": "s", "agent_id": "a1", "agent_type": "rd-1-brse-ba"},
            {"ts": T + 5, "hook_event_name": "PreToolUse", "session_id": "s", "agent_id": "a1", "agent_type": "rd-1-brse-ba",
             "tool_name": "Read", "tool_use_id": "r", "tool_input": {"file_path": os.path.join(d, "docs", "rd", "f", "STATUS.md")}},
            {"ts": T + 50, "hook_event_name": "SubagentStop", "session_id": "s", "agent_id": "a1", "agent_type": "rd-1-brse-ba"},
            dict({"ts": T + 300, "hook_event_name": "PreToolUse", "session_id": "s", "tool_name": "SendMessage",
                  "tool_use_id": "sm"}, **sm),
            {"ts": T + 360, "hook_event_name": "SubagentStop", "session_id": "s", "agent_id": "a1", "agent_type": "rd-1-brse-ba"},
        ]
        with open(os.path.join(d, "events.jsonl"), "w", encoding="utf-8") as f:
            for e in evs:
                f.write(json.dumps(e) + "\n")
        st = EventStore(os.path.join(d, "events.jsonl"), roots=[d], transcript_roots=[d], team_loader=lambda: ({}, []))
        st.refresh(force=True)
        runs = st.build_state("f", None, T + 400)["rooms"][0]["runs"]
        return [round(r["duration_s"]) for r in runs]

    def test_with_to(self):
        self.assertEqual(self.build(True), [50, 60])

    def test_without_to_keeps_old_rule(self):
        self.assertEqual(self.build(False), [50, 0])
