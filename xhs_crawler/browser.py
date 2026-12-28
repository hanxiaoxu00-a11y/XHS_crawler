"""通过独立浏览器读取用户指定的单篇笔记。"""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit

from playwright.sync_api import Error


class AccessStopped(Exception):
    """遇到访问限制时停止批次。"""


class LoginRequired(AccessStopped):
    """仅登录页或明确的登录弹窗触发前台切换。"""


def _login_visible(page):
    current = urlsplit(page.url)
    if current.scheme != "https" or current.hostname != "www.xiaohongshu.com":
        raise AccessStopped("非目标站点")
    if "captcha" in current.path or "/verify" in current.path:
        raise AccessStopped("需要安全验证")
    return (current.path.startswith("/login")
            or page.locator(".login-container:visible, .login-modal:visible").first.is_visible())


class BrowserSession:
    """同一时刻只有一个 Chrome 实例使用项目专用目录。"""

    def __init__(self, pw, profile, *, headed=False, unattended=False):
        self.chromium = pw.chromium
        self.profile = profile
        self.headed = headed
        self.unattended = unattended
        self.context = None

    def _launch(self, visible):
        self.close()
        self.context = self.chromium.launch_persistent_context(
            self.profile, channel="chrome", headless=not visible)

    def close(self):
        if self.context is not None:
            context, self.context = self.context, None
            context.close()

    def __enter__(self):
        self._launch(self.headed)
        return self

    def __exit__(self, *args):
        self.close()

    @property
    def request(self):
        return self.context.request

    def _read(self, address, key):
        page = self.context.new_page()
        try:
            return read_note(page, address, key, interactive=self.headed)
        finally:
            if not page.is_closed():
                page.close()

    def read(self, address, key):
        try:
            return self._read(address, key)
        except LoginRequired:
            if self.headed or self.unattended:
                raise
        try:
            self._login(address)
        except Error as exc:
            raise AccessStopped("登录窗口已关闭或无法恢复浏览器") from exc
        # 只尝试恢复一次，避免登录未持久化时反复弹窗。
        return self._read(address, key)

    def _login(self, address):
        print("需要登录，正在打开专用 Chrome。请在 5 分钟内扫码。", flush=True)
        self._launch(True)
        page = self.context.pages[0] if self.context.pages else self.context.new_page()
        response = page.goto(address, wait_until="domcontentloaded", timeout=45000)
        if response and response.status >= 400:
            raise AccessStopped("登录页面不可用")
        for _ in range(300):
            page.wait_for_timeout(1000)
            if not _login_visible(page) and page.locator(
                'a[href*="/user/profile/"]:visible'
            ).filter(has_text=re.compile(r"^\s*我\s*$")).first.is_visible():
                break
        else:
            raise AccessStopped("等待登录超时")
        self._launch(False)
        print("已返回后台，继续当前笔记。", flush=True)


def share_link(url):
    text = re.sub(r"\\([.:/])", r"\1", url).strip().rstrip("\\")
    match = re.search(
        r"https://www\.xiaohongshu\.com/(?:explore|discovery/item)/([a-zA-Z0-9]+)"
        r"/?(?:\?[^#\s\\]*)?(?=#|\s|$)", text)
    if not match:
        raise ValueError("仅支持 www.xiaohongshu.com 的标准 HTTPS 笔记链接")
    return match[0], match[1]


def media_url(value):
    if not isinstance(value, str):
        return None
    parts = urlsplit(value)
    if not parts.hostname or parts.username is not None:
        return None
    if value.startswith("https://"):
        return value
    # 部分页面只给出 HTTP 地址。仅将平台 CDN 转为 HTTPS 候选，仍需另验文件。
    if parts.scheme == "http" and parts.hostname.endswith(".xhscdn.com") and not parts.port:
        return parts._replace(scheme="https").geturl()
    return None


def parse(note):
    user = note["user"]
    nickname = user.get("nickname") or user.get("nickName")
    for value in (note["noteId"], user["userId"], nickname):
        if not isinstance(value, str) or not value.strip():
            raise ValueError("缺少笔记或作者标识")
    if not all(isinstance(note[k], str) for k in ("title", "desc")):
        raise ValueError("标题或正文格式不正确")
    stamp = note["time"]
    if type(stamp) is not int or not 10**12 <= stamp < 10**13:
        raise ValueError("需要毫秒级发布时间")
    published = datetime.fromtimestamp(stamp / 1000, timezone(timedelta(hours=8)))
    if note["type"] not in ("normal", "video"):
        raise ValueError("未知笔记类型")
    images = [media_url(item.get("urlDefault")) or media_url(item.get("urlPre"))
              or next((media_url(i.get("url")) for i in item.get("infoList") or []
                       if media_url(i.get("url"))), None)
              for item in note.get("imageList") or []]
    video = note["type"] == "video"
    streams = ((note.get("video") or {}).get("media") or {}).get("stream") or {}
    videos = []
    if video:
        for variants in streams.values():
            for item in variants:
                for link in [item.get("masterUrl"), *(item.get("backupUrls") or [])]:
                    if candidate := media_url(link):
                        videos.append({"url": candidate, "height": item.get("height"),
                                       "bitrate": item.get("videoBitrate")})
    videos.sort(key=lambda v: (int(v["height"] or 0), int(v["bitrate"] or 0)), reverse=True)
    return {
        "id": note["noteId"], "title": note["title"], "body": note["desc"],
        "author_id": user["userId"], "author": nickname,
        "published": published.isoformat(), "type": note["type"],
        "images": [] if video else images, "covers": images if video else [],
        "videos": videos,
        "warnings": (["正文为空，需核对"] if not note["desc"].strip() else [])
        + (["视频地址缺失"] if video and not videos else [])
        + (["图片地址不完整"] if not video and (not images or None in images) else []),
    }


READ_NOTE = """id => {
    const state = window.__INITIAL_STATE__;
    const note = state?.note?.noteDetailMap?.[id]?.note ?? state?.noteData?.data?.noteData;
    if (note?.noteId !== id) return null;
    const {noteId, title, desc, user, time, type, imageList, video} = note;
    return {noteId, title, desc, user: {userId: user?.userId,
        nickname: user?.nickname ?? user?.nickName}, time, type, imageList, video};
}"""


def read_note(page, address, note_id, *, interactive=False):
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
        raise AccessStopped("页面不可用")
    prompted = False
    missing = 0
    retried = False
    for _ in range(300):
        page.wait_for_timeout(1000)
        current = urlsplit(page.url)
        if _login_visible(page):
            if not interactive:
                raise LoginRequired("请检查登录状态")
            if not prompted:
                print("请在独立 Chrome 窗口扫码登录", flush=True)
                prompted = True
            continue
        if prompted and note_id not in current.path and not retried:
            retried = True
            prompted = False
            response = page.goto(address, wait_until="domcontentloaded", timeout=45000)
            if response and response.status >= 400:
                raise AccessStopped("页面不可用")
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
                        candidate = media_url(info["url"])
                        if not candidate and len(mp4) == 1:
                            candidate = next(iter(mp4))
                        if candidate:
                            result["videos"].append({"url": candidate, "height": info["height"],
                                                     "bitrate": None})
                            result["warnings"].remove("视频地址缺失")
                        break
                    page.wait_for_timeout(500)
            return result
        missing += 1
        if missing >= 10:
            raise ValueError("页面没有匹配笔记")
    raise AccessStopped("等待登录超时")
