"""Đọc file JSONL tăng dần (BR-16): chịu xoay vòng, xóa file, dòng ghi dở.

Không giữ handle mở giữa các lần đọc để hook.py vẫn os.replace được trên Windows.
Bên gọi tự parse JSON; reader chỉ trả về các dòng văn bản hoàn chỉnh.
"""
import os


class IncrementalJsonlReader:
    def __init__(self, path, old_path=None, read_old_first=False):
        self.path = path
        self.old_path = old_path
        self.read_old_first = read_old_first
        self.offset = 0
        self.ino = None
        self.buf = b""
        self.started = False
        self.missing = False
        self.rotations = 0
        self.rotations_unmatched = 0

    # ------------------------------------------------------------------ nội bộ
    @staticmethod
    def _stat(p):
        try:
            return os.stat(p)
        except OSError:
            return None

    @staticmethod
    def _read_from(p, offset):
        try:
            with open(p, "rb") as f:
                f.seek(offset)
                return f.read()
        except OSError:
            return b""

    @staticmethod
    def _split(data):
        """Tách theo b'\n'; trả (các dòng hoàn chỉnh, phần dở)."""
        parts = data.split(b"\n")
        return parts[:-1], parts[-1]

    @staticmethod
    def _decode(raw_lines):
        out = []
        for raw in raw_lines:
            s = raw.decode("utf-8", "replace").strip()
            if s:
                out.append(s)
        return out

    # ------------------------------------------------------------------ API
    def read_new(self):
        lines = []
        st = self._stat(self.path)

        if not self.started:
            self.started = True
            if self.read_old_first and self.old_path and self._stat(self.old_path):
                data = self._read_from(self.old_path, 0)
                raw, rest = self._split(data)
                if rest:  # file .old đã đóng: dòng cuối không có \n vẫn là một dòng
                    raw.append(rest)
                lines += self._decode(raw)
            if st is None:
                self.missing = True
                return lines
            self.ino = st.st_ino
            return lines + self._consume(0, b"")

        if st is None:
            self.missing = True
            return lines

        rotated = self.missing or st.st_ino != self.ino or st.st_size < self.offset
        if rotated:
            self.rotations += 1
            matched = False
            if (not self.missing and self.old_path and st.st_ino != self.ino):
                ost = self._stat(self.old_path)
                if ost is not None and ost.st_ino == self.ino:
                    matched = True
                    data = self.buf + self._read_from(self.old_path, self.offset)
                    raw, rest = self._split(data)
                    if rest:
                        raw.append(rest)
                    lines += self._decode(raw)
            if not matched:
                self.rotations_unmatched += 1
            self.missing = False
            self.ino = st.st_ino
            return lines + self._consume(0, b"")

        return lines + self._consume(self.offset, self.buf)

    def _consume(self, offset, buf):
        data = self._read_from(self.path, offset)
        self.offset = offset + len(data)
        raw, rest = self._split(buf + data)
        self.buf = rest
        return self._decode(raw)
