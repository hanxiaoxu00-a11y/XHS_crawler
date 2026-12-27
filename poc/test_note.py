import json
import unittest
from unittest.mock import patch
from unittest.mock import Mock

from note import fetch, parse, AccessStopped


class NoteTests(unittest.TestCase):
    def setUp(self):
        self.note = dict(noteId="abc", title="标题", desc='undefined "测试"\n\n第二段',
                         user=dict(userId="u", nickname="作者"), time=1704067200000,
                         type="normal", imageList=[dict(urlDefault="https://example.org/1")])
        self.url = "https://www.xiaohongshu.com/explore/abc"

    @patch("note.requests.Session")
    def test_link(self, opener):
        state = {"note": {"noteDetailMap": {"abc": {"note": self.note}}}}
        raw = json.dumps(state, ensure_ascii=False)
        html = 'window.__INITIAL_STATE__={"unused":undefined,' + raw[1:] + ';</script>'
        client = opener.return_value.__enter__.return_value
        response = client.stream.return_value.__enter__.return_value
        response.status_code = 200
        response.iter_content.return_value = [html.encode()]
        result = parse(fetch(self.url))
        self.assertEqual(result["body"], self.note["desc"])
        self.assertEqual(result["published"], "2024-01-01T08:00:00+08:00")
        self.assertEqual(result["author_id"], "u")
        response.iter_content.return_value = [html.replace(
            '"noteId": "abc"', '"noteId": "other"').encode()]
        with self.assertRaisesRegex(ValueError, "ID"):
            fetch(self.url)

    @patch("note.requests.Session")
    def test_wrong_domain(self, opener):
        with self.assertRaises(ValueError):
            fetch("https://example.org")
        opener.assert_not_called()

    def test_images(self):
        self.note["imageList"] += [{}, {"urlPre": "https://example.org/3"}]
        result = parse(self.note)
        self.assertEqual(result["images"], ["https://example.org/1", None, "https://example.org/3"])
        self.assertTrue(result["warnings"])

    def test_cdn(self):
        self.note["imageList"] = [{"urlDefault": "http://a.xhscdn.com/photo?q=1"},
                                  {"urlDefault": "http://a.xhscdn.com.example.org/photo"}]
        self.assertEqual(parse(self.note)["images"], ["https://a.xhscdn.com/photo?q=1", None])

    def test_video(self):
        self.note.update(type="video")
        self.assertTrue(parse(self.note)["warnings"])
        self.note["video"] = {"media": {"stream": {"h264": [
            {"height": 720, "backupUrls": ["https://example.org/v"]}]}}}
        result = parse(self.note)
        self.assertEqual(result["images"], [])
        self.assertEqual(len(result["covers"]), 1)
        self.assertEqual(result["videos"][0]["height"], 720)

    def test_video_cdn(self):
        self.note.update(type="video", video={"media": {"stream": {"h264": [
            {"masterUrl": "http://a.xhscdn.com/test.mp4?q=1"}]}}})
        self.assertEqual(parse(self.note)["videos"][0]["url"], "https://a.xhscdn.com/test.mp4?q=1")

    def test_missing_body(self):
        del self.note["desc"]
        with self.assertRaises(KeyError):
            parse(self.note)

    @patch("note.requests.Session")
    def test_blocked(self, opener):
        client = opener.return_value.__enter__.return_value
        response = client.stream.return_value.__enter__.return_value
        for status in (302, 403, 429):
            response.status_code = status
            response.headers = {"location": "/login"}
            with self.assertRaises(AccessStopped):
                fetch(self.url)
            self.assertFalse(client.stream.call_args.kwargs["allow_redirects"])
            self.assertNotIn("Cookie", client.stream.call_args.kwargs["headers"])
        response.iter_content.assert_not_called()

    @patch("note.requests.Session")
    def test_share(self, opener):
        client = opener.return_value.__enter__.return_value
        response = client.stream.return_value.__enter__.return_value
        response.status_code = 200
        self.note["user"] = dict(userId="u", nickName="作者")
        self.note["imageList"] = [dict(infoList=[dict(url="https://example.org/img")])]
        state = dict(noteData=dict(data=dict(noteData=self.note)))
        response.iter_content.return_value = [("window.__INITIAL_STATE__=" + json.dumps(state)).encode()]
        cookie = Mock()
        cookie.read_text.return_value = "example=mock"
        shared = "分享 " + self.url.replace(".", chr(92)+".") + "?source=test" + chr(92)
        result = parse(fetch(shared, cookie_file=cookie))
        self.assertEqual(result["author"], "作者")
        self.assertEqual(result["images"], ["https://example.org/img"])
        self.assertEqual(client.stream.call_args.args[1], self.url+"?source=test")
        self.assertEqual(client.stream.call_args.kwargs["headers"]["Cookie"], "example=mock")
        cookie.read_text.return_value = "test=x\nInjected: value"
        with self.assertRaises(ValueError):
            fetch(self.url, cookie_file=cookie)
        client.stream.assert_called_once()


if __name__ == "__main__":
    unittest.main()
