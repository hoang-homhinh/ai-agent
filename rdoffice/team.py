"""Tên hiển thị của đội (CR-08, mục 7.4). Đây là một trong 2 hàm ghi file duy nhất (BR-15)."""
import json
import os
import threading
import unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_PATH = os.path.join(HERE, "team.default.json")
USER_PATH = os.path.join(HERE, "team.json")

KEYS = ("rd-1-brse-ba", "rd-2-architect", "rd-3-dev", "rd-4-ai-ocr", "rd-5-reviewer",
        "rd-6-qc", "rd-7-writer", "rd-8-devops", "lead", "pm")
BUILTIN = {"rd-1-brse-ba": "Linh", "rd-2-architect": "Khánh", "rd-3-dev": "Minh",
           "rd-4-ai-ocr": "Hải", "rd-5-reviewer": "Phương", "rd-6-qc": "Thảo",
           "rd-7-writer": "An", "rd-8-devops": "Quân", "lead": "Claude", "pm": "PM"}
MAX_NAME = 24

_lock = threading.Lock()


def validate_name(name):
    """-> (ok, name_đã_strip_hoặc_lý_do)."""
    if not isinstance(name, str):
        return False, "Tên phải là chuỗi"
    n = name.strip()
    if not 1 <= len(n) <= MAX_NAME:
        return False, f"Tên dài 1 đến {MAX_NAME} ký tự"
    if any(unicodedata.category(c).startswith("C") for c in n):
        return False, "Tên không được chứa ký tự điều khiển"
    return True, n


def _read_json(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def _merge(base, over):
    """Phủ over lên base. Khóa lạ/sai kiểu/tên sai thì giữ base. Giữ trường lạ trong object."""
    out = {k: dict(v) for k, v in base.items()}
    if not isinstance(over, dict):
        return out
    for k, v in over.items():
        if k not in KEYS:
            continue
        if not isinstance(v, dict):
            continue
        ok, n = validate_name(v.get("name"))
        if not ok:
            continue
        merged = dict(out.get(k, {}))
        merged.update(v)
        merged["name"] = n
        out[k] = merged
    return out


def load_team(default_path=DEFAULT_PATH, user_path=USER_PATH):
    """-> (team, warnings). Không bao giờ ném exception."""
    base = {k: {"name": v} for k, v in BUILTIN.items()}
    warnings = []
    try:
        base = _merge(base, _read_json(default_path))
    except (OSError, ValueError):
        pass
    if os.path.exists(user_path):
        try:
            data = _read_json(user_path)
            if not isinstance(data, dict):
                raise ValueError("team.json không phải object")
            return _merge(base, data), warnings
        except (OSError, ValueError):
            warnings.append({"code": "team_invalid",
                             "text": "team.json bị hỏng, đang dùng tên mặc định"})
    return base, warnings


def save_team(role, name, default_path=DEFAULT_PATH, user_path=USER_PATH):
    """Đổi tên 1 khóa, ghi atomically toàn bộ 10 khóa. -> team. Ném ValueError nếu không hợp lệ."""
    if role not in KEYS:
        raise ValueError("Vai không hợp lệ")
    ok, n = validate_name(name)
    if not ok:
        raise ValueError(n)
    with _lock:
        team, _ = load_team(default_path, user_path)
        team[role] = dict(team.get(role, {}), name=n)
        tmp = user_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: team[k] for k in KEYS}, f, ensure_ascii=False, indent=2)
            f.write("\n")
        os.replace(tmp, user_path)
        return team
