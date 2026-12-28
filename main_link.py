"""按链接采集笔记并在本地归档。"""
from pathlib import Path

from xhs_crawler.config import ROOT
from xhs_crawler.links import read_links
from xhs_crawler.runner import execute, options


def main():
    parser = options(__doc__)
    parser.add_argument("--file", type=Path, default=ROOT / "urls.txt")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("数量必须为正整数")
    links, invalid, duplicate = read_links(args.file)
    print(f"有效 {len(links)}，无效行 {invalid}，重复行 {duplicate}", flush=True)
    if not links or args.check_input:
        return int(bool(invalid))

    def batches(ctx, conn, run, log):
        log.info("无效行 %s，重复行 %s", invalid, duplicate)
        yield None, links, None

    return execute(args, "link", 0, batches, invalid=invalid)


if __name__ == "__main__":
    raise SystemExit(main())
