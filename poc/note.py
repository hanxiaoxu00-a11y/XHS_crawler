"""单篇公开笔记原型。输入标准链接或脱敏 JSON，输出结构化数据。"""

import argparse
import json
import re
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from curl_cffi import requests
from urllib.parse import urlsplit
from xhs_crawler.browser import AccessStopped, parse, share_link, media_url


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
