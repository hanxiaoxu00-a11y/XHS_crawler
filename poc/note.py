"""单篇公开笔记原型。输入标准链接或脱敏 JSON，输出结构化数据。"""

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener


class StopRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def extract_page(html, note_id):
    marker = re.search(r"window\.__INITIAL_STATE__\s*=\s*", html)
    if not marker:
        raise ValueError("页面无笔记数据，请检查访问权限或页面格式")
    # 只处理字符串外的 undefined，不执行网页脚本。
    raw = html[marker.end():].split("</script>", 1)[0]
    raw = re.sub(r'"(?:[^"\\]++|\\.)*"|\bundefined\b',
                 lambda m: "null" if m[0] == "undefined" else m[0], raw)
    state, _ = json.JSONDecoder().raw_decode(raw)
    note = state["note"]["noteDetailMap"][note_id]["note"]
    if note.get("noteId") != note_id:
        raise ValueError("笔记 ID 不匹配")
    return note


def fetch(url):
    match = re.fullmatch(
        r"https://www\.xiaohongshu\.com/(?:explore|discovery/item)/([a-zA-Z0-9]+)"
        r"/?(?:\?[^#\s]*)?(?:#[^\s]*)?", url)
    if not match:
        raise ValueError("仅支持 www.xiaohongshu.com 的标准 HTTPS 笔记链接")
    with build_opener(StopRedirect()).open(url, timeout=15) as response:
        data = response.read(8_000_001)
    if len(data) > 8_000_000:
        raise ValueError("页面过大")
    return extract_page(data.decode("utf-8"), match[1])


def media_url(value):
    if isinstance(value, str) and value.startswith("https://") and urlsplit(value).hostname:
        return value
    return None


def parse(note):
    user = note["user"]
    for value in (note["noteId"], user["userId"], user["nickname"]):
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
              for item in note.get("imageList") or []]
    video = note["type"] == "video"
    streams = ((note.get("video") or {}).get("media") or {}).get("stream") or {}
    videos = []
    if video:
        for variants in streams.values():
            for item in variants:
                for link in [item.get("masterUrl"), *(item.get("backupUrls") or [])]:
                    if media_url(link):
                        videos.append({"url": link, "height": item.get("height"),
                                       "bitrate": item.get("videoBitrate")})
    return {
        "id": note["noteId"], "title": note["title"], "body": note["desc"],
        "author_id": user["userId"], "author": user["nickname"],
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
    source.add_argument("--json", type=Path, help="单篇笔记对象")
    args = cli.parse_args()
    try:
        note = fetch(args.url) if args.url else json.loads(args.json.read_text(encoding="utf-8-sig"))
        result = parse(note)
    except HTTPError as exc:
        cli.exit(1, f"HTTP {exc.code}，已停止请求，请检查访问权限。\n")
    except (URLError, OSError):
        cli.exit(1, "网络或文件读取失败。\n")
    except (ValueError, KeyError, AttributeError, TypeError, RecursionError):
        cli.exit(1, "链接、页面或笔记字段无效，请核对输入及访问权限。\n")
    sys.stdout.buffer.write((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
