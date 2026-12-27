import io
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

from xhs_crawler import database as db
from xhs_crawler.config import Paths
from xhs_crawler.files import audit, safe_name, store
from xhs_crawler.reporting import logging_to, report, summary


NOTE = dict(id="note1", title="独立标题", published="2026-01-02",
            author_id="author1", author="测试用户")
DOC = "# 独立标题\n- 笔记ID：note1\n\n## 正文\n\n正文内容\n".encode()


class Infrastructure(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = Paths(Path(tmp.name))
        self.root = self.paths.archive
        self.db = db.connect(self.paths)
        self.addCleanup(self.db.close)
        self.run_id = db.begin_run(self.db, "link", "full")
        self.assertTrue(db.discover(self.db, self.run_id, NOTE))

    def task(self, kind, status, **kw):
        db.record(self.db, self.run_id, NOTE["id"], kind, status, **kw)

    def save(self):
        result = store(self.root, "a/doc.md", DOC, "note1", "body")
        self.task("body", "SUCCESS", artifact=result)
        return self.root / result[0]

    def test_dedup_and_sources(self):
        second = db.begin_run(self.db, "account", "incremental", 1)
        for _ in range(2):
            self.assertFalse(db.discover(self.db, second, NOTE, existing_body=True))
        self.assertEqual(self.db.execute("SELECT count(*) FROM notes").fetchone()[0], 1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM note_sources").fetchone()[0], 2)
        self.assertEqual(summary(self.db, second)["notes"], (1, 0, 1))

    def test_rollback(self):
        with self.assertRaises(ValueError):
            db.discover(self.db, self.run_id, dict(NOTE, author_id="other"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM accounts").fetchone()[0], 1)
        with self.assertRaises(sqlite3.IntegrityError):
            db.discover(self.db, "absent", dict(NOTE, id="other"))
        self.assertEqual(self.db.execute("SELECT count(*) FROM notes").fetchone()[0], 1)

    def test_progress_and_retry_survive_reopen(self):
        db.checkpoint(self.db, "author1", "A", "full", "page2")
        db.checkpoint(self.db, "author1", "A", "full", "page3")
        db.checkpoint(self.db, "author1", "A", "2026", None, complete=True)
        self.task("image", "FAILED", error="network", retries=2, next_retry="2026-12-27", slot=2)
        self.db.close()
        other = db.connect(self.paths)
        self.addCleanup(other.close)
        self.assertEqual(dict(other.execute("SELECT scope,cursor FROM scan_records")),
                         {"full": "page3", "2026": None})
        row = db.tasks(other)[0]
        self.assertEqual((row["retry_count"], row["next_retry"], row["slot"]), (2, "2026-12-27", 2))

    def test_safe_paths_and_collisions(self):
        self.assertEqual(safe_name("CON"), "_CON")
        for name in ("../lost.md", "C:/outside.md", "dir/file:more.md", "AUX.md"):
            with self.assertRaises(ValueError):
                store(self.root, name, DOC, "note1", "body")
        original = self.save()
        store(self.root, "a/doc.md", DOC, "note1", "body")
        with self.assertRaises(FileExistsError):
            store(self.root, "a/doc.md", DOC + b"!", "note1", "body")
        self.assertEqual(original.read_bytes(), DOC)
        self.assertEqual(audit(self.db, self.root), [])

    def test_interrupted_write(self):
        with patch("xhs_crawler.files.os.link", side_effect=OSError):
            with self.assertRaises(OSError):
                self.save()
        self.assertFalse(any(p.is_file() for p in self.root.rglob("*")))

    def test_drift(self):
        path = self.save()
        path.write_bytes(DOC + b"!")
        self.assertEqual(audit(self.db, self.root), [("a/doc.md", "invalid")])
        path.unlink()
        (self.root / "orphan.jpg").write_bytes(b"orphan")
        self.assertCountEqual(audit(self.db, self.root),
                              [("a/doc.md", "missing"), ("orphan.jpg", "untracked")])

    def test_invalid_files(self):
        for name, kind, data in [("a.md", "body", b""), ("b.md", "body", DOC.replace(b"note1", b"note2")),
                                 ("note1_01.webp", "image", b"RIFF"), ("note1.mp4", "video", b"<html>")]:
            with self.assertRaises(ValueError):
                store(self.root, name, data, "note1", kind)
        with self.assertRaises(ValueError):
            self.task("video", "SUCCESS")

    def test_report_counts_and_run_isolation(self):
        self.save()
        import base64
        img = base64.b64decode("UklGRiIAAABXRUJQVlA4IBYAAAAwAQCdASoBAAEADsD+JaQAA3AAAAAA")
        img_ref = store(self.root, "note1_01.webp", img, "note1", "image")
        self.task("image", "FAILED", slot=1, error="network")
        self.task("image", "SUCCESS", slot=1, artifact=img_ref)
        self.task("image", "FAILED", slot=2, error="invalid")
        self.task("video", "NO_MEDIA")
        data = summary(self.db, self.run_id)
        self.assertEqual(data["notes"], (1, 1, 0))
        self.assertEqual((data["partial"], data["pending"]), (1, 1))
        self.assertEqual(data["errors"], [("note1", "image", 2, "文件校验失败")])
        first = report(self.db, self.paths, self.run_id)
        text = first.read_text(encoding="utf8")
        self.assertIn("| 图片 | 1 | 1 |", text)
        second = db.begin_run(self.db, "link", "retry")
        db.discover(self.db, second, NOTE, existing_body=True)
        db.record(self.db, second, "note1", "image", "SKIPPED", slot=2)
        self.assertEqual(summary(self.db, second)["pending"], 0)
        copy = report(self.db, self.paths, self.run_id)
        self.assertNotEqual(copy, first)
        self.assertEqual(text, copy.read_text(encoding="utf8"))

    def test_logs_and_error_redaction(self):
        stream = io.StringIO()
        with redirect_stderr(stream):
            with self.assertRaises(RuntimeError):
                with logging_to(self.paths) as log:
                    log.info("note1 开始")
                    log.warning("Cookie: secretA")
                    log.error("https://example.org/?xsec_token=secretB")
                    raise RuntimeError("Authorization: Bearer secretC")
        for body in (stream.getvalue(), next(self.paths.logs.glob("*.log")).read_text(encoding="utf8")):
            self.assertIn("note1", body)
            self.assertIn("Traceback", body)
            self.assertNotIn("secret", body)
        with self.assertRaises(ValueError):
            self.task("body", "FAILED", error="Cookie: unsafe")
        self.assertEqual(db.tasks(self.db), [])
