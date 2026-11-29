"""EventStore + build_state: dựng trạng thái phòng R&D từ events.jsonl (mục 6, 7).

Mọi luật là Python xác định; không gọi model, không gọi mạng (BR-17).
"""
import bisect
import json
import os
import re
import threading
import time
from urllib.parse import quote

from . import status_md
from .describe import SKIP_LOG_TOOLS, classify_prompt, describe
from .inbox import InboxStore, message_status, pending_approve_id
from .jsonl_reader import IncrementalJsonlReader
from .team import load_team
from .tokens import TokenReader, derive_path

ROLE_RE = re.compile(r"^rd-(\d)-")
ROLES = {
    1: ("rd-1-brse-ba", "BA"), 2: ("rd-2-architect", "Architect"), 3: ("rd-3-dev", "Dev"),
    4: ("rd-4-ai-ocr", "AI/OCR"), 5: ("rd-5-reviewer", "Review"), 6: ("rd-6-qc", "QC"),
    7: ("rd-7-writer", "Tài liệu"), 8: ("rd-8-devops", "DevOps"),
}
STALE_SEC = 1800
SYMS = ("●", "▲", "■", "◆")
LIVE = ("running", "waiting_perm")
LATE_POST_SEC = 3  # PostToolUse đến muộn ngay sau Stop thì không tạo lượt mới

_R1 = re.compile(r"docs[\\/]+rd[\\/]+([A-Za-z0-9][\w.-]*)")
_R2 = re.compile(r"(?i:feature)[^\w\n]{0,4}`?([a-z0-9][a-z0-9-]+)")
_ROOT_RE = re.compile(r"(?i)^([a-z]:[\\/].*?)[\\/]docs[\\/]rd[\\/][^\\/]+[\\/]")
_AGENT_FROM = re.compile(r'<agent-message from="(\w+)"')
_PERM_TOOL = re.compile(r"permission to use (\w+)", re.I)
_INBOX_ID = re.compile(r"m\d{12}-[0-9a-f]{4}")
_TI_KEYS = ("file_path", "path", "command", "pattern", "description", "prompt")


_ROLE_CACHE = {}


def role_of(agent_type):
    try:
        return _ROLE_CACHE[agent_type]
    except KeyError:
        pass
    except TypeError:
        return None
    m = ROLE_RE.match(agent_type or "")
    r = int(m.group(1)) if m and int(m.group(1)) in ROLES else None
    if len(_ROLE_CACHE) < 1000:
        _ROLE_CACHE[agent_type] = r
    return r


def sym_for(i):
    base, rnd = SYMS[i % 4], i // 4
    return base + (str(rnd + 1) if rnd else "")


def _cut(s, n):
    s = s or ""
    return s if len(s) <= n else s[:n] + "…"


# ====================================================================== EventStore
class EventStore:
    def __init__(self, log_path, roots=(), old_path=None, transcript_roots=None, inbox_path=None,
                 cursor_path=None, stale_sec=STALE_SEC, team_loader=None, min_interval=1.0):
        self.log_path = log_path
        self.reader = IncrementalJsonlReader(log_path, old_path or log_path + ".old", read_old_first=True)
        self.explicit_roots = [os.path.abspath(r) for r in roots]
        self.auto_roots = []
        self._root_seen = set()
        self.events = []
        self.bad_lines = 0
        self.stale_sec = stale_sec
        self.tokens = TokenReader(transcript_roots)
        self.inbox = InboxStore(inbox_path, cursor_path) if inbox_path else None
        self.team_loader = team_loader or load_team
        self.min_interval = min_interval
        self._last_refresh = 0.0
        self.lock = threading.RLock()
        self._analysis = None
        self._analysis_key = None
        self._state_cache = {}

    # ---- nạp dữ liệu
    def roots(self):
        out = []
        for r in self.explicit_roots + self.auto_roots:
            if r not in out:
                out.append(r)
        return out

    def _ingest(self, line):
        try:
            e = json.loads(line)
        except ValueError:
            self.bad_lines += 1
            return
        if not isinstance(e, dict):
            self.bad_lines += 1
            return
        ts = e.get("ts")
        if isinstance(ts, bool) or not isinstance(ts, (int, float)) or not isinstance(e.get("hook_event_name"), str):
            return
        ti = e.get("tool_input") if isinstance(e.get("tool_input"), dict) else {}
        strings = [ti.get(k) for k in _TI_KEYS] + [e.get("prompt")]
        cands = []
        is_agent = e.get("tool_name") == "Agent"
        for s in strings:
            if not isinstance(s, str) or not s:
                continue
            for m in _R1.finditer(s):
                cands.append(m.group(1))
            if is_agent:
                for m in _R2.finditer(s):
                    cands.append(m.group(1))
        if cands:
            e["_cand"] = tuple(c for c in (x.rstrip(".-") for x in cands) if c)
        for k in ("file_path", "path"):
            v = ti.get(k)
            if isinstance(v, str):
                m = _ROOT_RE.match(v)
                if m and m.group(1) not in self._root_seen:
                    self._root_seen.add(m.group(1))
                    if os.path.isdir(os.path.join(m.group(1), "docs", "rd")):
                        self.auto_roots.append(os.path.abspath(m.group(1)))
        self.events.append(e)

    def refresh(self, force=False):
        with self.lock:
            now = time.monotonic()
            if not force and now - self._last_refresh < self.min_interval:
                return False
            self._last_refresh = now
            n0 = len(self.events)
            for line in self.reader.read_new():
                self._ingest(line)
            if self.inbox:
                self.inbox.refresh()
            return len(self.events) != n0

    # ---- phân tích
    def analysis(self):
        known, conflicts = status_md.discover_features(self.roots())
        key = (len(self.events), tuple(sorted(known)), tuple(self.roots()))
        if self._analysis_key != key:
            self._analysis = _analyze(self, known, conflicts)
            self._analysis_key = key
        return self._analysis

    def build_state(self, feature=None, session=None, now=None):
        now = time.time() if now is None else now
        with self.lock:
            state = _build_state(self, feature, session, now)
            # tên đội đọc lại mỗi lần (file nhỏ) nên không nằm trong cache
            team, team_warn = self.team_loader()
            out = dict(state)
            out["team"] = team
            out["warnings"] = list(state["warnings"]) + list(team_warn)
            return out


