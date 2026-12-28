"""在可见作品列表正常翻页；只持久化作品 ID 和时间，不保存分享参数。"""
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit, urlencode
import re

from playwright.sync_api import Error
from . import database as db
from .browser import AccessStopped, _login_visible


@dataclass(frozen=True)
class Account:
    key: str
    url: str
    start: date = date.min
    end: date = date.max

    @classmethod
    def parse(cls, value, start=None, end=None):
        value = value.strip().replace(r"\&", "&")
        if "://" in value:
            u = urlsplit(value)
            if u.scheme != "https" or u.netloc != "www.xiaohongshu.com":
                raise ValueError("需要小红书 HTTPS 主页链接")
            m = re.fullmatch(r"/user/profile/([A-Za-z0-9_-]+)/?", u.path)
            if not m:
                raise ValueError("不是用户主页")
            key = m[1]
        else:
            key = db.identifier(value)
            value = f"https://www.xiaohongshu.com/user/profile/{key}"
        a = date.fromisoformat(start) if start else date.min
        b = date.fromisoformat(end) if end else date.max
        if b < a:
            raise ValueError("日期顺序有误")
        return cls(db.identifier(key), value, a, b)


SNAPSHOT = """() => {
 const u=window.__INITIAL_STATE__?.user;
 const list=u?.notes?._rawValue?.[0], query=u?.noteQueries?._rawValue?.[0];
 if(!list || typeof query?.hasMore !== 'boolean')return null;
 const pinned=[...document.querySelectorAll('section.note-item')]
   .filter(n=>n.querySelector('.top-tag-area') && n.innerText.includes('置顶'))
   .map(n=>n.querySelector('a[href]')?.pathname.split('/').pop());
 return {name:u.userPageData?._rawValue?.basicInfo?.nickname,
         more:query.hasMore, pinned, items:list.map(n=>[n.id,n.noteCard?.time,
           n.noteCard?.user?.userId,n.xsecToken||n.noteCard?.xsecToken])};
}"""


class Scan:
    def __init__(self, account, page, conn, run, mode):
        self.account, self.page, self.conn, self.run = account, page, conn, run
        self.mode = mode
        self.known = {r[0] for r in conn.execute("SELECT note_id FROM inventory WHERE account_id=?",
                                                  (account.key,))}
        self.seen, self.links, self.pinned = set(), {}, set()
        self.pages = self.stalled = 0
        self.state = "scanning"
        self.scope = f"{mode}/{account.start}/{account.end}"
        self.nickname = None

    def save(self, state):
        self.state = state
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO scan_results VALUES(?,?,?,?,?,?)",
                              (self.run, self.account.key, self.pages, len(self.seen),
                               len(self.links), state))
        if self.nickname:
            db.checkpoint(self.conn, self.account.key, self.nickname, self.scope,
                          str(len(self.seen)), complete=state in ("end", "frontier"))

    def accept(self, snap):
        a = self.account
        if not snap or not snap.get("name") or not snap["items"]:
            return False
        self.nickname = snap["name"]
        self.pinned.update(snap["pinned"])
        before = len(self.seen)
        additions = []
        for key, stamp, author, token in snap["items"]:
            if key in self.seen:
                continue
            if not key or author != a.key or not isinstance(stamp, (int, float)) or stamp < 10**12:
                raise ValueError("主页字段缺失或作者不一致")
            db.identifier(key)
            day = datetime.fromtimestamp(stamp/1000, timezone(timedelta(hours=8))).date()
            additions.append((a.key, key, day.isoformat()))
            self.seen.add(key)
            if a.start <= day <= a.end:
                address = f"https://www.xiaohongshu.com/user/profile/{a.key}/{key}"
                if token:
                    address += "?" + urlencode({"xsec_token": token, "xsec_source": "pc_user"})
                self.links[key] = address
        if len(self.seen) == before:
            if not snap["more"] and self.pages:
                self.save("end")
                return True
            return False
        self.pages += 1
        db.checkpoint(self.conn, a.key, self.nickname, self.scope, str(len(self.seen)))
        with self.conn:
            self.conn.executemany("INSERT OR IGNORE INTO inventory VALUES(?,?,?)", additions)
        state = "scanning"
        if not snap["more"]:
            state = "end"
        elif self.mode == "incremental":
            # 首次增量只取最新一屏。后续遇到已归档的连续旧作品即停止，置顶不参与。
            tail = [key for _, key, _ in additions if key not in self.pinned][-5:]
            if not self.known or (len(tail) == 5 and all(k in self.known for k in tail)):
                state = "frontier"
        self.save(state)
        return True

    def step(self):
        if _login_visible(self.page):
            raise AccessStopped("账号需要登录，请在专用 Chrome 完成登录后恢复")
        if urlsplit(self.page.url).path.rstrip("/").split("/")[-1] != self.account.key:
            raise ValueError("主页跳转异常")
        snap = self.page.evaluate(SNAPSHOT)
        self.stalled = 0 if self.accept(snap) else self.stalled + 1
        if self.state == "scanning":
            if self.stalled >= 3:
                self.save("incomplete")
            else:
                self.page.mouse.wheel(0, 18000)


def scan_accounts(browser, conn, run, accounts, mode, concurrency, log):
    """多标签页并发加载，每个账号按页推进，数据库在同一个线程内提交。"""
    for start in range(0, len(accounts), concurrency):
        scans = []
        try:
            for account in accounts[start:start+concurrency]:
                scan = Scan(account, browser.context.new_page(), conn, run, mode)
                scans.append(scan)
                scan.save("scanning")
                try:
                    response = scan.page.goto(account.url, wait_until="commit", timeout=45000)
                    if response and response.status in (401, 403, 429):
                        raise AccessStopped("主页访问受限")
                    if response and response.status >= 400:
                        scan.save("incomplete")
                except Error:
                    scan.save("incomplete")
            while any(s.state == "scanning" for s in scans):
                browser.context.pages[0].wait_for_timeout(3000)
                for scan in scans:
                    if scan.state != "scanning":
                        continue
                    try:
                        scan.step()
                    except (Error, KeyError, ValueError, TypeError, OverflowError) as exc:
                        log.warning("主页加载异常 %s", type(exc).__name__)
                        scan.save("incomplete")
                    log.info("账号 %s 发现 %d 篇，状态 %s", scan.account.key, len(scan.seen), scan.state)
        finally:
            for scan in scans:
                if scan.state == "scanning":
                    scan.save("incomplete")
                if not scan.page.is_closed():
                    scan.page.close()
        yield from scans
