import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from xhs_crawler import database as db
from xhs_crawler.accounts import Account, Scan
from xhs_crawler.config import Paths
from xhs_crawler.reporting import completion, report


class CompletionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = Paths(Path(tmp.name))
        self.conn = db.connect(self.paths)
        self.addCleanup(self.conn.close)
        self.run = db.begin_run(self.conn, "account", "full", 1)
        account = Account.parse("https://www.xiaohongshu.com/user/profile/A", "2024-01-01")
        self.scan = Scan(account, Mock(), self.conn, self.run, "full")
        self.scan.accept(dict(name="作者", pinned=["a"], more=False,
                              items=[["a", 1704067200000, "A", "private"],
                                     ["b", 1609459200000, "A", "private"]]))
        self.assertEqual(list(self.scan.links), ["a"])
        db.discover(self.conn, self.run, dict(id="a", author_id="A", author="作者",
                                             title="测试", published="2024-01-01"))
        db.record(self.conn, self.run, "a", "body", "SUCCESS", artifact=("doc.md", "test"))
        db.record(self.conn, self.run, "a", "image", "NO_MEDIA")
        db.record(self.conn, self.run, "a", "video", "SUCCESS", artifact=("a.mp4", "test"))

    def result(self, **kwargs):
        return completion(self.conn, self.run, selected={"a"}, **kwargs)

    def test_scope(self):
        self.assertIn("已采齐", self.result()["headline"])
        for options in (dict(limited=2), dict(images=False), dict(stopped=True), dict(invalid=[3])):
            self.assertNotIn("已采齐", self.result(**options)["headline"])
        self.scan.save("incomplete")
        self.assertTrue(self.result()["incomplete"])
        self.assertIn("未确认扫完", self.result()["headline"])

    def test_detail(self):
        db.record(self.conn, self.run, "a", "image", "FAILED", slot=2, error="network")
        db.record(self.conn, self.run, "a", "image", "PENDING", slot=3)
        result = completion(self.conn, self.run, selected={"a", "c"}, stopped=True)
        self.assertEqual(result["pending"], 2)
        text = report(self.conn, self.paths, self.run, result=result).read_text(encoding="utf8")
        for part in ("第 2 张", "请求失败", "第 3 张", "未执行", "/explore/c"):
            self.assertIn(part, text)
        self.assertNotIn("private", text)

    def test_previous_failure_is_not_success(self):
        db.record(self.conn, self.run, "a", "video", "MANUAL_REVIEW", error="network")
        later = db.begin_run(self.conn, "link", "full")
        db.skip_existing(self.conn, later, "a")
        result = completion(self.conn, later, selected={"a"})
        self.assertEqual(result["pending"], 1)
        self.assertIn("有漏采", result["headline"])