def build_state(store, feature=None, session=None, now=None):
    return store.build_state(feature, session, now)


# ====================================================================== phân tích 1 lượt
class _A:
    pass


def _new_run(aid, atype, role, sid, k, ts, inferred):
    return {"run_id": f"{aid}#{k}", "agent_id": aid, "agent_type": atype, "role": role, "session": sid,
            "k": k, "start": ts, "end": None, "start_inferred": inferred, "end_source": None,
            "last_event_ts": ts, "tools": 0, "tool_counts": {}, "files": [], "last_pre": None,
            "waiting_perm": None, "own_mention": None, "tp": None, "agent_tp": None,
            "feature": None, "desc": "", "round": 1}


def _rel(path, roots_norm):
    """roots_norm: [(normcase(abspath(root)) + sep, độ dài)]. Đường dẫn tương đối với root nếu được."""
    p = os.path.normcase(path)
    for rn, n in roots_norm:
        if p.startswith(rn):
            return path[n:].replace("\\", "/")
    return path


def _analyze(store, known, conflicts):
    A = _A()
    known_set = set(known)
    roots = [(os.path.normcase(os.path.abspath(r)) + os.sep, len(os.path.abspath(r)) + 1) for r in store.roots()]
    evs = sorted(store.events, key=lambda e: e["ts"])

    sessions = {}      # sid -> dict
    runs = []
    runs_by_agent = {}
    open_run = {}
    launches = {}      # tool_use_id -> launch
    agent_launch = {}  # agent_id -> launch
    mains = {}         # sid -> main state
    log = []
    main_evs = []
    sends = {}         # agent_id -> [ts] của SendMessage (phiên chính) gửi tới agent đó

    def infer_start(a, t):
        """Lượt nối tiếp không có SubagentStart: start = SendMessage gần nhất gửi tới agent sau lượt trước."""
        prev = runs_by_agent.get(a)
        lo = prev[-1]["end"] if prev and prev[-1]["end"] is not None else -1
        c = [x for x in sends.get(a, ()) if lo < x <= t]
        return max(c) if c else t

    def sess(sid, e):
        s = sessions.get(sid)
        if s is None:
            s = sessions[sid] = {"id": sid, "short": sid[:8], "cwd": e.get("cwd"), "last_ts": e["ts"],
                                 "m_ts": [], "m_f": [], "features": set(), "main_last": None}
        s["last_ts"] = e["ts"]
        if e.get("cwd") and not s["cwd"]:
            s["cwd"] = e.get("cwd")
        return s

    def mainstate(sid):
        m = mains.get(sid)
        if m is None:
            m = mains[sid] = {"last_ts": None, "last_name": None, "last_pre": None, "last_stop": None,
                              "perm": None}
        return m

    for e in evs:
        name, ts = e["hook_event_name"], e["ts"]
        sid = e.get("session_id") or "?"
        aid = e.get("agent_id") or None
        atype = e.get("agent_type") or ""
        tool = e.get("tool_name")
        ti = e.get("tool_input") if isinstance(e.get("tool_input"), dict) else {}
        S = sess(sid, e)

        if aid and role_of(atype) is None and aid not in runs_by_agent:
            continue  # agent không phải rd

        feats = [c for c in e.get("_cand", ()) if c in known_set]
        for f in feats:
            S["m_ts"].append(ts)
            S["m_f"].append(f)
            S["features"].add(f)

        if not aid and name == "PreToolUse" and tool == "SendMessage" and isinstance(ti.get("to"), str):
            sends.setdefault(ti["to"], []).append(ts)

        # ---- khởi chạy từ phiên chính
        if not aid and name in ("PreToolUse", "PostToolUse") and tool == "Agent":
            tu = e.get("tool_use_id")
            if name == "PreToolUse":
                if role_of(ti.get("subagent_type")) is not None:
                    launches[tu] = {"desc": ti.get("description") or "", "prompt": ti.get("prompt") or "",
                                    "ts": ts, "feats": feats}
            else:
                tr = e.get("tool_response") if isinstance(e.get("tool_response"), dict) else {}
                if tr.get("agentId"):
                    l = launches.get(tu)
                    if l is None and role_of(ti.get("subagent_type")) is not None:
                        l = {"desc": ti.get("description") or "", "prompt": "", "ts": ts, "feats": feats}
                    if l is not None:
                        agent_launch[tr["agentId"]] = l

        run = open_run.get(aid) if aid else None
        actor_state = None  # nơi lưu waiting_perm/last_pre của actor

        # ---- subagent
        if aid:
            role = role_of(atype) or (runs_by_agent[aid][-1]["role"] if aid in runs_by_agent else None)
            if name == "SubagentStart":
                if run is not None:
                    run["end"], run["end_source"] = ts, "restart"
                lst = runs_by_agent.setdefault(aid, [])
                run = _new_run(aid, atype, role, sid, len(lst) + 1, ts, False)
                lst.append(run)
                runs.append(run)
                open_run[aid] = run
                log.append({"ts": ts, "who": atype, "role": role, "kind": "start", "text": "Bắt đầu làm việc",
                            "detail": None, "run": run})
            elif name == "SubagentStop":
                if run is None:
                    lst = runs_by_agent.setdefault(aid, [])
                    run = _new_run(aid, atype, role, sid, len(lst) + 1, infer_start(aid, ts), True)
                    lst.append(run)
                    runs.append(run)
                else:
                    open_run.pop(aid, None)
                run["end"], run["end_source"] = ts, "stop"
                run["last_event_ts"] = max(run["last_event_ts"], ts)
                if e.get("agent_transcript_path"):
                    run["agent_tp"] = e["agent_transcript_path"]
                if e.get("transcript_path") and not run["tp"]:
                    run["tp"] = e["transcript_path"]
                log.append({"ts": ts, "who": atype or run["agent_type"], "role": run["role"], "kind": "stop",
                            "text": "Hoàn thành, bàn giao", "detail": None, "run": run})
                continue
            elif name in ("PreToolUse", "PostToolUse"):
                if run is None:
                    prev = runs_by_agent.get(aid)
                    if (name == "PostToolUse" and prev and prev[-1]["end"] is not None
                            and ts - prev[-1]["end"] <= LATE_POST_SEC):
                        continue
                    lst = runs_by_agent.setdefault(aid, [])
                    run = _new_run(aid, atype, role, sid, len(lst) + 1, infer_start(aid, ts), True)
                    lst.append(run)
                    runs.append(run)
                    open_run[aid] = run
            if run is not None and name not in ("SubagentStop",):
                run["last_event_ts"] = max(run["last_event_ts"], ts)
                if feats and run["own_mention"] is None:
                    run["own_mention"] = feats[0]
                if e.get("transcript_path") and not run["tp"]:
                    run["tp"] = e["transcript_path"]
            actor_state = run
        else:
            if name in ("Notification",) and e.get("notification_type") != "permission_prompt":
                continue  # thông báo thường: không tính là hoạt động của Team Lead
            if name in ("SubagentStart", "SubagentStop"):
                continue
            actor_state = mainstate(sid)
            actor_state["last_ts"], actor_state["last_name"] = ts, name
            S["main_last"] = ts

        # ---- chờ quyền: xóa khi actor có sự kiện mới
        if actor_state is not None and actor_state["waiting_perm" if aid else "perm"]:
            wp = actor_state["waiting_perm" if aid else "perm"]
            if ts > wp["ts"] and name not in ("PermissionRequest", "Notification"):
                actor_state["waiting_perm" if aid else "perm"] = None

        # ---- công cụ
        if name == "PreToolUse":
            text = describe(tool, ti)
            pre = {"tool_use_id": e.get("tool_use_id"), "name": tool, "text": text, "ts": ts, "closed": False}
            if aid and run is not None:
                run["last_pre"] = pre
                run["tools"] += 1
                run["tool_counts"][tool] = run["tool_counts"].get(tool, 0) + 1
                fp = ti.get("file_path")
                if isinstance(fp, str) and fp not in run["files"] and len(run["files"]) < 50:
                    run["files"].append(_rel(fp, roots))
            elif not aid:
                actor_state["last_pre"] = pre
            if tool not in SKIP_LOG_TOOLS:
                log.append({"ts": ts, "who": atype if aid else "lead", "role": (run["role"] if run else None) if aid else 0,
                            "kind": "tool", "text": text, "detail": None, "run": run if aid else None,
                            "session": sid})
            if not aid and isinstance(ti.get("command"), str):
                main_evs.append({"ts": ts, "name": name, "session": sid, "command": ti["command"]})
        elif name == "PostToolUse":
            lp = (run["last_pre"] if aid and run is not None else (actor_state or {}).get("last_pre") if not aid else None)
            if lp and lp["tool_use_id"] == e.get("tool_use_id"):
                lp["closed"] = True
        elif name in ("PermissionRequest", "Notification"):
            tname = e.get("tool_name")
            if not tname:
                m = _PERM_TOOL.search(e.get("message") or "")
                tname = m.group(1) if m else None
            target = None
            if aid and run is not None:
                target = run
            elif tname:
                cand = [r for r in open_run.values() if r["last_pre"] and r["last_pre"]["name"] == tname
                        and not r["last_pre"]["closed"]]
                if cand:
                    target = max(cand, key=lambda r: r["last_pre"]["ts"])
            wp = {"tool_name": tname, "message": _cut(e.get("message"), 300), "ts": ts}
            if target is not None:
                target["waiting_perm"] = wp
                log.append({"ts": ts, "who": target["agent_type"], "role": target["role"], "kind": "perm",
                            "text": "Chờ cấp quyền" + (f": {tname}" if tname else ""), "detail": None,
                            "run": target})
            else:
                mainstate(sid)["perm"] = wp
                log.append({"ts": ts, "who": "lead", "role": 0, "kind": "perm", "run": None, "session": sid,
                            "text": "Chờ cấp quyền" + (f": {tname}" if tname else ""), "detail": None})
        elif name == "UserPromptSubmit" and not aid:
            p = e.get("prompt") or ""
            kind = classify_prompt(p)
            main_evs.append({"ts": ts, "name": name, "session": sid, "prompt": p})
            if kind == "handback":
                m = _AGENT_FROM.match(p)
                hid = m.group(1) if m else None
                r = open_run.get(hid) if hid else None
                who_role = None
                if r is not None:
                    r["end"], r["end_source"] = ts, "handback"
                    open_run.pop(hid, None)
                    who_role = r["role"]
                elif hid and hid in runs_by_agent:
                    who_role = runs_by_agent[hid][-1]["role"]
                log.append({"ts": ts, "who": "lead", "role": who_role, "kind": "handback",
                            "text": "Nhận bàn giao", "detail": _cut(p, 1000), "run": None, "session": sid})
            elif kind == "pm":
                log.append({"ts": ts, "who": "pm", "role": None, "kind": "pm", "text": _cut(p, 140),
                            "detail": _cut(p, 1000), "run": None, "session": sid})
        elif name == "Stop" and not aid:
            txt = e.get("last_assistant_message") or ""
            mainstate(sid)["last_stop"] = {"ts": ts, "text": txt}
            main_evs.append({"ts": ts, "name": name, "session": sid, "text": txt})
            if txt:
                log.append({"ts": ts, "who": "lead", "role": 0, "kind": "reply", "text": _cut(txt, 140),
                            "detail": _cut(txt, 1000), "run": None, "session": sid})

    # ---- gán feature cho từng lượt
    def feat_at(sid, ts):
        s = sessions.get(sid)
        if not s or not s["m_ts"]:
            return None
        i = bisect.bisect_right(s["m_ts"], ts)
        return s["m_f"][i - 1] if i else None

    for aid, lst in runs_by_agent.items():
        lst.sort(key=lambda r: r["start"])
        for i, r in enumerate(lst):
            r["k"] = i + 1
            r["run_id"] = f"{aid}#{i + 1}"
    for r in runs:
        launch = agent_launch.get(r["agent_id"]) if r["k"] == 1 else None
        r["desc"] = (launch["desc"] if launch else "") if r["k"] == 1 else "Tiếp tục theo tin nhắn Team Lead"
        r["_launch_feats"] = launch["feats"] if launch else []
    for aid, lst in runs_by_agent.items():
        prev = None
        for r in lst:
            f = None
            if r["_launch_feats"]:
                f = r["_launch_feats"][0]
            elif prev is not None and prev["feature"]:
                f = prev["feature"]
            elif r["own_mention"]:
                f = r["own_mention"]
            else:
                f = feat_at(r["session"], r["start"])
            r["feature"] = f
            if f:
                sessions[r["session"]]["features"].add(f)
            prev = r
    runs.sort(key=lambda r: r["start"])
    counter = {}
    for r in runs:
        key = (r["feature"], r["role"])
        counter[key] = counter.get(key, 0) + 1
        r["round"] = counter[key]

    first_seen, last_mention = {}, {}
    for s in sessions.values():
        for ts, f in zip(s["m_ts"], s["m_f"]):
            first_seen[f] = min(first_seen.get(f, ts), ts)
            last_mention[f] = max(last_mention.get(f, ts), ts)
    for r in runs:
        if r["feature"]:
            first_seen[r["feature"]] = min(first_seen.get(r["feature"], r["start"]), r["start"])

    A.known, A.conflicts = known, conflicts
    A.sessions, A.runs, A.mains, A.log, A.main_evs = sessions, runs, mains, log, main_evs
    A.first_seen, A.last_mention = first_seen, last_mention
    A.feat_at = feat_at
    return A


