"""Watcher hộp thư RD Office cho Monitor của Team Lead (mục 8.1).

  python watch_inbox.py --stream          (mặc định) in mỗi tin mới đúng 1 dòng, chạy bền
  python watch_inbox.py --once            in tin chưa giao rồi thoát
  python watch_inbox.py --all             in mọi tin, không đổi cursor
  python watch_inbox.py --ack ID [ID...]  in nội dung đầy đủ của tin (KHÔNG ghi file)

Cursor + heartbeat nằm ở .inbox_cursor.json cạnh inbox.jsonl.
Không bao giờ thoát vì dữ liệu hỏng; Ctrl+C thoát mã 0.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from rdoffice.jsonl_reader import IncrementalJsonlReader  # noqa: E402

POLL_SEC = 1.0
HEARTBEAT_SEC = 5.0
TEXT_MAX = 1500


def fwd(p):
    return p.replace("\\", "/")


def read_cursor(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def write_cursor(path, offset, ino, heartbeat):
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"offset": offset, "ino": ino, "heartbeat": heartbeat}, f)
        os.replace(tmp, path)
    except OSError:
        pass


def parse(line):
    try:
        d = json.loads(line)
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("id"), str) else None


def one_line(s, n=TEXT_MAX):
    s = (s or "").replace("\r\n", "\n").replace("\n", " ⏎ ")
    return s if len(s) <= n else s[:n] + "…"


def ack_cmd(msg_id):
    return f'"{fwd(sys.executable)}" "{fwd(os.path.abspath(__file__))}" --ack {msg_id}'


def format_line(m):
    gate = "-" if m.get("gate") is None else f"{m['gate']} {m.get('gate_label') or ''}".strip()
    parts = [f"[RD-INBOX] {m['id']}", str(m.get("kind") or "?"), f"feature={m.get('feature') or '-'}",
             f"gate={gate}", f"role={m.get('role') or '-'}"]
    if m.get("kind") == "new_request":
        parts.append(f'title="{one_line(m.get("title"), 200)}"')
        parts.append(f"suggest={m.get('feature_suggest') or '-'}")
        parts.append("attach=" + (";".join(m.get("attachments") or []) or "-"))
    parts.append(f'text="{one_line(m.get("text"))}"')
    parts.append("ack: " + ack_cmd(m["id"]))
    return " | ".join(parts)


def format_full(m):
    out = [f"ACK {m['id']}"]
    for k in ("kind", "feature", "role", "gate", "gate_label", "title", "feature_suggest", "session_id", "ts"):
        if m.get(k) not in (None, ""):
            out.append(f"{k}: {m[k]}")
    if m.get("attachments"):
        out.append("attachments: " + "; ".join(m["attachments"]))
    out.append("text:")
    out.append(m.get("text") or "")
    return "\n".join(out)


def emit(s):
    print(s, flush=True)


def do_ack(inbox, ids):
    reader = IncrementalJsonlReader(inbox)
    found = {}
    for ln in reader.read_new():
        m = parse(ln)
        if m:
            found[m["id"]] = m
    for i in ids:
        emit(format_full(found[i]) if i in found else f"ACK {i} (không tìm thấy trong inbox)")
    return 0


def make_reader(inbox, cursor_path, fresh):
    r = IncrementalJsonlReader(inbox)
    cur = None if fresh else read_cursor(cursor_path)
    if cur and isinstance(cur.get("offset"), int) and cur["offset"] >= 0:
        r.started, r.offset, r.ino = True, cur["offset"], cur.get("ino")
        if r.ino is None:
            r.started = False
    return r, cur


def drain(r, emit_fn):
    n = 0
    for ln in r.read_new():
        m = parse(ln)
        if m:
            emit_fn(format_line(m))
            n += 1
    return n


def committed(r):
    return max(0, r.offset - len(r.buf))


def run_stream(inbox, once):
    cursor_path = os.path.join(os.path.dirname(os.path.abspath(inbox)), ".inbox_cursor.json")
    r, cur = make_reader(inbox, cursor_path, fresh=False)
    hb = (cur or {}).get("heartbeat") or 0
    last_hb = 0.0
    last_written = None
    while True:
        try:
            drain(r, emit)
        except Exception as ex:  # không bao giờ chết vì dữ liệu
            print(f"[RD-INBOX-WARN] {ex}", file=sys.stderr, flush=True)
        now = time.time()
        if not once and now - last_hb >= HEARTBEAT_SEC:
            hb, last_hb = now, now
            last_written = None
        if r.ino is None:
            try:
                r.ino = os.stat(inbox).st_ino
            except OSError:
                pass
        state = (committed(r), r.ino, hb)
        if state != last_written:
            write_cursor(cursor_path, state[0], state[1], state[2])
            last_written = state
        if once:
            return 0
        time.sleep(POLL_SEC)


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Watcher hộp thư RD Office")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--stream", action="store_true")
    g.add_argument("--once", action="store_true")
    g.add_argument("--all", action="store_true")
    g.add_argument("--ack", nargs="+", metavar="ID")
    ap.add_argument("--inbox", default=os.path.join(HERE, "inbox.jsonl"))
    args = ap.parse_args()
    try:
        if args.ack:
            return do_ack(args.inbox, args.ack)
        if args.all:
            drain(IncrementalJsonlReader(args.inbox), emit)
            return 0
        return run_stream(args.inbox, args.once)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
