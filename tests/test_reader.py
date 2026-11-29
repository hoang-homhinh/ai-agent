import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rdoffice.jsonl_reader import IncrementalJsonlReader  # noqa: E402


class ReaderTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = os.path.join(self.d, "e.jsonl")
        self.old = self.p + ".old"

    def w(self, path, data, mode="ab"):
        with open(path, mode) as f:
            f.write(data)

    def test_basic_and_incremental(self):
        r = IncrementalJsonlReader(self.p)
        self.assertEqual(r.read_new(), [])  # chưa có file
        self.w(self.p, b'{"a":1}\n{"a":2}\n')
        self.assertEqual(r.read_new(), ['{"a":1}', '{"a":2}'])
        self.assertEqual(r.read_new(), [])
        self.w(self.p, b'{"a":3}\n')
        self.assertEqual(r.read_new(), ['{"a":3}'])

    def test_partial_line_kept(self):
        self.w(self.p, b'{"a":1}\n{"a":')
        r = IncrementalJsonlReader(self.p)
        self.assertEqual(r.read_new(), ['{"a":1}'])
        self.w(self.p, b'2}\n')
        self.assertEqual(r.read_new(), ['{"a":2}'])

    def test_blank_lines_skipped_and_crlf(self):
        self.w(self.p, b'\n\r\n{"a":1}\r\n  \n')
        self.assertEqual(IncrementalJsonlReader(self.p).read_new(), ['{"a":1}'])

    def test_utf8_cut_midway(self):
        raw = '{"t":"Tiếng Việt ✅"}\n'.encode("utf-8")
        cut = raw.index("✅".encode("utf-8")) + 1  # cắt giữa ký tự 3 byte
        self.w(self.p, raw[:cut])
        r = IncrementalJsonlReader(self.p)
        self.assertEqual(r.read_new(), [])
        self.w(self.p, raw[cut:])
        self.assertEqual(r.read_new(), ['{"t":"Tiếng Việt ✅"}'])

    def test_rotation_with_old(self):
        self.w(self.p, b'{"a":1}\n')
        r = IncrementalJsonlReader(self.p, self.old)
        self.assertEqual(r.read_new(), ['{"a":1}'])
        self.w(self.p, b'{"a":2}\n')  # chưa đọc dòng này thì xoay vòng
        os.replace(self.p, self.old)
        self.w(self.p, b'{"a":3}\n', "wb")
        self.assertEqual(r.read_new(), ['{"a":2}', '{"a":3}'])
        self.assertEqual(r.rotations, 1)
        self.assertEqual(r.rotations_unmatched, 0)
        self.w(self.p, b'{"a":4}\n')
        self.assertEqual(r.read_new(), ['{"a":4}'])

    def test_rotation_with_partial_buf(self):
        self.w(self.p, b'{"a":1}\n{"a":')
        r = IncrementalJsonlReader(self.p, self.old)
        r.read_new()
        self.w(self.p, b"2}\n")
        os.replace(self.p, self.old)
        self.w(self.p, b'{"a":3}\n', "wb")
        self.assertEqual(r.read_new(), ['{"a":2}', '{"a":3}'])

    def test_rotation_unmatched(self):
        self.w(self.p, b'{"a":1}\n{"a":2}\n')
        r = IncrementalJsonlReader(self.p, self.old)
        r.read_new()
        os.remove(self.p)
        self.w(self.p, b'{"a":9}\n', "wb")
        out = r.read_new()
        self.assertEqual(out, ['{"a":9}'])
        self.assertEqual(r.rotations_unmatched, 1)

    def test_file_deleted_then_recreated(self):
        self.w(self.p, b'{"a":1}\n')
        r = IncrementalJsonlReader(self.p)
        r.read_new()
        os.remove(self.p)
        self.assertEqual(r.read_new(), [])
        self.assertEqual(r.read_new(), [])
        self.w(self.p, b'{"a":1}\n{"a":2}\n{"a":3}\n', "wb")  # lớn hơn offset cũ
        self.assertEqual(r.read_new(), ['{"a":1}', '{"a":2}', '{"a":3}'])

    def test_size_shrinks(self):
        self.w(self.p, b'{"a":1}\n{"a":2}\n')
        r = IncrementalJsonlReader(self.p)
        r.read_new()
        self.w(self.p, b'{"b":1}\n', "wb")
        self.assertEqual(r.read_new(), ['{"b":1}'])

    def test_read_old_first(self):
        self.w(self.old, b'{"o":1}\n{"o":2}')  # dòng cuối .old không có \n
        self.w(self.p, b'{"n":1}\n')
        r = IncrementalJsonlReader(self.p, self.old, read_old_first=True)
        self.assertEqual(r.read_new(), ['{"o":1}', '{"o":2}', '{"n":1}'])

    def test_read_old_first_no_file(self):
        self.w(self.old, b'{"o":1}\n')
        r = IncrementalJsonlReader(self.p, self.old, read_old_first=True)
        self.assertEqual(r.read_new(), ['{"o":1}'])
        self.w(self.p, b'{"n":1}\n')
        self.assertEqual(r.read_new(), ['{"n":1}'])


if __name__ == "__main__":
    unittest.main()
