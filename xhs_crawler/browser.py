"""通过独立浏览器读取用户指定的单篇笔记。"""
import re
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit


class AccessStopped(Exception):
    """遇到访问限制时停止批次。"""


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


def read_note(page, address, note_id):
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
        if current.scheme != "https" or current.hostname != "www.xiaohongshu.com":
            raise AccessStopped("非目标站点")
        if "captcha" in current.path or "/verify" in current.path:
            raise AccessStopped("需要安全验证")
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
