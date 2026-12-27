"""用独立 Chrome 窗口验证一篇笔记。只输出统计，不导出登录凭据。"""
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from playwright.sync_api import Error, sync_playwright
from xhs_crawler.browser import AccessStopped, READ_NOTE, read_note, share_link, media_url, parse
from xhs_crawler.config import Paths

PROFILE = Paths().browser


def verify(page, address, note_id):
    item = read_note(page, address, note_id)
    print("匹配笔记", item["type"], "标题长度", len(item["title"]),
          "正文长度", len(item["body"]), "图片候选", sum(map(bool, item["images"])),
          "视频候选", len(item["videos"]), "提示", item["warnings"])
    return bool(item["body"].strip())


def main():
    address, note_id = share_link(input("分享链接："))
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(PROFILE, channel="chrome", headless=False)
        try:
            return verify(context.pages[0], address, note_id)
        finally:
            context.close()


if __name__ == "__main__":
    try:
        raise SystemExit(0 if main() else 1)
    except (AccessStopped, Error, ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print("验证失败", type(exc).__name__)
        raise SystemExit(1)