# ====================================================================== views
def _run_status(r, now, stale):
    if r["end"] is not None:
        return "done"
    if now - r["last_event_ts"] > stale:
        return "stale"
    if r["waiting_perm"]:
        return "waiting_perm"
    return "running"


def _run_view(store, r, now, sym=None):
    status = _run_status(r, now, store.stale_sec)
    cur = None
    lp = r["last_pre"]
    if lp and not lp["closed"] and status != "done":
        cur = {"name": lp["name"], "text": lp["text"], "since": lp["ts"]}
    path = r["agent_tp"] or derive_path(r["tp"], r["agent_id"])
    return {"run_id": r["run_id"], "agent_id": r["agent_id"], "session": r["session"], "role": r["role"],
            "feature": r["feature"], "sym": sym, "round": r["round"], "desc": r["desc"],
            "start": r["start"], "end": r["end"], "start_inferred": r["start_inferred"],
            "end_source": r["end_source"], "status": status,
            "duration_s": round((r["end"] if r["end"] is not None else now) - r["start"], 3),
            "last_event_ts": r["last_event_ts"], "tools": r["tools"], "tool_counts": dict(r["tool_counts"]),
            "files": list(r["files"]), "current_tool": cur, "activity": lp["text"] if lp else "",
            "waiting_perm": dict(r["waiting_perm"]) if r["waiting_perm"] and status != "done" else None,
            "tokens": store.tokens.for_run(path, r["start"], r["end"], now)}


