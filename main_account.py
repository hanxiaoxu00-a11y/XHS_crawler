"""按账号 ID 或公开主页发现并归档笔记。"""
from pathlib import Path
import json

from xhs_crawler.accounts import Account, scan_accounts
from xhs_crawler.archive import author_folder
from xhs_crawler.config import Paths, ROOT
from xhs_crawler.runner import execute, options


def main():
    parser = options(__doc__)
    parser.add_argument("--account", action="append", help="账号 ID 或完整主页链接，可重复传入")
    parser.add_argument("--config", type=Path, default=ROOT / "config/accounts.json")
    parser.add_argument("--start")
    parser.add_argument("--end")
    parser.add_argument("--concurrency", type=int, choices=(1, 2, 3), default=3)
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("数量必须为正整数")
    try:
        items = ([{"user_id": s} for s in args.account] if args.account else
                 json.loads(args.config.read_text(encoding="utf-8-sig"))["accounts"])
        accounts = [Account.parse(item.get("profile_url") or item["user_id"],
                                  args.start or item.get("start"), args.end or item.get("end"))
                    for item in items]
        if not accounts or len({a.key for a in accounts}) != len(accounts):
            parser.error("账号为空或重复")
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        parser.error("请检查账号、配置文件及日期格式 YYYY-MM-DD")
    if args.check_input:
        print("有效账号", len(accounts))
        return 0

    def batches(ctx, conn, run, log):
        for scan in scan_accounts(ctx, conn, run, accounts, args.mode, args.concurrency, log):
            account = scan.account
            if scan.nickname:
                author_folder(conn, Paths().archive, account.key, scan.nickname)
            print("主页状态", scan.state, "发现", len(scan.seen), "置顶", len(scan.pinned),
                  "范围内", len(scan.links), flush=True)
            yield account.key, scan.links, (account.start.isoformat(), account.end.isoformat())

    return execute(args, "account", len(accounts), batches)


if __name__ == "__main__":
    raise SystemExit(main())
