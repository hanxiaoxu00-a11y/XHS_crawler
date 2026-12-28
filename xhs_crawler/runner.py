"""两个命令行入口共用的任务生命周期。"""
import argparse
from contextlib import closing
import sqlite3

from playwright.sync_api import Error, sync_playwright

from . import database as db
from .archive import exclusive
from .browser import AccessStopped, BrowserSession
from .config import Paths
from .links import collect
from .reporting import completion, logging_to, report


def options(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--mode", choices=("full", "incremental", "retry"), default="full")
    p.add_argument("--limit", type=int, help="每个目标最多处理的笔记数")
    for item in ("images", "videos", "body"):
        p.add_argument("--" + item, choices=("y", "n"))
    p.add_argument("--retries", type=int, choices=range(4), default=3)
    p.add_argument("--headed", action="store_true")
    p.add_argument("--unattended", action="store_true", help="需要登录时暂停，不弹窗")
    p.add_argument("--check-input", action="store_true")
    return p


def choose(option, prompt):
    while option not in ("y", "n"):
        option = input(prompt + " (Y/N) ").strip().lower()
    return option == "y"


def execute(args, entry, targets, batches, *, invalid=()):
    paths = Paths()
    images = choose(args.images, "下载图片？")
    videos = choose(args.videos, "下载视频？")
    body = args.mode != "retry" or args.body != "n"
    with exclusive(paths), closing(db.connect(paths)) as conn, logging_to(paths) as log:
        run = db.begin_run(conn, entry, args.mode, targets)
        log.info("%s %s 批次 %s", entry, args.mode, run)
        stopped = True
        planned, exclusions, limited = set(), {}, 0
        try:
            with sync_playwright() as pw, BrowserSession(
                    pw, paths.browser, headed=args.headed, unattended=args.unattended) as ctx:
                for account, links, dates in batches(ctx, conn, run, log):
                    selected = dict(list(links.items())[:args.limit])
                    planned.update(selected)
                    limited += len(links) - len(selected)
                    collect(ctx, conn, run, paths.archive, selected, images, videos, log,
                            mode=args.mode, retries=args.retries, account=account, exclusions=exclusions,
                            body=body, dates=dates)
            stopped = False
        except (AccessStopped, Error, OSError, sqlite3.Error, KeyboardInterrupt) as exc:
            stopped = True
            log.error("已暂停 %s，保留已完成任务", type(exc).__name__)
        finally:
            outcome = completion(conn, run, selected=planned, exclusions=exclusions,
                                 invalid=invalid, stopped=stopped, limited=limited,
                                 images=images, videos=videos)
            path = report(conn, paths, run, result=outcome)
            for key, kind, slot, reason in outcome["errors"]:
                log.warning("待核查 %s %s #%d %s", key, kind, slot, reason)
            log.log(30 if outcome["incomplete"] else 20, "%s。报告 %s", outcome["headline"], path.name)
            print("报告", path, flush=True)
        return int(outcome["incomplete"])
