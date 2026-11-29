"""Chạy mọi case trong tests/golden/ (mục 12.2). Đáp án nằm trong expected.json (viết tay)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from golden_project import project  # noqa: E402
from rdoffice.state import EventStore  # noqa: E402

GOLDEN = os.path.join(ROOT, "tests", "golden")
T0 = 1796000000
DEFAULT_TEAM = ({"rd-3-dev": {"name": "Minh"}}, [])


def subset(exp, act, path="$"):
    """So theo tập con: dict chỉ so khóa có trong exp; list so đủ độ dài và theo thứ tự."""
    if isinstance(exp, dict):
        if not isinstance(act, dict):
            return [f"{path}: cần object, có {act!r}"]
        errs = []
        for k, v in exp.items():
            if k not in act:
                errs.append(f"{path}.{k}: thiếu")
            else:
                errs += subset(v, act[k], f"{path}.{k}")
        return errs
    if isinstance(exp, list):
        if not isinstance(act, list) or len(exp) != len(act):
            return [f"{path}: cần list {exp!r}, có {act!r}"]
        errs = []
        for i, (a, b) in enumerate(zip(exp, act)):
            errs += subset(a, b, f"{path}[{i}]")
        return errs
    return [] if exp == act else [f"{path}: cần {exp!r}, có {act!r}"]


def materialize(src, dst):
    esc = json.dumps(dst)[1:-1].encode("utf-8")
    for dp, _, files in os.walk(src):
        rel = os.path.relpath(dp, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for fn in files:
            with open(os.path.join(dp, fn), "rb") as f:
                data = f.read().replace(b"{CASE}", esc)
            with open(os.path.join(dst, rel, fn), "wb") as f:
                f.write(data)


def run_case(case_dir):
    tmp = tempfile.mkdtemp(prefix="rdgolden_")
    try:
        materialize(case_dir, tmp)
        for dp, _, files in os.walk(tmp):
            for fn in files:
                if fn == "STATUS.md":
                    os.utime(os.path.join(dp, fn), (T0, T0))
        with open(os.path.join(tmp, "case.json"), encoding="utf-8") as f:
            case = json.load(f)
        with open(os.path.join(tmp, "expected.json"), encoding="utf-8") as f:
            expected = json.load(f)
        log = os.path.join(tmp, "events.jsonl")
        store = EventStore(log, roots=[tmp], transcript_roots=[tmp],
                           inbox_path=os.path.join(tmp, "inbox.jsonl"),
                           cursor_path=os.path.join(tmp, ".inbox_cursor.json"),
                           team_loader=lambda: DEFAULT_TEAM)
        results = []

        def check(label, feature, now, exp):
            store.refresh(force=True)
            state = store.build_state(feature, None, now)
            json.dumps(state)  # phải serialize được
            results.append((label, subset(exp, project(state))))

        check("step0", case.get("feature"), case["now"], expected)
        for i, step in enumerate(case.get("steps", []), 1):
            if "append" in step:
                with open(log, "ab") as f:
                    f.write(step["append"].encode("utf-8"))
            if "append_file" in step:
                with open(os.path.join(tmp, step["append_file"]), "rb") as f:
                    data = f.read()
                with open(log, "ab") as f:
                    f.write(data)
            if "rotate_file" in step:
                with open(os.path.join(tmp, step["rotate_file"]), "rb") as f:
                    data = f.read()
                os.replace(log, log + ".old")
                with open(log, "wb") as f:
                    f.write(data)
            check(f"step{i}", step.get("feature", case.get("feature")), step.get("now", case["now"]),
                  step.get("expect", {}))
        return results
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


class GoldenTest(unittest.TestCase):
    def test_all_cases(self):
        cases = sorted(d for d in os.listdir(GOLDEN) if os.path.isfile(os.path.join(GOLDEN, d, "case.json")))
        self.assertGreaterEqual(len(cases), 10)
        for name in cases:
            with self.subTest(case=name):
                for label, errs in run_case(os.path.join(GOLDEN, name)):
                    self.assertEqual(errs, [], f"{name} {label}")


if __name__ == "__main__":
    unittest.main()