def _lead_view(A, store, sid, now):
    if not sid or sid not in A.mains:
        return {"session": sid, "state": "idle", "activity": "", "since": None, "waiting_perm": None}
    m = A.mains[sid]
    if m["perm"]:
        st = "waiting_perm"
    elif m["last_ts"] is None or now - m["last_ts"] > store.stale_sec:
        st = "idle"
    elif m["last_name"] == "Stop":
        st = "waiting_pm"
    else:
        st = "working"
    return {"session": sid, "state": st, "activity": m["last_pre"]["text"] if m["last_pre"] else "",
            "since": m["last_ts"], "waiting_perm": dict(m["perm"]) if m["perm"] else None}


def _lead_session(A, sids):
    best, best_ts = None, -1
    for sid in sids:
        m = A.mains.get(sid)
        if m and m["last_ts"] is not None and m["last_ts"] > best_ts:
            best, best_ts = sid, m["last_ts"]
    return best


def _doc_url(feature, name):
    return f"/api/doc?feature={quote(feature)}&path={quote(name)}"


def _outputs(fdir, feature, n):
    try:
        names = sorted(os.listdir(fdir))
    except OSError:
        return []
    pre = f"0{n}_"
    return [{"name": x, "url": _doc_url(feature, x)} for x in names if x.startswith(pre) and x.endswith(".md")]


