"""运行日志只接收事件和可选的笔记 ID。报告从数据库生成。"""
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime
from logging.handlers import RotatingFileHandler
import logging
import re
from uuid import uuid4

from .database import latest, tasks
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
    failed = {"FAILED", "PARTIAL", "MANUAL_REVIEW", "PENDING"}
    for row in rows:
        states[row["note_id"]].add(row["status"])
        if row["status"] in failed:
            errors.append((row["note_id"], row["kind"], row["slot"], row["error_message"] or "任务尚未完成"))
    partial = sum("PARTIAL" in s or ("SUCCESS" in s and bool(s & failed)) for s in states.values())
    pending = sum(bool(s & failed) for s in states.values())
    unavailable = db.execute("SELECT note_id,reason FROM link_errors WHERE run_id=?", (run,)).fetchall()
    errors.extend((r["note_id"], "body", 0, r["reason"]) for r in unavailable)
    pending += len(unavailable)
    counts["body", "FAILED"] += len(unavailable)
    notes = (notes[0] + len(unavailable), notes[1], notes[2])
    return dict(info=info, notes=tuple(notes), counts=counts, errors=errors,
                partial=partial, pending=pending)


def completion(db, run, *, selected=None, exclusions=None, invalid=(), stopped=False,
               limited=0, images=True, videos=True):
    """核对本次明确选中的 ID。主页扫描不完整时，未知的笔记不推算为零。"""
    data = summary(db, run)
    info = data["info"]
    scans = db.execute("SELECT * FROM scan_results WHERE run_id=?", (run,)).fetchall()
    processed = {row[0] for row in db.execute(
        "SELECT note_id FROM run_notes WHERE run_id=?", (run,))}
    errors = list(data["errors"])
    failed_ids = {row[0] for row in errors}
    exclusions = exclusions or {}
    unseen = set(selected or ()) - processed - failed_ids - set(exclusions)
    for key in sorted(unseen):
        errors.append((key, "note", 0, "未执行或未写入结果"))
    reasons = []
    if stopped:
        reasons.append("运行中断")
    if len(scans) < info["targets"] or any(
        s["state"] != "end" and not (info["mode"] == "incremental" and s["state"] == "frontier")
        for s in scans
    ):
        reasons.append("主页未确认扫完，可能还有未发现的笔记")
    if invalid:
        reasons.append("无效输入行 " + "、".join(map(str, invalid)))
    # 同一轮内即使只有正文成功，未记录的媒体也不能视为已采全。
    unchecked = 0
    if selected is not None:
        for key in processed - failed_ids:
            rows = latest(db, key)
            for kind, enabled in (("body", True), ("image", images), ("video", videos)):
                if not enabled:
                    continue
                current = [row for (k, _), row in rows.items() if k == kind]
                if not current:
                    unchecked += 1
                for row in current:
                    if row["status"] in ("FAILED", "MANUAL_REVIEW", "PENDING", "PARTIAL"):
                        errors.append((key, kind, row["slot"], row["error_message"] or "未完成"))
                    elif row["status"] == "SKIPPED":
                        unchecked += 1
    pending = len({row[0] for row in errors})
    limited_scope = info["mode"] != "full" or limited or exclusions or not images or not videos or unchecked
    if reasons:
        label = "未完成"
    elif pending:
        label = "有漏采"
    elif limited_scope:
        label = "本次范围处理结束（不代表全量采齐）"
    elif not processed:
        label = "本次范围无笔记"
    else:
        label = "本次可见范围已采齐" if info["entry"] == "account" else "本次有效链接已采齐"
    total, added, skipped = data["notes"]
    headline = f"{label}，已处理 {total} 篇，新增 {added} 篇，已有正文 {skipped} 篇，待核查 {pending} 篇"
    if reasons:
        headline += "。" + "；".join(reasons)
    data.update(headline=headline, pending=pending, errors=errors, scans=scans,
                incomplete=bool(pending or reasons), exclusions=exclusions,
                limited=limited, unchecked=unchecked, images=images, videos=videos)
    return data


def report(db, paths, run, *, result=None):
    data = result if result is not None else completion(db, run)
    info = data["info"]
    total, added, skipped = data["notes"]
    lines = ["# 采集报告", "", "**" + data["headline"] + "**", "",
             f"- 启动时间 {info['started']}",
             f"- 入口 {info['entry']}，模式 {info['mode']}，目标账号 {info['targets']}",
             f"- 图片{'开启' if data['images'] else '关闭'}，视频{'开启' if data['videos'] else '关闭'}，数量上限排除 {data['limited']} 篇",
             f"- 未核实或主动跳过的任务 {data['unchecked']} 项",
             f"- 部分成功 {data['partial']} 篇，待补采或人工处理 {data['pending']} 篇",
             "", "按本次运行中每个任务的最后状态统计，图片按文件计。", "",
             "| 类型 | 成功 | 失败 | 部分完成 | 人工处理 | 主动跳过 | 无媒体 | 待处理 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for kind, title in [("body", "正文"), ("image", "图片"), ("video", "视频")]:
        values = [str(data["counts"][kind, s]) for s in
                  ("SUCCESS", "FAILED", "PARTIAL", "MANUAL_REVIEW", "SKIPPED", "NO_MEDIA", "PENDING")]
        lines.append("| " + title + " | " + " | ".join(values) + " |")
    scans = data["scans"]
    if scans:
        lines.extend(["", "## 主页扫描", ""])
        labels = {"end": "可见末页", "frontier": "增量边界", "scanning": "扫描中"}
        for s in scans:
            lines.append(f"- {s['account_id']} · {labels.get(s['state'], '不完整')} · "
                         f"加载 {s['pages']} 批，去重后 {s['total']} 篇，日期范围内 {s['selected']} 篇")
    lines.extend(["", "## 失败与待处理清单", ""])
    names = {"body": "正文", "image": "图片", "video": "视频", "note": "笔记"}
    for key, kind, slot, error in data["errors"]:
        part = names[kind] + (f" 第 {slot} 张" if kind == "image" and slot else "")
        lines.append(f"- [{key}](https://www.xiaohongshu.com/explore/{key}) · {part} · {error}")
    if not data["errors"]:
        lines.append("没有已知失败项。扫描状态和采集范围见上方。")
    if data["exclusions"]:
        lines.extend(["", "## 未纳入本次采集", ""])
        lines.extend(f"- {key} · {why}" for key, why in data["exclusions"].items())
    filename = datetime.now().strftime("report_%Y%m%d_%H%M%S_") + uuid4().hex[:12] + ".md"
    path = paths.reports / filename
    atomic_write(path, ("\n".join(lines) + "\n").encode("utf-8"))
    return path
