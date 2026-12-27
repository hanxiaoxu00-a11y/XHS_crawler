"""运行日志只接收事件和可选的笔记 ID。报告从数据库生成。"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
import logging
import re
from uuid import uuid4

from .database import tasks
from .files import atomic_write


class Redacted(logging.Formatter):
    def format(self, record):
        line = super().format(record)
        return "\n".join(
            "[敏感内容已隐藏]" if re.search(
                r"(?i)cookie|authorization|bearer|token|secret|password|passwd|session|密码|凭据|https?://",
                part) else part
            for part in line.splitlines()
        )


@contextmanager
def logging_to(paths):
    paths.prepare()
    log = logging.Logger("xhs_crawler", logging.INFO)
    log.propagate = False
    file = paths.logs / datetime.now().strftime("crawler_%Y%m%d.log")
    disk = RotatingFileHandler(file, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    handlers = (disk, logging.StreamHandler())
    try:
        for h in handlers:
            h.setFormatter(Redacted("%(asctime)s %(levelname)s %(message)s"))
            log.addHandler(h)
        log.info("开始运行")
        yield log
    except Exception:
        log.exception("运行异常")
        raise
    finally:
        log.info("结束运行")
        for h in handlers:
            log.removeHandler(h)
            h.close()


def summary(db, run):
    info = db.execute("SELECT * FROM runs WHERE id=?", (run,)).fetchone()
    if not info:
        raise ValueError("未知运行")
    notes = db.execute("""SELECT count(*),coalesce(sum(is_new),0),coalesce(sum(existing_body),0)
                          FROM run_notes WHERE run_id=?""", (run,)).fetchone()
    rows = tasks(db, run)
    counts = Counter((r["kind"], r["status"]) for r in rows)
    states = defaultdict(set)
    errors = []
    failed = {"FAILED", "PARTIAL", "MANUAL_REVIEW"}
    for row in rows:
        states[row["note_id"]].add(row["status"])
        if row["status"] in failed:
            errors.append((row["note_id"], row["kind"], row["slot"], row["error_message"]))
    partial = sum("PARTIAL" in s or ("SUCCESS" in s and bool(s & failed)) for s in states.values())
    pending = sum(bool(s & failed) for s in states.values())
    unavailable = db.execute("SELECT note_id,reason FROM link_errors WHERE run_id=?", (run,)).fetchall()
    errors.extend((r["note_id"], "body", 0, r["reason"]) for r in unavailable)
    pending += len(unavailable)
    counts["body", "FAILED"] += len(unavailable)
    notes = (notes[0] + len(unavailable), notes[1], notes[2])
    return dict(info=info, notes=tuple(notes), counts=counts, errors=errors,
                partial=partial, pending=pending)


def report(db, paths, run):
    data = summary(db, run)
    info = data["info"]
    total, added, skipped = data["notes"]
    lines = ["# 采集报告", "", f"- 启动时间 {info['started']}",
             f"- 入口 {info['entry']}，模式 {info['mode']}，目标账号 {info['targets']}",
             f"- 发现 {total} 篇，新增 {added} 篇，已有正文跳过 {skipped} 篇",
             f"- 部分成功 {data['partial']} 篇，待补采或人工处理 {data['pending']} 篇",
             "", "按本次运行中每个任务的最后状态统计，图片按文件计。", "",
             "| 类型 | 成功 | 失败 | 部分完成 | 人工处理 | 主动跳过 | 无媒体 | 待处理 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for kind, title in [("body", "正文"), ("image", "图片"), ("video", "视频")]:
        values = [str(data["counts"][kind, s]) for s in
                  ("SUCCESS", "FAILED", "PARTIAL", "MANUAL_REVIEW", "SKIPPED", "NO_MEDIA", "PENDING")]
        lines.append("| " + title + " | " + " | ".join(values) + " |")
    lines.extend(["", "## 失败与待处理清单", ""])
    for key, kind, slot, error in data["errors"]:
        lines.append(f"- {key} · {kind} {slot} · {error}")
    if not data["errors"]:
        lines.append("无失败记录")
    filename = datetime.now().strftime("report_%Y%m%d_%H%M%S_") + uuid4().hex[:12] + ".md"
    path = paths.reports / filename
    atomic_write(path, ("\n".join(lines) + "\n").encode("utf-8"))
    return path
