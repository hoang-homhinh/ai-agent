"""Sinh fixture golden G01..G10 (mục 12.3 của spec) vào thư mục tests/golden/<case>/.

Chạy:  python tests/golden/_make_golden.py
`expected.json` được VIẾT TAY ở đây theo bảng kỳ vọng của spec (không sinh từ code), nên
đóng vai trò đáp án độc lập. Chuỗi {CASE} trong fixture được harness thay bằng thư mục tạm.
"""
import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
T0 = 1796000000
AT = {1: "rd-1-brse-ba", 2: "rd-2-architect", 3: "rd-3-dev", 4: "rd-4-ai-ocr", 5: "rd-5-reviewer",
      6: "rd-6-qc", 7: "rd-7-writer", 8: "rd-8-devops"}
LABEL = {1: "BrSE/BA", 2: "Architect", 3: "Dev", 4: "AI/OCR", 5: "Reviewer", 6: "QC", 7: "Writer", 8: "DevOps"}


def line(d):
    return json.dumps(d, ensure_ascii=False)


def ev(name, t, sess="s1", **kw):
    d = {"ts": T0 + t, "hook_event_name": name, "session_id": sess, "cwd": "{CASE}",
         "transcript_path": "{CASE}\\transcripts\\%s.jsonl" % sess}
    d.update(kw)
    return d


def status_path(f):
    return "{CASE}\\docs\\rd\\%s\\STATUS.md" % f


def run(sess, tu, aid, n, s, e, f):
    out = [
        ev("PreToolUse", s, sess, tool_name="Agent", tool_use_id=tu,
           tool_input={"subagent_type": AT[n], "description": "Bước %d: %s" % (n, f),
                       "prompt": "feature: `%s` …" % f}),
        ev("PostToolUse", s, sess, tool_name="Agent", tool_use_id=tu,
           tool_input={"subagent_type": AT[n], "description": "Bước %d: %s" % (n, f)},
           tool_response={"agentId": aid, "status": "async_launched", "isAsync": True}),
        ev("SubagentStart", s, sess, agent_id=aid, agent_type=AT[n]),
        ev("PreToolUse", s + 10, sess, agent_id=aid, agent_type=AT[n], tool_name="Read",
           tool_use_id=tu + "-r", tool_input={"file_path": status_path(f)}),
        ev("PostToolUse", s + 11, sess, agent_id=aid, agent_type=AT[n], tool_name="Read",
           tool_use_id=tu + "-r", tool_input={"file_path": status_path(f)}),
    ]
    if e is not None:
        out.append(ev("SubagentStop", e, sess, agent_id=aid, agent_type=AT[n]))
    return out


def status(f, cur, rows, nxt="…"):
    head = ["# " + f, "- Branch: feature/" + f, "- Bước hiện tại: " + cur, "- Bước tiếp theo: " + nxt, "",
            "| Bước | Vai | Trạng thái | Ngày | Ghi chú |", "|---|---|---|---|---|"]
    return "\n".join(head + ["| " + " | ".join(r) + " |" for r in rows]) + "\n"


def std_rows(states=None, gates=("chưa", "chưa", "chưa"), notes=None):
    """Bảng chuẩn: 1, ⛔1, 2, ⛔2, 3..8, ⛔3."""
    states, notes = states or {}, notes or {}
    g = ["Duyệt requirement", "Duyệt thiết kế", "User tự deploy"]
    rows = []

    def r(n):
        return (str(n), LABEL[n], states.get(n, "chưa"), "2026-11-29" if n in states else "", notes.get(n, ""))
    rows.append(r(1))
    rows.append(("⛔", g[0], gates[0], "", ""))
    rows.append(r(2))
    rows.append(("⛔", g[1], gates[1], "", ""))
    for n in range(3, 9):
        rows.append(r(n))
    rows.append(("⛔", g[2], gates[2], "", ""))
    return rows


