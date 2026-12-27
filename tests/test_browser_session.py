import unittest
from unittest.mock import MagicMock, patch

from playwright.sync_api import Error

from xhs_crawler.browser import BrowserSession, AccessStopped, LoginRequired, _login_visible


class BrowserTests(unittest.TestCase):
    def setUp(self):
        self.pw = MagicMock()
        self.contexts = [MagicMock() for _ in range(3)]
        self.launch = self.pw.chromium.launch_persistent_context
        self.launch.side_effect = self.contexts
        self.login = self.contexts[1].pages[0]
        self.login.goto.return_value.status = 200
        self.login.url = "https://www.xiaohongshu.com/explore/abc"
        self.login.locator.return_value.first.is_visible.return_value = False
        self.login.locator.return_value.filter.return_value.first.is_visible.return_value = True

    def modes(self):
        return [call.kwargs["headless"] for call in self.launch.call_args_list]

    @patch("xhs_crawler.browser.read_note")
    def test_resume_current_note(self, read):
        read.side_effect = [LoginRequired(), "one", "two"]
        with BrowserSession(self.pw, "profile") as browser:
            self.assertEqual(browser.read("url1", "1"), "one")
            self.assertEqual(browser.read("url2", "2"), "two")
            self.assertIs(browser.request, self.contexts[2].request)
        self.assertEqual([c.args[1:] for c in read.call_args_list],
                         [("url1", "1"), ("url1", "1"), ("url2", "2")])
        self.assertEqual(self.modes(), [True, False, True])
        for context in self.contexts:
            context.close.assert_called_once()

    @patch("xhs_crawler.browser.read_note", side_effect=LoginRequired())
    def test_no_popup_loop(self, read):
        with self.assertRaises(AccessStopped), BrowserSession(self.pw, "profile") as browser:
            browser.read("url", "1")
        self.assertEqual(self.modes(), [True, False, True])

    @patch("xhs_crawler.browser.read_note", side_effect=LoginRequired())
    def test_timeout(self, read):
        self.login.url = "https://www.xiaohongshu.com/login"
        with self.assertRaisesRegex(AccessStopped, "超时"), BrowserSession(self.pw, "profile") as browser:
            browser.read("url", "1")
        self.assertEqual(self.modes(), [True, False])
        self.contexts[1].close.assert_called_once()

    @patch("xhs_crawler.browser.read_note", side_effect=AccessStopped())
    def test_restriction_does_not_prompt(self, read):
        with self.assertRaises(AccessStopped), BrowserSession(self.pw, "profile") as browser:
            browser.read("url", "1")
        self.assertEqual(self.modes(), [True])

    @patch("xhs_crawler.browser.read_note", side_effect=LoginRequired())
    def test_closed_login_window_stops_batch(self, read):
        self.login.goto.side_effect = Error("closed")
        with self.assertRaises(AccessStopped), BrowserSession(self.pw, "profile") as browser:
            browser.read("url", "1")
        self.assertEqual(self.modes(), [True, False])

    @patch("xhs_crawler.browser.read_note")
    def test_headed(self, read):
        with BrowserSession(self.pw, "profile", headed=True) as browser:
            browser.read("url", "1")
        self.assertTrue(read.call_args.kwargs["interactive"])
        self.assertEqual(self.modes(), [False])

    def test_login_detection(self):
        self.assertFalse(_login_visible(self.login))
        self.login.locator.return_value.first.is_visible.return_value = True
        self.assertTrue(_login_visible(self.login))
        self.login.url = "https://www.xiaohongshu.com/verify"
        with self.assertRaises(AccessStopped):
            _login_visible(self.login)
