"""用独立 Chrome 窗口验证一篇笔记。只输出统计，不导出登录凭据。"""

from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error, sync_playwright

from note import media_url, parse, share_link


PROFILE = Path(__file__).resolve().parents[1] / "data" / "browser_profile"
READ_NOTE = """id => {
    const state = window.__INITIAL_STATE__;
    const note = state?.note?.noteDetailMap?.[id]?.note ?? state?.noteData?.data?.noteData;
    if (note?.noteId !== id) return null;
    const {noteId, title, desc, user, time, type, imageList, video} = note;
    return {noteId, title, desc, user: {userId: user?.userId,
        nickname: user?.nickname ?? user?.nickName}, time, type, imageList, video};
}"""


def verify(page, address, note_id):
    # 播放器可能只暴露临时 blob。仅记录当前详情页实际加载的整段 MP4 候选。
    mp4 = set()

    def observe(response):
        if (response.status in (200, 206)
                and response.request.resource_type in ("media", "fetch", "xhr")
                and response.headers.get("content-type", "").split(";")[0] == "video/mp4"
                and media_url(response.url)
                and urlsplit(page.url).path.endswith("/" + note_id)
                and urlsplit(response.url).path.lower().endswith(".mp4")):
            mp4.add(response.url)

    page.on("response", observe)
    response = page.goto(address, wait_until="domcontentloaded", timeout=45000)
    if response and response.status >= 400:
        print("HTTP", response.status)
        return False
    prompted = False
    missing = 0
    retried = False
    for _ in range(300):
        page.wait_for_timeout(1000)
        current = urlsplit(page.url)
        if current.scheme != "https" or current.hostname != "www.xiaohongshu.com":
            print("非目标站点，已暂停")
            return False
        if "captcha" in current.path or "/verify" in current.path:
            print("需要安全验证，已暂停")
            return False
        if current.path.startswith("/login") or page.locator(".login-container, .login-modal").first.is_visible():
            if not prompted:
                print("请在独立 Chrome 窗口扫码登录", flush=True)
                prompted = True
            continue
        if prompted and note_id not in current.path and not retried:
            retried = True
            prompted = False
            response = page.goto(address, wait_until="domcontentloaded", timeout=45000)
            if response and response.status >= 400:
                print("HTTP", response.status)
                return False
            continue
        raw = page.evaluate(READ_NOTE, note_id)
        if raw:
            result = parse(raw)
            if result["type"] == "video" and not result["videos"]:
                # 只检查本篇详情页的播放器，不把推荐视频或 blob 当作下载地址。
                for attempt in range(10):
                    info = page.evaluate("""id => {
                        if (!location.pathname.endsWith('/' + id)) return null;
                        const players = [...document.querySelectorAll('video')]
                            .filter(v => v.getBoundingClientRect().width > 0);
                        if (players.length !== 1) return null;
                        const v = players[0];
                        return {url: v.currentSrc, height: v.videoHeight, ready: v.readyState};
                    }""", note_id)
                    if info and info["ready"] >= 1:
                        print("播放器元数据可读，高度", info["height"])
                        candidate = media_url(info["url"])
                        if not candidate and len(mp4) == 1:
                            candidate = next(iter(mp4))
                        if candidate:
                            result["videos"].append({"url": candidate, "height": info["height"],
                                                     "bitrate": None})
                            result["warnings"].remove("视频地址缺失")
                        break
                    page.wait_for_timeout(500)
            print("匹配笔记", result["type"], "标题长度", len(result["title"]),
                  "正文长度", len(result["body"]), "图片候选", sum(map(bool, result["images"])),
                  "视频候选", len(result["videos"]), "提示", result["warnings"])
            return bool(result["body"].strip())
        missing += 1
        if missing >= 10:
            print("页面没有匹配笔记")
            return False
    print("等待登录超时")
    return False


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
    except (Error, ValueError, KeyError, TypeError, AttributeError, OSError) as exc:
        print("验证失败", type(exc).__name__)
        raise SystemExit(1)
