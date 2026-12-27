"""按链接采集笔记并在本地归档。"""
import argparse
from contextlib import closing
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

from xhs_crawler import database as db
from xhs_crawler.browser import AccessStopped
from xhs_crawler.config import Paths, ROOT
from xhs_crawler.links import collect, read_links
from xhs_crawler.reporting import logging_to, report, summary


def choose(option, prompt):
    while option not in ("y", "n"):
        option = input(prompt + " (Y/N) ").strip().lower()
    return option == "y"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=ROOT / "urls.txt")
    parser.add_argument("--limit", type=int, help="仅执行前 N 个不同的有效链接")
    parser.add_argument("--images", choices=("y", "n"))
    parser.add_argument("--videos", choices=("y", "n"))
    parser.add_argument("--check-input", action="store_true", help="仅检查输入，不联网")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("数量必须为正整数")
    links, invalid, duplicate = read_links(args.file)
    print(f"有效 {len(links)}，无效行 {invalid}，重复行 {duplicate}", flush=True)
    if not links or args.check_input:
        return int(bool(invalid))
    selected = dict(list(links.items())[:args.limit])
    images = choose(args.images, "下载图片？")
    videos = choose(args.videos, "下载视频？")
    paths = Paths()
    with closing(db.connect(paths)) as conn, logging_to(paths) as log:
        run = db.begin_run(conn, "link", "full")
        log.info("link full 批次 %s 选中 %d，无效行 %s，重复行 %s", run, len(selected), invalid, duplicate)
        stopped = False
        try:
            with sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(paths.browser, channel="chrome", headless=False)
                try:
                    collect(ctx, conn, run, paths.archive, selected, images, videos, log)
                finally:
                    ctx.close()
        except (AccessStopped, Error) as exc:
            stopped = True
            log.error("已暂停，请检查访问权限或浏览器状态 %s", type(exc).__name__)
        finally:
            outcome = summary(conn, run)
            print("报告", report(conn, paths, run))
            print("已处理", outcome["notes"][0], "待补采", outcome["pending"])
        return int(stopped or bool(invalid) or bool(outcome["pending"]))


if __name__ == "__main__":
    raise SystemExit(main())
