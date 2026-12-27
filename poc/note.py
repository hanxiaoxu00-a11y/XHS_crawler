"""单篇公开笔记原型。输入标准链接或脱敏 JSON，输出结构化数据。"""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from curl_cffi import requests


class AccessStopped(Exception):
    """访问限制，调用者应暂停批次。"""


def extract_page(html, note_id):
    marker = re.search(r"window\.__INITIAL_STATE__\s*=\s*", html)
    if not marker:
        raise ValueError("页面无笔记数据，请检查访问权限或页面格式")
    # 只处理字符串外的 undefined，不执行网页脚本。
    raw = html[marker.end():].split("</script>", 1)[0]
    raw = re.sub(r'"(?:[^"\\]|\\.)*"|\bundefined\b',
                 lambda m: "null" if m[0] == "undefined" else m[0], raw)
    state, _ = json.JSONDecoder().raw_decode(raw)
    details = (state.get("note") or {}).get("noteDetailMap") or {}
    nested = ((state.get("noteData") or {}).get("data") or {}).get("noteData")
    for note in ((details.get(note_id) or {}).get("note"), nested):
        if isinstance(note, dict) and note.get("noteId") == note_id:
            return note
    raise ValueError("缺少笔记或 ID 不匹配")


def share_link(url):
    text = re.sub(r"\\([.:/])", r"\1", url).strip().rstrip("\\")
    match = re.search(
        r"https://www\.xiaohongshu\.com/(?:explore|discovery/item)/([a-zA-Z0-9]+)"
        r"/?(?:\?[^#\s\\]*)?(?=#|\s|$)", text)
    if not match:
        raise ValueError("仅支持 www.xiaohongshu.com 的标准 HTTPS 笔记链接")
    return match[0], match[1]


def fetch(url, *, cookie_file=None):
    address, note_id = share_link(url)
    headers = {"Accept": "text/html", "Referer": "https://www.xiaohongshu.com/"}
    if cookie_file is not None:
        cookie = cookie_file.read_text(encoding="utf-8-sig").strip()
        if not cookie.isascii() or not cookie.isprintable() or "=" not in cookie:
            raise ValueError("Cookie 格式错误")
        headers["Cookie"] = cookie
    with requests.Session() as client:
        with client.stream("GET", address, headers=headers, timeout=15,
                           allow_redirects=False) as response:
            if response.status_code != 200:
                login = urlsplit(response.headers.get("location", "")).path == "/login"
                reason = "跳转登录页" if login else "请求停止"
                raise AccessStopped(f"HTTP {response.status_code} {reason}")
            data = bytearray()
            for chunk in response.iter_content():
                if len(data) + len(chunk) > 8_000_000:
                    raise ValueError("页面过大")
                data.extend(chunk)
    return extract_page(data.decode("utf-8"), note_id)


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


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    cli.add_argument("--cookie-file", type=Path, help="可选，本地单行 Cookie 文件")
    source.add_argument("--json", type=Path, help="单篇笔记对象")
    args = cli.parse_args()
    try:
        note = fetch(args.url, cookie_file=args.cookie_file) if args.url else json.loads(args.json.read_text(encoding="utf-8-sig"))
        result = parse(note)
    except AccessStopped as exc:
        cli.exit(1, f"{exc}\n")
    except (requests.exceptions.RequestException, OSError):
        cli.exit(1, "网络或文件读取失败。\n")
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
        cli.exit(1, "链接、页面或笔记字段无效，请核对输入及访问权限。\n")
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
