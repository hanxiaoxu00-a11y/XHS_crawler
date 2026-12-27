"""离线环境检查。无需登录，不访问采集数据。"""
import argparse
import sqlite3
import sys
from contextlib import closing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="检查依赖与 SQLite")
    parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("请使用 Python 3.10 或更高版本")
    import curl_cffi
    from playwright.sync_api import sync_playwright

    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE probe (n INTEGER)")
        db.execute("INSERT INTO probe VALUES (1)")
        if db.execute("SELECT n FROM probe").fetchone() != (1,):
            raise RuntimeError("SQLite 读写失败")
    with sync_playwright() as pw:
        if pw.chromium.name != "chromium":
            raise RuntimeError("浏览器驱动不可用")
    print(f"OK: Python {sys.version.split()[0]}, SQLite {sqlite3.sqlite_version}, "
          f"curl_cffi {curl_cffi.__version__}, Playwright")


if __name__ == "__main__":
    main()