def _gate_files(fdir, feature, label, index):
    fn = status_md.gate_file(label, index)
    if fn and os.path.isfile(os.path.join(fdir, fn)):
        return [{"name": fn, "url": _doc_url(feature, fn)}]
    return []


def _feature_runs(A, f):
    return [r for r in A.runs if r["feature"] == f]


def _status_row(st, role):
    if not st:
        return None
    for r in st["rows"]:
        if r["kind"] == "role" and r["role"] == role:
            return r
    return None


def _last_activity(A, f, st):
    return max(A.last_mention.get(f, 0), (st or {}).get("mtime", 0))


def _feature_sessions(A, f):
    return {r["session"] for r in A.runs if r["feature"] == f} | {sid for sid, s in A.sessions.items() if f in s["features"]}


def _gate_box(store, A, f, info, st, lead_sid, msg_status, messages):
    gate = st["active_gate"]
    row = next((r for r in st["rows"] if r["kind"] == "gate" and r["gate"] == gate), None)
    label = row["label"] if row else f"Chốt {gate}"
    stop = A.mains.get(lead_sid, {}).get("last_stop") if lead_sid else None
    return {"feature": f, "index": gate, "label": label,
            "files": _gate_files(info["dir"], f, label, gate),
            "summary": _cut(stop["text"], 4000) if stop else "",
            "summary_ts": stop["ts"] if stop else None,
            "pending_approve_id": pending_approve_id(messages, msg_status, f, gate, row["state"] if row else "todo")}


