import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from note import fetch, parse


class NoteTests(unittest.TestCase):
    def setUp(self):
        self.note = dict(noteId="abc", title="标题", desc='undefined "测试"\n\n第二段',
                         user=dict(userId="u", nickname="作者"), time=1704067200000,
                         type="normal", imageList=[dict(urlDefault="https://example.org/1")])
        self.url = "https://www.xiaohongshu.com/explore/abc"

    @patch("note.build_opener")
    def test_link(self, opener):
        state = {"note": {"noteDetailMap": {"abc": {"note": self.note}}}}
        raw = json.dumps(state, ensure_ascii=False)
        html = 'window.__INITIAL_STATE__={"unused":undefined,' + raw[1:] + ';</script>'
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = html.encode()
        result = parse(fetch(self.url))
        self.assertEqual(result["body"], self.note["desc"])
        self.assertEqual(result["published"], "2024-01-01T08:00:00+08:00")
        self.assertEqual(result["author_id"], "u")
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = html.replace(
            '"noteId": "abc"', '"noteId": "other"').encode()
        with self.assertRaisesRegex(ValueError, "ID"):
            fetch(self.url)

    @patch("note.build_opener")
    def test_wrong_domain(self, opener):
        with self.assertRaises(ValueError):
            fetch("https://example.org")
        opener.assert_not_called()

    def test_images(self):
        self.note["imageList"] += [{}, {"urlPre": "https://example.org/3"}]
        result = parse(self.note)
        self.assertEqual(result["images"], ["https://example.org/1", None, "https://example.org/3"])
        self.assertTrue(result["warnings"])

    def test_video(self):
        self.note.update(type="video")
        self.assertTrue(parse(self.note)["warnings"])
        self.note["video"] = {"media": {"stream": {"h264": [
            {"height": 720, "backupUrls": ["https://example.org/v"]}]}}}
        result = parse(self.note)
        self.assertEqual(result["images"], [])
        self.assertEqual(len(result["covers"]), 1)
        self.assertEqual(result["videos"][0]["height"], 720)

    def test_missing_body(self):
        del self.note["desc"]
        with self.assertRaises(KeyError):
            parse(self.note)

    @patch("note.build_opener")
    def test_blocked(self, opener):
        opener.return_value.open.side_effect = HTTPError(self.url, 403, "", {}, None)
        with self.assertRaises(HTTPError):
            fetch(self.url)
        opener.return_value.open.assert_called_once()