class Case:
    def __init__(self, name):
        self.name = name
        self.dir = os.path.join(HERE, name)
        if os.path.isdir(self.dir):
            shutil.rmtree(self.dir)
        os.makedirs(self.dir)

    def write(self, rel, text):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(text.encode("utf-8"))

    def events(self, evs, rel="events.jsonl"):
        self.write(rel, "".join(line(e) + "\n" for e in evs))

    def status(self, f, *a):
        text = a[0] if len(a) == 1 else status(f, *a)
        self.write("docs/rd/%s/STATUS.md" % f, text)

    def meta(self, case, expected):
        self.write("case.json", json.dumps(case, ensure_ascii=False, indent=2) + "\n")
        self.write("expected.json", json.dumps(expected, ensure_ascii=False, indent=2) + "\n")


def done_room(n, **kw):
    d = {"status": "done"}
    d.update(kw)
    return n, d


def g01():
    c = Case("G01_full_pipeline")
    spec = [(1, 0, 100), (2, 200, 400), (3, 500, 900), (4, 1000, 1100), (5, 1200, 1300), (3, 1400, 1600),
            (5, 1700, 1750), (6, 1800, 1900), (7, 2000, 2100), (8, 2200, 2300)]
    evs = []
    for i, (n, s, e) in enumerate(spec, 1):
        evs += run("s1", "tu%d" % i, "a%d" % i, n, s, e, "demo")
    evs.append(ev("Stop", 2310, last_assistant_message="Hoàn tất"))
    c.events(evs)
    done = {n: "✅ xong" for n in range(1, 9)}
    c.status("demo", "Hoàn tất", std_rows(done, ("✅ user duyệt", "✅ user duyệt", "✅ user deploy"),
                                           {5: "FAIL vòng 1, PASS vòng 2"}))
    rooms = {str(n): {"status": "done"} for n in range(1, 9)}
    rooms["1"]["runs"] = [{"round": 1, "status": "done", "duration_s": 100, "desc": "Bước 1: demo"}]
    rooms["3"]["runs"] = [{"round": 1, "status": "done", "duration_s": 400},
                          {"round": 2, "status": "done", "duration_s": 200}]
    rooms["5"]["runs"] = [{"round": 1, "status": "done", "duration_s": 100},
                          {"round": 2, "status": "done", "duration_s": 50}]
    c.meta({"now": T0 + 3000, "feature": "demo"},
           {"selected_feature": "demo", "events_total": 61, "bad_lines": 0, "rooms": rooms,
            "room_keys": [str(n) for n in range(1, 9)], "verdicts": {"5": "PASS"},
            "gates": ["done", "done", "done"], "active_gate": None, "folder_at": "lead", "warnings": [],
            "lead_state": "waiting_pm", "attention": []})


def g02():
    c = Case("G02_parallel_sessions")
    evs = run("s1", "tu1", "b1", 3, 0, None, "alpha") + run("s2", "tu2", "c1", 6, 5, None, "beta")
    evs.append(ev("PreToolUse", 20, "s2", agent_id="c1", agent_type=AT[6], tool_name="Read", tool_use_id="x20",
                  tool_input={"file_path": status_path("beta")}))
    c.events(evs)
    c.status("alpha", status("alpha", "3 – Dev", std_rows({1: "✅", 2: "✅", 3: "⏳", 4: "⏭ bỏ qua (không có AI/OCR)"},
                                                           ("✅", "✅", "chưa"))))
    c.status("beta", status("beta", "6 – QC", std_rows({1: "✅", 2: "✅", 6: "⏳"}, ("✅", "✅", "chưa"))))
    c.meta({"now": T0 + 60, "feature": None,
            "steps": [
                {"feature": "alpha", "expect": {
                    "selected_feature": "alpha", "room_keys": ["1", "2", "3", "4"],
                    "rooms": {"3": {"status": "running"}, "4": {"status": "skipped"}}, "warnings": []}},
                {"feature": "beta", "expect": {
                    "selected_feature": "beta", "room_keys": ["1", "2", "6"],
                    "rooms": {"6": {"status": "running"}}, "warnings": []}}]},
           {"selected_feature": "beta"})