def _build_state(store, feature, session, now):
    A = store.analysis()
    known = A.known
    if feature is not None and feature not in known:
        feature = None
    mode = "feature" if feature else "all"

    # ---- khóa cache
    sig = tuple((n, os.stat(i["status_path"]).st_mtime_ns if os.path.exists(i["status_path"]) else 0)
                for n, i in sorted(known.items()))
    isig = (len(store.inbox.messages), store.inbox.watcher(now)[0]) if store.inbox else None
    key = (feature, session, len(store.events), sig, isig, int(now))
    hit = store._state_cache.get(key)
    if hit is not None:
        return hit
    if len(store._state_cache) > 8:
        store._state_cache.clear()

    stale = store.stale_sec
    statuses = {n: status_md.parse_status(i["status_path"]) for n, i in known.items()}

    # feature mặc định
    ranked = sorted(known, key=lambda n: -_last_activity(A, n, statuses[n]))
    default_feature = ranked[0] if ranked else None

    # ---- symbol & active
    def live_runs(runs):
        return [r for r in runs if _run_status(r, now, stale) in LIVE]

    active = []
    for n in known:
        runs_n = _feature_runs(A, n)
        has_live = any(_run_status(r, now, stale) != "done" for r in runs_n)
        if has_live or not status_md.is_complete(statuses[n]):
            active.append(n)
    active.sort(key=lambda n: (A.first_seen.get(n, statuses[n]["mtime"] if statuses[n] else 0), n))
    sym_of = {n: sym_for(i) for i, n in enumerate(active)}

    # ---- chat / inbox
    msgs_all = list(store.inbox.messages) if store.inbox else []
    main_evs = A.main_evs
    msg_status = {m["id"]: message_status(m, main_evs) for m in msgs_all[-200:]}
    wa, wseen = store.inbox.watcher(now) if store.inbox else (False, None)

    sel_runs = [r for r in A.runs if (feature is None or r["feature"] == feature)
                and (not session or r["session"] == session)]
    scope_feats = [feature] if feature else list(known)

    # ---- board
    board = _build_board(store, A, now, feature, session, known, statuses, active, sym_of, msgs_all, msg_status)

    # ---- nhật ký
    def entry_feature(en):
        if en.get("run") is not None:
            return en["run"]["feature"]
        return A.feat_at(en.get("session"), en["ts"])

    rows = []
    for en in A.log:
        f = entry_feature(en)
        if feature and f != feature:
            continue
        sid = en["run"]["session"] if en.get("run") is not None else en.get("session")
        if session and sid != session:
            continue
        rows.append({"ts": en["ts"], "who": en["who"], "role": en["role"], "kind": en["kind"],
                     "text": en["text"], "detail": en["detail"], "feature": f, "sym": sym_of.get(f)})
    log = rows[-200:]

    # ---- phiên
    sessions_out = sorted(({"id": s["id"], "short": s["short"], "cwd": s["cwd"], "last_ts": s["last_ts"],
                            "features": sorted(s["features"])} for s in A.sessions.values()),
                          key=lambda s: -s["last_ts"])[:30]

    feats_out = [{"name": n, "root": known[n]["root"], "last_activity": _last_activity(A, n, statuses[n]),
                  "current": statuses[n]["current"] if statuses[n] else ""} for n in ranked]

    # ---- lead
    if feature:
        lead_sid = _lead_session(A, _feature_sessions(A, feature))
    else:
        rd_sids = {r["session"] for r in A.runs} | {sid for sid, s in A.sessions.items() if s["features"]}
        lead_sid = _lead_session(A, rd_sids)
    lead = _lead_view(A, store, lead_sid, now)

    # ---- khối theo 1 feature
    status_out = rooms = gates = gate_box = folder = None
    attention = []
    if feature:
        info, st = known[feature], statuses[feature]
        runs_f = [r for r in sel_runs]
        views = [_run_view(store, r, now, sym_of.get(feature)) for r in runs_f]
        by_role = {}
        for v in views:
            by_role.setdefault(v["role"], []).append(v)
        rooms = []
        for n in range(1, 9):
            vs = by_role.get(n, [])
            row = _status_row(st, n)
            if any(v["status"] == "waiting_perm" for v in vs):
                s_, src = "waiting_perm", "events"
            elif any(v["status"] == "running" for v in vs):
                s_, src = "running", "events"
            elif vs and vs[-1]["status"] == "stale":
                s_, src = "stale", "events"
            elif row and row["state"] == "skipped":
                s_, src = "skipped", "status"
            elif vs and vs[-1]["status"] == "done":
                s_, src = "done", "events"
            elif row and row["state"] == "done":
                s_, src = "done", "status"
            elif row and row["state"] == "running":
                s_, src = "assigned", "status"
            else:
                s_, src = "idle", "events"
            rooms.append({"role": n, "agent_type": ROLES[n][0], "title": ROLES[n][1], "status": s_,
                          "status_source": src, "verdict": row["verdict"] if row else None,
                          "outputs": _outputs(info["dir"], feature, n), "runs": vs})
        if st:
            gates = [{"index": r["gate"], "label": r["label"], "state": r["state"], "date": r["date"],
                      "active": r["gate"] == st["active_gate"]} for r in st["rows"] if r["kind"] == "gate"]
            status_out = {"path": st["path"], "branch": st["branch"], "current": st["current"],
                          "next": st["next"], "active_gate": st["active_gate"],
                          "rows": [dict(r) for r in st["rows"]]}
            if st["active_gate"]:
                gate_box = _gate_box(store, A, feature, info, st, lead_sid, msg_status, msgs_all)
        live = [v for v in views if v["status"] in ("running", "waiting_perm", "stale")]
        if live:
            at = "room-%d" % max(live, key=lambda v: v["start"])["role"]
        elif st and st["active_gate"]:
            at = "pm"
        else:
            at = "lead"
        folder = {"at": at, "feature": feature}
        if st and st["active_gate"]:
            attention.append("gate")
        if any(v["status"] == "waiting_perm" for v in views) or lead["state"] == "waiting_perm":
            attention.append("permission")
    else:
        attention = list(board["attention"])

    # ---- cảnh báo
    warnings = list(board["warnings"]) if mode == "all" else _warnings(
        [r for r in A.runs if r["feature"] == feature], now, stale, A.runs)
    if mode == "feature" and statuses.get(feature) is None:
        warnings.append({"code": "status_missing", "text": "Không đọc được STATUS.md"})
    warnings += _system_warnings(store, A)

    # ---- chat
    if feature:
        chat_msgs = [m for m in msgs_all if m.get("feature") in (feature, None)]
    else:
        chat_msgs = msgs_all
    chat_msgs = chat_msgs[-50:]
    chat_out = []
    for m in chat_msgs:
        ms = msg_status.get(m["id"]) or message_status(m, main_evs)
        chat_out.append({"id": m["id"], "ts": m.get("ts"), "kind": m.get("kind"), "feature": m.get("feature"),
                         "role": m.get("role"), "gate": m.get("gate"), "title": m.get("title"),
                         "text": m.get("text"), "status": ms["status"], "received_ts": ms["received_ts"],
                         "reply": ms["reply"]})
    chat = {"watcher_alive": wa, "watcher_seen": wseen, "messages": chat_out}

    state = {
        "v": 1, "now": now,
        "server": {"log": store.log_path, "events_total": len(store.events), "bad_lines": store.bad_lines,
                   "rotations": store.reader.rotations, "roots": store.roots()},
        "features": feats_out, "sessions": sessions_out,
        "selected": {"feature": feature or default_feature, "session": session, "mode": mode},
        "status": status_out, "rooms": rooms, "gates": gates, "gate_box": gate_box,
        "lead": lead, "folder": folder, "attention": attention, "warnings": warnings, "log": log,
        "unassigned_runs": sum(1 for r in A.runs if r["feature"] is None),
        "chat": chat, "board": board,
    }
    store._state_cache[key] = state
    return state


