import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import yedek_kiyasla as app


SCRIPT = Path(app.__file__).resolve()


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.first = Path(self.directory.name) / "ilk"
        self.second = Path(self.directory.name) / "ikinci"
        self.first.mkdir()
        self.second.mkdir()

    @staticmethod
    def put(folder, name, data):
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return target

    def test_read_only_content_comparison(self):
        files = [
            (self.put(self.first, "alt/aynı.txt", b"test"), b"test"),
            (self.put(self.second, "alt/aynı.txt", b"test"), b"test"),
            (self.put(self.first, "boyut.txt", b"1234"), b"1234"),
            (self.put(self.second, "boyut.txt", b"4321"), b"4321"),
            (self.put(self.first, "alt/sadece-ilk.txt", b"1"), b"1"),
            (self.put(self.second, "alt/sadece-ikinci.txt", b"2"), b"2"),
        ]
        os.utime(files[0][0], (1_000, 1_000))
        report = app.compare(self.first, self.second)
        self.assertEqual(report.same, 1)
        self.assertEqual(report.left_only, ["alt/sadece-ilk.txt"])
        self.assertEqual(report.right_only, ["alt/sadece-ikinci.txt"])
        self.assertEqual(report.changed, ["boyut.txt"])
        self.assertEqual(report.exit_code, 1)
        for file, old in files:
            self.assertEqual(file.read_bytes(), old)

    def test_unreadable_file_does_not_count_as_missing(self):
        self.put(self.first, "erişim.txt", b"1")
        self.put(self.second, "erişim.txt", b"1")
        read = app.digest_file

        def protected(path, info):
            if path == self.first / "erişim.txt":
                raise PermissionError("erişilemedi")
            return read(path, info)

        with patch.object(app, "digest_file", side_effect=protected):
            report = app.compare(self.first, self.second)
        self.assertEqual(report.exit_code, 2)
        self.assertEqual(report.same, 0)
        self.assertEqual(report.right_only, [])
        self.assertIn("erişim.txt", report.problems[0])

    def test_unreadable_directory_does_not_count_child_as_missing(self):
        (self.first / "alt").mkdir()
        self.put(self.second, "alt/çocuk.txt", b"1")
        scan = os.scandir

        def protected(path):
            if path == self.first / "alt":
                raise PermissionError("erişilemedi")
            return scan(path)

        with patch.object(app.os, "scandir", side_effect=protected):
            report = app.compare(self.first, self.second)
        self.assertEqual(report.exit_code, 2)
        self.assertEqual(report.right_only, [])

    def test_directory_symlink_not_followed(self):
        self.put(self.first, "gerçek/çocuk.txt", b"1")
        self.put(self.second, "gerçek/çocuk.txt", b"1")
        self.put(self.second, "bağ/çocuk.txt", b"1")
        try:
            (self.first / "bağ").symlink_to(self.first / "gerçek", target_is_directory=True)
        except OSError:
            self.skipTest("Bu sistem sembolik bağlantı oluşturmaya izin vermiyor.")
        report = app.compare(self.first, self.second)
        self.assertEqual(report.exit_code, 2)
        self.assertEqual(report.same, 1)
        self.assertEqual(report.right_only, [])
        root_report = app.compare(self.first / "bağ", self.second)
        self.assertEqual(root_report.exit_code, 2)
        self.assertEqual(root_report.same, 0)

    def test_reparse_point_flag(self):
        data = SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=app.REPARSE)
        self.assertTrue(app.redirect(data))

    def test_cli_reports_real_exit_codes(self):
        def invoke():
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(self.first), str(self.second)],
                capture_output=True, text=True, encoding="utf-8",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
            )

        self.assertEqual(invoke().returncode, 0)
        self.put(self.second, "artı.txt", b"+")
        different = invoke()
        self.assertEqual(different.returncode, 1)
        self.assertIn("artı.txt", different.stdout)
        self.first.rmdir()
        incomplete = invoke()
        self.assertEqual(incomplete.returncode, 2)
        self.assertIn("Tarama eksik", incomplete.stdout)
        self.assertNotIn("artı.txt", incomplete.stdout)


if __name__ == "__main__":
    unittest.main()