def g03():
    c = Case("G03_parallel_roles")
    c.events(run("s1", "tu1", "r1", 5, 0, None, "gamma") + run("s1", "tu2", "q1", 6, 30, None, "gamma"))
    c.status("gamma", status("gamma", "5 – Review", std_rows({5: "⏳", 6: "⏳"})))
    c.meta({"now": T0 + 100, "feature": "gamma"},
           {"room_keys": ["5", "6"], "rooms": {"5": {"status": "running"}, "6": {"status": "running"}},
            "warnings": [{"code": "parallel_roles", "roles": [5, 6]}], "folder_at": "room-6"})


def g04():
    c = Case("G04_stale")
    evs = run("s1", "tu1", "d1", 3, 0, None, "delta")
    evs.append(ev("PreToolUse", 100, "s1", agent_id="d1", agent_type=AT[3], tool_name="Bash",
                  tool_use_id="bash1", tool_input={"description": "Chạy test"}))
    c.events(evs)
    c.status("delta", status("delta", "3 – Dev", std_rows({3: "⏳"})))
    c.meta({"now": T0 + 1901, "feature": "delta"},
           {"room_keys": ["3"], "rooms": {"3": {"status": "stale", "runs": [
               {"round": 1, "status": "stale", "duration_s": 1901}]}},
            "current_tools": {"3": "Bash"}, "warnings": [{"code": "stale", "roles": [3]}],
            "folder_at": "room-3", "lead_state": "idle"})


def g05():
    c = Case("G05_log_robust")
    old = [ev("SubagentStart", 0, agent_id="e1", agent_type=AT[1]),
           ev("PostToolUse", 6, agent_id="e1", agent_type=AT[1], tool_name="Read", tool_use_id="r5",
              tool_input={"file_path": status_path("eps5")}),
           ev("PreToolUse", 5, agent_id="e1", agent_type=AT[1], tool_name="Read", tool_use_id="r5",
              tool_input={"file_path": status_path("eps5")})]
    c.events(old, "events.jsonl.old")
    partial = ('{"ts": 1796000070, "hook_event_name": "SubagentStart", "agent_id": "e2", '
               '"agent_type": "rd-2-architect", "session_id": "s1"')
    c.write("events.jsonl", line(ev("SubagentStop", 50, agent_id="e1", agent_type=AT[1])) + "\n"
            + '{"ts": 1796000060, "hook_event_name": "PreTo\n' + partial)
    c.write("new_events.jsonl", line(ev("SubagentStop", 90, agent_id="e2", agent_type=AT[2])) + "\n")
    c.status("eps5", status("eps5", "2 – Architect", std_rows({1: "✅"})))
    c.meta({"now": T0 + 100, "feature": "eps5",
            "steps": [
                {"append": "}\n", "now": T0 + 100, "expect": {
                    "events_total": 5, "bad_lines": 1, "room_keys": ["1", "2"],
                    "rooms": {"2": {"status": "running"}}}},
                {"rotate_file": "new_events.jsonl", "now": T0 + 100, "expect": {
                    "events_total": 6, "bad_lines": 1, "room_keys": ["1", "2"],
                    "rooms": {"1": {"status": "done"}, "2": {"status": "done", "runs": [
                        {"round": 1, "status": "done", "duration_s": 20}]}}}}]},
           {"events_total": 4, "bad_lines": 1, "room_keys": ["1"],
            "rooms": {"1": {"status": "done", "runs": [{"round": 1, "status": "done", "duration_s": 50}]}}})


def g06():
    c = Case("G06_resume")
    evs = run("s1", "tu1", "a8", 1, 0, 50, "zeta6")
    evs += [ev("UserPromptSubmit", 51, prompt='<agent-message from="a8">\n[Subagent hand-back] xong bước 1'),
            ev("PreToolUse", 300, tool_name="SendMessage", tool_use_id="sm1", tool_input={}),
            ev("SubagentStart", 301, agent_id="a8", agent_type=AT[1]),
            ev("SubagentStop", 305, agent_id="x9", agent_type=""),
            ev("SubagentStop", 360, agent_id="a8", agent_type=AT[1])]
    c.events(evs)
    c.status("zeta6", status("zeta6", "1 – BA", std_rows({1: "✅"})))
    c.meta({"now": T0 + 400, "feature": "zeta6"},
           {"room_keys": ["1"], "rooms": {"1": {"status": "done", "runs": [
               {"round": 1, "status": "done", "duration_s": 50, "desc": "Bước 1: zeta6"},
               {"round": 2, "status": "done", "duration_s": 59, "desc": "Tiếp tục theo tin nhắn Team Lead"}]}},
            "log_kinds": {"handback": 1}})