def _system_warnings(store, A):
    out = []
    if not os.path.exists(store.log_path) and not store.events:
        out.append({"code": "no_log", "text": "Chưa có events.jsonl (hook chưa ghi sự kiện)"})
    for n in A.conflicts:
        out.append({"code": "feature_name_conflict", "text": f"Feature trùng tên ở nhiều thư mục: {n}"})
    if store.bad_lines:
        out.append({"code": "bad_lines", "text": f"Bỏ qua {store.bad_lines} dòng log hỏng"})
    return out


def _warnings(runs, now, stale, all_runs):
    """Cảnh báo theo luật mục 6.7 trên tập lượt `runs` (đã lọc theo phạm vi)."""
    out = []
    live = [r for r in runs if _run_status(r, now, stale) in LIVE]
    by_feat = {}
    for r in live:
        if r["feature"]:
            by_feat.setdefault(r["feature"], set()).add(r["role"])
    for f in sorted(by_feat):
        if len(by_feat[f]) >= 2:
            out.append({"code": "parallel_roles", "roles": sorted(by_feat[f]), "features": [f],
                        "text": "Có từ 2 vai cùng chạy trong feature " + f})
    cnt = {}
    for r in live:
        cnt.setdefault(r["role"], []).append(r["feature"])
    dbl = sorted(n for n, fl in cnt.items() if len(fl) >= 2)
    if dbl:
        out.append({"code": "role_double_booked", "roles": dbl,
                    "features": sorted({f for n in dbl for f in cnt[n] if f}),
                    "text": "Một vai đang làm 2 lượt cùng lúc"})
    live_all = [r for r in all_runs if _run_status(r, now, stale) in LIVE and r["feature"]]
    feats_live = sorted({r["feature"] for r in live_all})
    if len(feats_live) > 2:
        out.append({"code": "too_many_features", "roles": [], "features": feats_live,
                    "text": "Hơn 2 feature đang chạy cùng lúc"})
    st = sorted({r["role"] for r in runs if _run_status(r, now, stale) == "stale"})
    if st:
        out.append({"code": "stale", "roles": st, "text": "Có lượt không thấy hoạt động quá lâu"})
    return out


