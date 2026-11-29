"""Token theo lượt (BR-13, mục 6.5). Chỉ đọc transcript trong thư mục cho phép."""
import datetime
import json
import os

from .jsonl_reader import IncrementalJsonlReader


def default_roots():
    return [os.path.join(os.path.expanduser("~"), ".claude", "projects")]


def derive_path(transcript_path, agent_id):
    if not transcript_path or not agent_id:
        return None
    return os.path.splitext(transcript_path)[0] + "/subagents/agent-" + agent_id + ".jsonl"


def _parse_iso(s):
    try:
        return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError):
        return None


class TokenReader:
    def __init__(self, transcript_roots=None):
        roots = transcript_roots if transcript_roots is not None else default_roots()
        self.roots = [os.path.normcase(os.path.realpath(r)) for r in roots]
        self._files = {}  # realpath -> {"reader", "seen", "entries"}

    def _allowed(self, path):
        try:
            rp = os.path.normcase(os.path.realpath(path))
            for r in self.roots:
                if os.path.commonpath([rp, r]) == r:
                    return rp
        except (ValueError, OSError):
            pass
        return None

    def _entries(self, path):
        rp = self._allowed(path)
        if rp is None or not os.path.isfile(rp):
            return None
        f = self._files.get(rp)
        if f is None:
            f = self._files[rp] = {"reader": IncrementalJsonlReader(rp), "seen": set(), "entries": []}
        for line in f["reader"].read_new():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            m = d.get("message") if isinstance(d, dict) else None
            if not isinstance(m, dict) or not isinstance(m.get("usage"), dict):
                continue
            mid = m.get("id")
            if not mid or mid in f["seen"]:
                continue
            ts = _parse_iso(d.get("timestamp"))
            if ts is None:
                continue
            f["seen"].add(mid)
            u = m["usage"]
            f["entries"].append({
                "ts": ts,
                "new": (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0)
                       + (u.get("output_tokens") or 0),
                "cache_read": u.get("cache_read_input_tokens") or 0,
                "model": m.get("model")})
        return f["entries"]

    def for_run(self, path, start, end, now):
        """-> {new, cache_read, model, models, messages} hoặc None."""
        if not path:
            return None
        entries = self._entries(path)
        if entries is None:
            return None
        lo, hi = start - 2, (end if end is not None else now) + 2
        sel = [e for e in entries if lo <= e["ts"] <= hi]
        models = []
        for e in sel:
            if e["model"] and e["model"] not in models:
                models.append(e["model"])
        return {"new": sum(e["new"] for e in sel), "cache_read": sum(e["cache_read"] for e in sel),
                "model": sel[-1]["model"] if sel else None, "models": models, "messages": len(sel)}