def g07():
    c = Case("G07_chat")
    evs = [ev("PreToolUse", 50, tool_name="Read", tool_use_id="m50", tool_input={"file_path": status_path("chat7")}),
           ev("Stop", 105, last_assistant_message="cũ"),
           ev("PreToolUse", 110, tool_name="Bash", tool_use_id="k1",
              tool_input={"command": "python watch_inbox.py --ack m261201000100-0001"}),
           ev("PostToolUse", 111, tool_name="Bash", tool_use_id="k1",
              tool_input={"command": "python watch_inbox.py --ack m261201000100-0001"}),
           ev("Stop", 130, last_assistant_message="Trả lời 1"),
           ev("PreToolUse", 210, tool_name="Bash", tool_use_id="k2",
              tool_input={"command": "python watch_inbox.py --ack m261201000200-0002"})]
    c.events(evs)
    c.status("chat7", status("chat7", "⛔ chờ user duyệt thiết kế",
                             std_rows({1: "✅", 2: "✅"}, ("✅ user duyệt", "chưa", "chưa"))))
    c.write("docs/rd/chat7/02_spec.md", "# spec\n")

    def m(i, ts, kind, **kw):
        d = {"v": 1, "id": "m26120100%02d00-000%d" % (i, i), "ts": T0 + ts, "source": "dashboard", "kind": kind,
             "feature": "chat7", "session_id": "s1", "role": None, "gate": None, "gate_label": None,
             "title": None, "attachments": [], "feature_suggest": None}
        d.update(kw)
        return d
    c.write("inbox.jsonl", "".join(line(x) + "\n" for x in [
        m(1, 100, "chat", text="Chào"),
        m(2, 200, "approve", gate=2, gate_label="Duyệt thiết kế", text="Duyệt"),
        m(3, 300, "feedback", gate=2, gate_label="Duyệt thiết kế", text="Sửa thêm")]))
    c.write(".inbox_cursor.json", json.dumps({"offset": 0, "ino": 0, "heartbeat": T0 + 395}))
    c.meta({"now": T0 + 400, "feature": "chat7"},
           {"messages": [{"id": "m261201000100-0001", "status": "replied", "reply_text": "Trả lời 1"},
                         {"id": "m261201000200-0002", "status": "received"},
                         {"id": "m261201000300-0003", "status": "sent"}],
            "watcher_alive": True, "active_gate": 2,
            "gate_box": {"files": ["02_spec.md"], "pending_approve_id": "m261201000200-0002"},
            "folder_at": "pm", "attention": ["gate"], "gates": ["done", "todo", "todo"]})


def g08():
    c = Case("G08_tokens")
    tp = "{CASE}\\transcripts\\s1\\subagents\\agent-t1.jsonl"
    evs = [ev("SubagentStart", 0, agent_id="t1", agent_type=AT[2]),
           ev("PreToolUse", 5, agent_id="t1", agent_type=AT[2], tool_name="Read", tool_use_id="t5",
              tool_input={"file_path": status_path("tok8")}),
           ev("SubagentStop", 60, agent_id="t1", agent_type=AT[2], agent_transcript_path=tp),
           ev("SubagentStart", 300, agent_id="t1", agent_type=AT[2]),
           ev("SubagentStop", 330, agent_id="t1", agent_type=AT[2], agent_transcript_path=tp)]
    c.events(evs)

    def tr(ts, mid, model, i, cc, cr, o):
        d = {"timestamp": ts, "message": {"model": model, "usage": {
            "input_tokens": i, "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr,
            "output_tokens": o}}}
        if mid:
            d["message"]["id"] = mid
        return line(d)
    lines = [tr("2026-11-30T00:53:30Z", "msgA", "claude-opus-5-5", 2, 100, 0, 50)] * 3
    lines += [tr("2026-11-30T00:53:35Z", None, "claude-opus-5-5", 99, 99, 99, 99),
              tr("2026-11-30T00:53:40Z", "msgB", "claude-opus-5-5", 2, 10, 100, 20),
              tr("2026-11-30T00:58:30Z", "msgC", "claude-sonnet-5-5", 1, 0, 200, 5)]
    c.write("transcripts/s1/subagents/agent-t1.jsonl", "\n".join(lines) + "\n")
    c.status("tok8", status("tok8", "2 – Architect", std_rows({2: "⏳"})))
    c.meta({"now": T0 + 400, "feature": "tok8"},
           {"tokens": {"t1#1": {"new": 184, "cache_read": 100, "model": "claude-opus-5-5"},
                       "t1#2": {"new": 6, "cache_read": 200, "model": "claude-sonnet-5-5"}}})


