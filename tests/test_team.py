import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rdoffice import team  # noqa: E402


class TeamTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.default = os.path.join(self.d, "team.default.json")
        self.user = os.path.join(self.d, "team.json")
        with open(team.DEFAULT_PATH, encoding="utf-8") as f:
            with open(self.default, "w", encoding="utf-8") as g:
                g.write(f.read())

    def load(self):
        return team.load_team(self.default, self.user)

    def test_default_repo_file(self):
        t, w = team.load_team()  # file thật của repo; team.json người dùng có thể có
        self.assertEqual(set(t), set(team.KEYS))
        self.assertEqual(w, [])

    def test_no_user_file(self):
        t, w = self.load()
        self.assertEqual(t["rd-3-dev"]["name"], "Minh")
        self.assertEqual(t["lead"]["name"], "Claude")
        self.assertEqual(w, [])

    def test_missing_default_uses_builtin(self):
        os.remove(self.default)
        t, _ = self.load()
        self.assertEqual(t["rd-1-brse-ba"]["name"], "Linh")

    def test_corrupt_user_file(self):
        with open(self.user, "w", encoding="utf-8") as f:
            f.write("{không phải json")
        t, w = self.load()
        self.assertEqual(t["rd-3-dev"]["name"], "Minh")
        self.assertEqual([x["code"] for x in w], ["team_invalid"])

    def test_bad_entries_fall_back_per_key(self):
        with open(self.user, "w", encoding="utf-8") as f:
            json.dump({"rd-3-dev": {"name": "Hùng"}, "rd-2-architect": {"name": ""},
                       "rd-1-brse-ba": "Sai kiểu", "xyz": {"name": "Lạ"},
                       "pm": {"name": "x" * 25}}, f)
        t, _ = self.load()
        self.assertEqual(t["rd-3-dev"]["name"], "Hùng")
        self.assertEqual(t["rd-2-architect"]["name"], "Khánh")
        self.assertEqual(t["rd-1-brse-ba"]["name"], "Linh")
        self.assertEqual(t["pm"]["name"], "PM")
        self.assertNotIn("xyz", t)

    def test_validate_name(self):
        self.assertEqual(team.validate_name("  Hùng "), (True, "Hùng"))
        self.assertFalse(team.validate_name("")[0])
        self.assertFalse(team.validate_name("   ")[0])
        self.assertTrue(team.validate_name("a" * 24)[0])
        self.assertFalse(team.validate_name("a" * 25)[0])
        self.assertFalse(team.validate_name("a\nb")[0])
        self.assertFalse(team.validate_name("a\x00b")[0])
        self.assertFalse(team.validate_name(5)[0])

    def test_save_atomic_and_keeps_unknown_fields(self):
        with open(self.user, "w", encoding="utf-8") as f:
            json.dump({"rd-4-ai-ocr": {"name": "Hải", "avatar": "x.png"}}, f)
        t = team.save_team("rd-3-dev", "  Hùng ", self.default, self.user)
        self.assertEqual(t["rd-3-dev"]["name"], "Hùng")
        with open(self.user, encoding="utf-8") as f:
            data = json.load(f)
        self.assertEqual(set(data), set(team.KEYS))
        self.assertEqual(data["rd-3-dev"]["name"], "Hùng")
        self.assertEqual(data["rd-4-ai-ocr"].get("avatar"), "x.png")
        self.assertFalse(os.path.exists(self.user + ".tmp"))

    def test_save_rejects(self):
        for role, name in (("rd-9-x", "Hùng"), ("rd-3-dev", ""), ("rd-3-dev", "a" * 25), ("lead", "a\tb")):
            with self.assertRaises(ValueError):
                team.save_team(role, name, self.default, self.user)
        self.assertFalse(os.path.exists(self.user))


if __name__ == "__main__":
    unittest.main()
