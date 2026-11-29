"""Đọc STATUS.md và tìm feature (mục 6.3, 6.4)."""
import os
import re

_cache = {}

_STEP_SEP = re.compile(r"^[\s:\-]*$")
GATE_FILES = ("01_requirement.md", "02_spec.md", "08_deploy.md")


def _kv(text, key):
    m = re.search(r"^\s*-\s*" + re.escape(key) + r"\s*:\s*(.+)$", text, re.M)
    return m.group(1).strip() if m else ""


def norm_state(raw):
    s = raw or ""
    low = s.lower()
    if "bỏ qua" in low:
        return "skipped"
    if "✅" in s:
        return "done"
    if "⏳" in s:
        return "running"
    if "❌" in s or re.search(r"\bFAIL\b", s):
        return "failed"
    if not s.strip() or low.strip().startswith("chưa"):
        return "todo"
    return "other"


def _verdict(*cells):
    found = None
    pos = -1
    text = " ".join(c or "" for c in cells)
    for m in re.finditer(r"\b(PASS|FAIL)\b", text):
        if m.start() >= pos:
            found, pos = m.group(1), m.start()
    return found


def gate_file(label, index):
    low = (label or "").lower()
    if "requirement" in low:
        return GATE_FILES[0]
    if "thiết kế" in low:
        return GATE_FILES[1]
    if "deploy" in low:
        return GATE_FILES[2]
    return GATE_FILES[index - 1] if 1 <= index <= len(GATE_FILES) else None


def _parse_text(text, path):
    cur = _kv(text, "Bước hiện tại")
    res = {"path": path, "branch": _kv(text, "Branch"), "current": cur,
           "next": _kv(text, "Bước tiếp theo"), "rows": [], "active_gate": None}
    gate_i = 0
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().split("|")]
        cells = cells[1:-1] if line.rstrip().endswith("|") else cells[1:]
        if not cells or cells[0] == "Bước" or all(_STEP_SEP.match(c) for c in cells):
            continue
        cells += [""] * (5 - len(cells))
        step, label, state_raw, date, note = cells[:5]
        row = {"step": step, "label": label, "state": norm_state(state_raw),
               "state_raw": state_raw, "date": date, "note": note,
               "verdict": _verdict(state_raw, note)}
        if re.fullmatch(r"\d", step):
            row.update(kind="role", role=int(step))
        elif "⛔" in step:
            gate_i += 1
            row.update(kind="gate", gate=gate_i)
        else:
            continue
        res["rows"].append(row)
    if "⛔" in cur:
        for r in res["rows"]:
            if r["kind"] == "gate" and r["state"] != "done":
                res["active_gate"] = r["gate"]
                break
    return res


def parse_status(path):
    """Trả dict hoặc None (không đọc được). Cache theo (mtime_ns, size)."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    key = (st.st_mtime_ns, st.st_size)
    hit = _cache.get(path)
    if hit and hit[0] == key:
        return hit[1]
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            text = f.read()
    except OSError:
        return None
    res = _parse_text(text, path)
    res["mtime"] = st.st_mtime
    _cache[path] = (key, res)
    return res


def is_complete(parsed):
    """STATUS hoàn tất: mọi dòng role/gate done|skipped, hoặc 'Bước hiện tại' bắt đầu 'Hoàn tất'/'Xong'."""
    if not parsed:
        return False
    cur = (parsed.get("current") or "").strip().lower()
    if cur.startswith("hoàn tất") or cur.startswith("xong"):
        return True
    rows = parsed.get("rows") or []
    return bool(rows) and all(r["state"] in ("done", "skipped") for r in rows)


def discover_features(roots):
    """-> (features, conflicts). features: dict name -> {name, root, dir, status_path}.
    Trùng tên: root khai báo trước thắng, tên trùng vào conflicts."""
    feats, conflicts = {}, []
    for root in roots:
        base = os.path.join(root, "docs", "rd")
        try:
            names = sorted(os.listdir(base))
        except OSError:
            continue
        for n in names:
            sp = os.path.join(base, n, "STATUS.md")
            if not os.path.isfile(sp):
                continue
            if n in feats:
                if os.path.normcase(feats[n]["root"]) != os.path.normcase(root):
                    conflicts.append(n)
                continue
            feats[n] = {"name": n, "root": root, "dir": os.path.join(base, n), "status_path": sp}
    return feats, conflicts