# ====================================================================== board (CR-13)
def _build_board(store, A, now, feature, session, known, statuses, active, sym_of, msgs_all, msg_status):
    stale = store.stale_sec
    st_of = lambda r: _run_status(r, now, stale)  # noqa: E731
    all_live = [r for r in A.runs if st_of(r) in LIVE]
    busy_roles = {}
    for r in all_live:
        busy_roles.setdefault(r["role"], []).append(r)

    shown = [feature] if feature else active
    feats = []
    queue = {}
    for n in shown:
        runs_n = _feature_runs(A, n)
        if session:
            runs_n = [r for r in runs_n if r["session"] == session]
        st = statuses[n]
        live_n = [r for r in runs_n if st_of(r) != "done"]
        running = [r for r in live_n if st_of(r) in LIVE]
        complete = status_md.is_complete(st) and not live_n
        gate = st["active_gate"] if st else None
        need = None
        if live_n:
            need = max(live_n, key=lambda r: r["start"])["role"]
        elif gate:
            need = "gate"
        elif st:
            m = re.match(r"^\s*(\d)", st["current"] or "")
            if m:
                k = int(m.group(1))
                row = _status_row(st, k)
                if k in ROLES and not (row and row["state"] in ("done", "skipped")):
                    need = k
        if running:
            state = "running"
        elif live_n:
            state = "stale"
        elif need == "gate":
            state = "gate"
        elif isinstance(need, int) and any(r["feature"] != n for r in busy_roles.get(need, [])):
            state = "queued"
        elif isinstance(need, int):
            state = "ready"
        else:
            state = "idle"
        done_runs = [r for r in runs_n if r["end"] is not None]
        if state in ("running", "stale"):
            folder = {"at": f"desk-{need}", "waiting": False, "since": None}
        elif state == "gate":
            folder = {"at": "pm", "waiting": False, "since": None}
        elif state == "queued":
            since = max((r["end"] for r in done_runs), default=None)
            if since is None:
                since = st["mtime"] if st else now
            folder = {"at": f"desk-{need}", "waiting": True, "since": since}
            from_role = max(done_runs, key=lambda r: r["end"])["role"] if done_runs else None
            queue.setdefault(need, []).append({"feature": n, "since": since, "from_role": from_role})
        else:
            folder = {"at": "lead", "waiting": False, "since": None}
        feats.append({"feature": n, "sym": sym_of.get(n), "root": known[n]["root"],
                      "branch": st["branch"] if st else "", "current": st["current"] if st else "",
                      "state": state, "need_role": need, "folder": folder, "complete": complete,
                      "running_runs": [r["run_id"] for r in running], "gate": gate})

    scope_runs = [r for r in A.runs if (feature is None or r["feature"] == feature)
                  and (not session or r["session"] == session)]
    active_set = set(active)
    # skip: mọi feature hoạt động đều ghi vai này "bỏ qua"
    people = []
    for n in range(1, 9):
        rr = [r for r in scope_runs if r["role"] == n]
        live = [r for r in rr if st_of(r) in LIVE]
        stl = [r for r in rr if st_of(r) == "stale"]
        done = [r for r in rr if r["end"] is not None]
        last_done = max(done, key=lambda r: r["end"]) if done else None
        recent_done = bool(last_done and now - last_done["end"] <= 86400)
        act_feats = [x for x in shown if x in active_set or feature]
        skipped = bool(act_feats) and all(
            (_status_row(statuses[x], n) or {}).get("state") == "skipped" for x in act_feats)
        if any(st_of(r) == "waiting_perm" for r in live):
            status = "waiting_perm"
        elif live:
            status = "running"
        elif stl:
            status = "stale"
        elif recent_done and last_done is rr[-1]:
            status = "done"
        elif skipped:
            status = "skipped"
        else:
            status = "idle"
        doing = None
        if live:
            r = max(live, key=lambda r: r["start"])
            v = _run_view(store, r, now, sym_of.get(r["feature"]))
            doing = {"feature": r["feature"], "run_id": r["run_id"], "tool": v["current_tool"],
                     "since": r["start"]}
        ld = None
        if last_done:
            row = _status_row(statuses.get(last_done["feature"]), n) if last_done["feature"] else None
            ld = {"feature": last_done["feature"], "end": last_done["end"],
                  "verdict": row["verdict"] if row else None}
        q = sorted(queue.get(n, []), key=lambda x: x["since"])
        people.append({"role": n, "agent_type": ROLES[n][0], "status": status, "doing": doing,
                       "queue": q, "last_done": ld,
                       "runs": [_run_view(store, r, now, sym_of.get(r["feature"])) for r in rr[-10:]]})

    if feature:
        lead_sid = _lead_session(A, _feature_sessions(A, feature))
    else:
        lead_sid = _lead_session(A, {r["session"] for r in A.runs} | {s for s, v in A.sessions.items() if v["features"]})
    lead = _lead_view(A, store, lead_sid, now)
    people.insert(0, {"role": 0, "agent_type": "lead", "status": lead["state"], "doing": None, "queue": [],
                      "last_done": None, "runs": []})

    gates = []
    attention = []
    for f in feats:
        st = statuses[f["feature"]]
        if f["gate"] and st:
            info = known[f["feature"]]
            fs = _lead_session(A, _feature_sessions(A, f["feature"]))
            gb = _gate_box(store, A, f["feature"], info, st, fs, msg_status, msgs_all)
            gb["sym"] = f["sym"]
            gates.append(gb)
    if gates:
        attention.append("gate")
    if any(p["status"] == "waiting_perm" for p in people):
        attention.append("permission")

    horizon = now - 86400
    tl = []
    latest = {}
    for r in scope_runs:  # scope_runs đã sắp theo start
        latest[(r["feature"], r["role"])] = r
    for r in scope_runs:
        if (r["end"] if r["end"] is not None else now) < horizon:
            continue
        row = _status_row(statuses.get(r["feature"]), r["role"]) if r["feature"] else None
        last_of_role = latest.get((r["feature"], r["role"])) is r
        tl.append({"run_id": r["run_id"], "role": r["role"], "feature": r["feature"],
                   "sym": sym_of.get(r["feature"]), "round": r["round"], "start": r["start"], "end": r["end"],
                   "status": st_of(r), "verdict": row["verdict"] if (row and last_of_role) else None})
    tl = tl[-300:]

    warnings = _warnings(scope_runs, now, stale, A.runs)
    return {"mode": "feature" if feature else "all", "features": feats, "people": people, "gates": gates,
            "timeline": tl, "warnings": warnings, "attention": attention}