def g09():
    c = Case("G09_permission")
    evs = run("s1", "tu1", "p1", 3, 0, None, "perm9")
    evs += [ev("PreToolUse", 12, agent_id="p1", agent_type=AT[3], tool_name="Bash", tool_use_id="pb",
               tool_input={"command": "ls"}),
            ev("PermissionRequest", 13, agent_id="p1", agent_type=AT[3], tool_name="Bash")]
    c.events(evs)
    c.write("step1.jsonl", line(ev("PostToolUse", 50, agent_id="p1", agent_type=AT[3], tool_name="Bash",
                                   tool_use_id="pb", tool_input={"command": "ls"})) + "\n")
    c.write("step2.jsonl", line(ev("Notification", 70, notification_type="permission_prompt")) + "\n")
    c.status("perm9", status("perm9", "3 – Dev", std_rows({3: "⏳"})))
    c.meta({"now": T0 + 40, "feature": "perm9", "steps": [
        {"append_file": "step1.jsonl", "now": T0 + 60, "expect": {
            "rooms": {"3": {"status": "running"}}, "attention": []}},
        {"append_file": "step2.jsonl", "now": T0 + 80, "expect": {
            "lead_state": "waiting_perm", "attention": ["permission"]}}]},
           {"rooms": {"3": {"status": "waiting_perm"}}, "attention": ["permission"]})


def g10():
    c = Case("G10_multi_feature")
    evs = run("s1", "tua", "a", 3, 0, None, "alpha10") + run("s1", "tub", "b", 2, 10, 50, "beta10")
    c.events(evs)
    c.write("step1.jsonl", "".join(line(e) + "\n" for e in run("s1", "tux", "x", 3, 110, None, "beta10")))
    c.write("step2.jsonl", "".join(line(e) + "\n" for e in run("s1", "tuy", "y", 1, 130, None, "gamma10")))
    c.status("alpha10", status("alpha10", "3 – Dev", std_rows({1: "✅", 2: "✅", 3: "⏳"}, ("✅", "✅", "chưa"))))
    c.status("beta10", status("beta10", "3 – Dev (chờ Minh)", std_rows({1: "✅", 2: "✅"}, ("✅", "✅", "chưa"))))
    c.status("gamma10", status("gamma10", "1 – BA", std_rows()))
    c.meta({"now": T0 + 100, "feature": None, "steps": [
        {"append_file": "step1.jsonl", "now": T0 + 120, "expect": {"board": {
            "features": {"beta10": {"state": "running"}},
            "warnings": [{"code": "role_double_booked", "roles": [3]}]}}},
        {"append_file": "step2.jsonl", "now": T0 + 140, "expect": {"board": {
            "warnings": [{"code": "role_double_booked", "roles": [3]}, {"code": "too_many_features"}]}}}]},
           {"board": {
               "features": {
                   "alpha10": {"state": "running", "need_role": 3, "folder_at": "desk-3", "waiting": False},
                   "beta10": {"state": "queued", "need_role": 3, "folder_at": "desk-3", "waiting": True},
                   "gamma10": {"state": "ready", "need_role": 1, "folder_at": "lead"}},
               "people": {"3": {"status": "running", "doing": "alpha10", "queue": ["beta10"]},
                          "2": {"status": "done"}},
               "warnings": []}})


if __name__ == "__main__":
    for fn in (g01, g02, g03, g04, g05, g06, g07, g08, g09, g10):
        fn()
    print("OK")
