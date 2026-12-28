"""批量链接入口的解析、归档及独立媒体任务。"""
from pathlib import Path
import time
import shutil
from urllib.parse import urlsplit

from playwright.sync_api import Error

from . import database as db
from .archive import author_folder, local_docs, needs, valid
from .browser import AccessStopped, share_link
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
                           max_redirects=0, timeout=300000)
    try:
        if response.status in (401, 403, 429) or 300 <= response.status < 400:
            raise AccessStopped("媒体请求受限")
        if response.status != 200:
            raise ConnectionError("下载失败")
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


def retry_network(action, log, attempts=3):
    for count in range(attempts + 1):
        try:
            return action(), count
        except (Error, ConnectionError, TimeoutError) as exc:
            if count == attempts:
                raise
            log.warning("临时请求异常 %s，第 %d 次重试", type(exc).__name__, count+1)
            time.sleep(2 ** count)


def save_one(conn, run, root, note, request, images, videos, log, previous, retry, docs,
             retries=3, body_enabled=True):
    key = note["id"]
    prior = previous.get(("body", 0))
    body_ok = valid(root, prior)
    db.discover(conn, run, note, existing_body=body_ok)
    folder = author_folder(conn, root, note["author_id"], note["author"]) / note["published"][:7]
    if not body_ok and body_enabled:
        try:
            if key in docs and not prior:
                path = docs[key]
                artifact = store(root, path.relative_to(root), path.read_bytes(), key, "body")
            else:
                artifact = save_body(root, folder, note)
        except (OSError, ValueError) as exc:
            log.error("%s 正文保存失败 %s", key, type(exc).__name__)
            db.record(conn, run, key, "body", "FAILED", error="invalid" if isinstance(exc, ValueError) else "write")
            if isinstance(exc, OSError) and exc.errno == 28:
                raise
        else:
            db.record(conn, run, key, "body", "SUCCESS", artifact=artifact)
            log.info("%s 正文已保存", key)

    kind = "video" if note["type"] == "video" else "image"
    other = "image" if kind == "video" else "video"
    if not any(k == other for k, _ in previous):
        db.record(conn, run, key, other, "NO_MEDIA")
    if not (videos if kind == "video" else images):
        if not any(k == kind for k, _ in previous):
            db.record(conn, run, key, kind, "SKIPPED")
        return
    groups = ([[v["url"] for v in note["videos"]]] if kind == "video"
              else [[url] for url in note["images"]] or [[]])
    planned = []
    for index, candidates in enumerate(groups, 1):
        slot = 0 if kind == "video" else index
        if not needs(previous.get((kind, slot)), root, retry):
            continue
        planned.append((slot, candidates))
        db.record(conn, run, key, kind, "PENDING", slot=slot)
    for slot, candidates in planned:
        base = key if kind == "video" else f"{key}_{slot:02}"
        reason, count = "invalid", 0
        for address in dict.fromkeys(candidates):
            try:
                (ext, data), count = retry_network(lambda: download(request, address, kind), log, retries)
                name = folder / kind / (base + ext)
                old = previous.get((kind, slot))
                if old and old["status"] == "SUCCESS" and target(root, name).exists():
                    name = folder / kind / (base + "_recovered_" + run[:8] + ext)
                artifact = store(root, name, data, key, kind)
            except AccessStopped:
                db.record(conn, run, key, kind, "FAILED", slot=slot, error="access")
                raise
            except (Error, ConnectionError, TimeoutError):
                reason, count = "network", retries
                continue
            except ValueError:
                reason = "invalid"
                continue
            except OSError as exc:
                reason = "write"
                if exc.errno == 28:
                    db.record(conn, run, key, kind, "FAILED", slot=slot, error=reason)
                    raise
                break
            db.record(conn, run, key, kind, "SUCCESS", slot=slot, artifact=artifact, retries=count)
            log.info("%s %s %s 已保存", key, kind, slot)
            break
        else:
            reason = reason or "invalid"
        if db.latest(conn, key)[kind, slot]["status"] == "PENDING":
            status = "MANUAL_REVIEW" if reason == "network" else "FAILED"
            db.record(conn, run, key, kind, status, slot=slot, error=reason, retries=count)
            log.error("%s %s %s %s", key, kind, slot, reason)


def collect(ctx, conn, run, root, links, images, videos, log, *, mode="full",
            retries=3, account=None, body=True, docs=None, dates=None, exclusions=None):
    exclusions = {} if exclusions is None else exclusions
    retry = mode == "retry"
    docs = local_docs(root) if docs is None else docs
    for index, (key, address) in enumerate(links.items(), 1):
        if shutil.disk_usage(root).free < 512 * 1024**2:
            raise OSError(28, "磁盘空间不足")
        rows = db.latest(conn, key)
        if retry and not rows and not conn.execute(
                "SELECT 1 FROM link_errors WHERE note_id=?", (key,)).fetchone():
            exclusions[key] = "无历史补采任务"
            continue
        if key in docs and not rows and not retry:
            log.info("%s 已有本地文档，无需请求", key)
            exclusions[key] = "已有本地正文，媒体状态未核实"
            continue
        body_ok = valid(root, rows.get(("body", 0)))
        selected = {"image": images, "video": videos, "body": body}
        pending = any(selected[k] and needs(row, root, retry) for (k, _), row in rows.items())
        missing = rows and any(selected[k] and not any(t == k for t, _ in rows) for k in selected)
        if rows and not pending and not missing:
            if body_ok:
                db.skip_existing(conn, run, key)
            else:
                exclusions[key] = "未选择补采或需人工检查"
            log.info("%s 无需重复请求", key)
            continue
        log.info("%d/%d %s 开始解析", index, len(links), key)
        try:
            note, _ = retry_network(lambda: ctx.read(address, key), log, retries)
            db.identifier(note["author_id"])
            if note["id"] != key or (account and note["author_id"] != account):
                raise ValueError("笔记来源不匹配")
            if dates and not dates[0] <= note["published"][:10] <= dates[1]:
                exclusions[key] = "实际发布时间不在日期范围内"
                continue
        except AccessStopped:
            db.unavailable(conn, run, key, "access")
            raise
        except (Error, ValueError, KeyError, TypeError, AttributeError, ConnectionError, TimeoutError) as exc:
            network = isinstance(exc, (Error, ConnectionError, TimeoutError))
            log.error("%s 未能解析 %s", key, type(exc).__name__)
            db.unavailable(conn, run, key, "network" if network else "parse")
            continue
        save_one(conn, run, root, note, ctx.request, images, videos, log, rows, retry, docs,
                 retries, body)
