import io
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from xhs_crawler import database as db
from xhs_crawler.config import Paths
from xhs_crawler.links import read_links, collect, download
from xhs_crawler.files import audit
from xhs_crawler.reporting import summary
from xhs_crawler.browser import AccessStopped


class LinkTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.paths = Paths(Path(tmp.name))
        self.conn = db.connect(self.paths)
        self.addCleanup(self.conn.close)
        self.run_id = db.begin_run(self.conn, "link", "full")

    def test_input(self):
        f = self.paths.data / "urls.txt"
        with redirect_stdout(io.StringIO()):
            self.assertEqual(read_links(f), ({}, [], []))
        f.write_text("# 说明\n\nhttps://www.xiaohongshu.com/explore/abc?source=a\n"
                     "https://www.xiaohongshu.com/discovery/item/abc?source=b\n"
                     "bad\n分享 https://www.xiaohongshu.com/explore/def", encoding="utf-8-sig")
        links, bad, repeated = read_links(f)
        self.assertEqual((list(links), bad, repeated), (["abc", "def"], [5], [4]))

    def batch(self, notes, images=True, videos=False):
        ctx = Mock()
        ctx.request.get.return_value.status = 500
        with patch("xhs_crawler.links.read_note", side_effect=notes):
            collect(ctx, self.conn, self.run_id, self.paths.archive,
                    {str(i): "example" for i in range(len(notes))}, images, videos, Mock())
        return summary(self.conn, self.run_id)

    def test_mixed_and_failed_media(self):
        base = dict(title="同名", body="甲\n\n乙", published="2026-01-02",
                    type="normal", images=["https://a.xhscdn.com/x"], videos=[])
        results = self.batch([
            dict(base, id="0", author="A", author_id="a"),
            dict(base, id="1", author="B", author_id="b", type="video"),
            dict(base, id="2", author="A", author_id="a"),
            ValueError("无效"),
        ])
        self.assertEqual(results["notes"], (4, 3, 0))
        self.assertEqual(results["partial"], 2)
        self.assertEqual(results["counts"]["video", "SKIPPED"], 1)
        self.assertEqual(results["counts"]["body", "FAILED"], 1)
        self.assertEqual(audit(self.conn, self.paths.archive), [])
        files = list(self.paths.archive.rglob("*.md"))
        self.assertEqual(len(files), 3)
        self.assertEqual({f.parent.parent.name for f in files}, {"A", "B"})
        for f in files:
            self.assertIn("甲\n\n乙", f.read_text(encoding="utf-8"))

    def test_access_limit(self):
        with self.assertRaises(AccessStopped):
            self.batch([AccessStopped(), RuntimeError("不应处理后续链接")])
        self.assertEqual(summary(self.conn, self.run_id)["pending"], 1)

    def test_reject_external_media_and_redirect(self):
        request = Mock()
        with self.assertRaises(ValueError):
            download(request, "https://cdn.xhscdn.com.example.org/p", "image")
        request.get.assert_not_called()
        request.get.return_value.status = 302
        with self.assertRaises(AccessStopped):
            download(request, "https://cdn.xhscdn.com/p", "image")
        request.get.return_value.dispose.assert_called_once()
