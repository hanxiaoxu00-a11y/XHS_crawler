"""批量链接入口的解析、归档及独立媒体任务。"""
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import Error

from . import database as db
from .browser import AccessStopped, share_link, read_note
from .files import store, safe_name, validate, target


def read_links(path):
    if not path.exists():
        path.touch(exist_ok=False)
        print("已创建空链接文件，请填写链接后重试。")
    unique, invalid, duplicate = {}, [], []
    for index, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            address, key = share_link(line)
            db.identifier(key)
        except ValueError:
            invalid.append(index)
            continue
        if key in unique:
            duplicate.append(index)
        else:
            unique[key] = address
    return unique, invalid, duplicate


def markdown(note):
    key = note["id"]
    return (f"# {note['title']}\n\n- 作者：{note['author']}\n"
            f"- 发布时间：{note['published']}\n- 笔记ID：{key}\n"
            f"- 笔记链接：https://www.xiaohongshu.com/explore/{key}\n\n"
            f"## 正文\n\n{note['body']}\n").encode("utf-8")


def save_body(root, folder, note):
    title = safe_name(note["title"]) if note["title"].strip() else note["id"]
    stem = f"{note['published'][:10]} {title}"
    name = folder / (stem + ".md")
    path = target(root, name)
    if path.exists():
        data = path.read_bytes()
        try:
            validate(path, data, note["id"], "body")
        except ValueError:
            name = folder / f"{stem} {note['id']}.md"
        else:
            return store(root, name, data, note["id"], "body")
    return store(root, name, markdown(note), note["id"], "body")


def download(request, address, kind):
    if not address:
        raise ValueError("缺少地址")
    url = urlsplit(address)
    if (url.scheme != "https" or not url.hostname or url.username is not None
            or not url.hostname.endswith((".xhscdn.com", ".xiaohongshu.com"))
            or url.port not in (None, 443)):
        raise ValueError("不可用的媒体来源")
    response = request.get(address, headers={"Referer": "https://www.xiaohongshu.com/"},
                           max_redirects=0, timeout=90000)
    try:
        if response.status in (401, 403, 429) or 300 <= response.status < 400:
            raise AccessStopped("媒体请求受限")
        if response.status != 200:
            raise OSError("下载失败")
        data = response.body()
        length = response.headers.get("content-length")
        if length and not response.headers.get("content-encoding") and int(length) != len(data):
            raise ValueError("文件长度不符")
        if kind == "video" and data[4:8] == b"ftyp":
            return ".mp4", data
        if kind == "image":
            if data[8:12] == b"WEBP":
                return ".webp", data
            if data.startswith(b"\xff\xd8"):
                return ".jpg", data
            if data.startswith(b"\x89PNG"):
                return ".png", data
            if data[4:12] == b"ftypavif":
                return ".avif", data
        raise ValueError("无法识别的媒体")
    finally:
        response.dispose()


def archive(conn, run, root, note, request, images, videos, log):
    key = note["id"]
    db.discover(conn, run, note)
    folder = Path(safe_name(note["author"])) / note["published"][:7]
    try:
        artifact = save_body(root, folder, note)
    except (OSError, ValueError) as exc:
        log.error("%s 正文保存失败 %s", key, type(exc).__name__)
        db.record(conn, run, key, "body", "FAILED", error="invalid" if isinstance(exc, ValueError) else "write")
    else:
        db.record(conn, run, key, "body", "SUCCESS", artifact=artifact)
        log.info("%s 正文已保存", key)

    kind = "video" if note["type"] == "video" else "image"
    db.record(conn, run, key, "image" if kind == "video" else "video", "NO_MEDIA")
    if not (videos if kind == "video" else images):
        db.record(conn, run, key, kind, "SKIPPED")
        log.info("%s 主动跳过 %s", key, kind)
        return
    groups = ([[v["url"] for v in note["videos"]]] if kind == "video"
              else [[url] for url in note["images"]] or [[]])
    for index, candidates in enumerate(groups, 1):
        slot = 0 if kind == "video" else index
        base = key if kind == "video" else f"{key}_{index:02}"
        reason = "invalid"
        for address in dict.fromkeys(candidates):
            try:
                ext, data = download(request, address, kind)
                artifact = store(root, folder / kind / (base + ext), data, key, kind)
            except AccessStopped:
                db.record(conn, run, key, kind, "FAILED", slot=slot, error="access")
                raise
            except (Error, OSError, ValueError) as exc:
                reason = "network" if isinstance(exc, Error) else "invalid"
                if isinstance(exc, OSError):
                    reason = "write"
                log.warning("%s %s %s 失败 %s", key, kind, slot, type(exc).__name__)
                continue
            db.record(conn, run, key, kind, "SUCCESS", slot=slot, artifact=artifact)
            log.info("%s %s %s 已保存", key, kind, slot)
            break
        else:
            db.record(conn, run, key, kind, "FAILED", slot=slot, error=reason)


def collect(ctx, conn, run, root, links, images, videos, log):
    for key, address in links.items():
        page = ctx.new_page()
        try:
            log.info("%s 开始解析", key)
            try:
                note = read_note(page, address, key)
                db.identifier(note["author_id"])
            except AccessStopped:
                db.unavailable(conn, run, key, "access")
                raise
            except (Error, ValueError, KeyError, TypeError, AttributeError) as exc:
                log.error("%s 未能解析 %s", key, type(exc).__name__)
                db.unavailable(conn, run, key, "network" if isinstance(exc, Error) else "parse")
                continue
            archive(conn, run, root, note, ctx.request, images, videos, log)
        finally:
            page.close()
