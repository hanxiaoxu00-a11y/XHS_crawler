"""SQLite 任务历史。每次运行独立记账，当前状态取每个任务的最后一条记录。"""
import sqlite3
import re
from datetime import datetime, timezone
from uuid import uuid4

from .config import Paths


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", value):
        raise ValueError("无效 ID")
    return value


def connect(paths=Paths()):
    paths.prepare()
    db = sqlite3.connect(paths.database, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        db.executescript("""
        BEGIN;
        CREATE TABLE IF NOT EXISTS accounts(
            id TEXT PRIMARY KEY, nickname TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS author_dirs(
            account_id TEXT PRIMARY KEY REFERENCES accounts, folder TEXT UNIQUE COLLATE NOCASE NOT NULL);
        CREATE TABLE IF NOT EXISTS inventory(
            account_id TEXT REFERENCES accounts, note_id TEXT NOT NULL,
            published TEXT NOT NULL, PRIMARY KEY(account_id,note_id));
        CREATE TABLE IF NOT EXISTS scan_results(
            run_id TEXT NOT NULL, account_id TEXT NOT NULL, pages INTEGER NOT NULL,
            total INTEGER NOT NULL, selected INTEGER NOT NULL, state TEXT NOT NULL,
            PRIMARY KEY(run_id,account_id));
        CREATE TABLE IF NOT EXISTS notes(
            id TEXT PRIMARY KEY, author TEXT NOT NULL REFERENCES accounts,
            title TEXT NOT NULL, published TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS note_sources(
            note_id TEXT REFERENCES notes, source TEXT CHECK(source IN ('link','account')),
            PRIMARY KEY(note_id, source));
        CREATE TABLE IF NOT EXISTS scan_records(
            account_id TEXT REFERENCES accounts, scope TEXT NOT NULL, cursor TEXT,
            complete INTEGER NOT NULL CHECK(complete IN (0,1)), updated TEXT NOT NULL,
            PRIMARY KEY(account_id,scope));
        CREATE TABLE IF NOT EXISTS runs(
            id TEXT PRIMARY KEY, entry TEXT NOT NULL CHECK(entry IN ('link','account')),
            mode TEXT NOT NULL CHECK(mode IN ('full','incremental','retry')),
            targets INTEGER NOT NULL CHECK(targets>=0), started TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS run_notes(
            run_id TEXT REFERENCES runs, note_id TEXT REFERENCES notes,
            is_new INTEGER NOT NULL, existing_body INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY(run_id,note_id));
        CREATE TABLE IF NOT EXISTS link_errors(
            run_id TEXT REFERENCES runs, note_id TEXT NOT NULL, reason TEXT NOT NULL,
            PRIMARY KEY(run_id,note_id));
        CREATE TABLE IF NOT EXISTS task_records(
            seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, note_id TEXT NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('body','image','video')),
            slot INTEGER NOT NULL CHECK(slot>=0 AND (kind='image' OR slot=0)),
            status TEXT NOT NULL CHECK(status IN
              ('PENDING','SUCCESS','FAILED','SKIPPED','NO_MEDIA','PARTIAL','MANUAL_REVIEW')),
            error_type TEXT, error_message TEXT, retry_count INTEGER NOT NULL CHECK(retry_count>=0),
            last_attempt TEXT NOT NULL, next_retry TEXT, path TEXT, digest TEXT,
            FOREIGN KEY(run_id,note_id) REFERENCES run_notes);
        CREATE INDEX IF NOT EXISTS task_current ON task_records(note_id,kind,slot,seq);
        CREATE INDEX IF NOT EXISTS task_run ON task_records(run_id,note_id,kind,slot,seq);
        COMMIT;
        """)
    except Exception:
        db.close()
        raise
    return db


def begin_run(db, entry, mode, targets=0):
    key = uuid4().hex
    with db:
        db.execute("INSERT INTO runs VALUES(?,?,?,?,?)", (key, entry, mode, targets, now()))
    return key


def _author(db, account, nickname):
    db.execute("""INSERT INTO accounts VALUES(?,?) ON CONFLICT(id) DO UPDATE
                  SET nickname=excluded.nickname""", (identifier(account), nickname))


def checkpoint(db, account, nickname, scope, cursor, *, complete=False):
    """scope 区分日期范围和模式，仅在本页处理成功后保存。"""
    with db:
        _author(db, account, nickname)
        db.execute("""INSERT INTO scan_records VALUES(?,?,?,?,?)
                      ON CONFLICT(account_id,scope) DO UPDATE SET
                      cursor=excluded.cursor, complete=excluded.complete, updated=excluded.updated""",
                   (account, scope, cursor, complete, now()))


def discover(db, run, note, *, existing_body=False):
    key = identifier(note["id"])
    with db:
        _author(db, note["author_id"], note["author"])
        created = db.execute("""INSERT INTO notes VALUES(?,?,?,?)
                                ON CONFLICT(id) DO NOTHING""",
                             (key, note["author_id"], note["title"], note["published"])).rowcount
        if db.execute("SELECT author FROM notes WHERE id=?", (key,)).fetchone()[0] != note["author_id"]:
            raise ValueError("同一笔记的作者不一致")
        db.execute("""INSERT OR IGNORE INTO note_sources
                      SELECT ?,entry FROM runs WHERE id=?""", (key, run))
        db.execute("INSERT OR IGNORE INTO run_notes VALUES(?,?,?,?)",
                   (run, key, created, int(existing_body)))
    return bool(created)


ERRORS = {"network": "请求失败", "parse": "解析失败", "access": "访问受限",
          "missing": "文件缺失", "invalid": "文件校验失败", "write": "写入失败",
          "database": "数据库异常", "other": "其他异常"}


def unavailable(db, run, note_id, error):
    """解析前失败时没有作者信息，单独留存，避免伪造作者。"""
    with db:
        db.execute("INSERT INTO link_errors VALUES(?,?,?)", (run, identifier(note_id), ERRORS[error]))


def record(db, run, note_id, kind, status, *, slot=0, error=None, retries=0,
           next_retry=None, artifact=None):
    """单图按序号区分。仅存储约定的错误分类，不落库原始请求或异常文本。"""
    if (status == "SUCCESS") != (artifact is not None):
        raise ValueError("仅成功任务应绑定文件")
    if status in ("FAILED", "PARTIAL", "MANUAL_REVIEW") and error not in ERRORS:
        raise ValueError("需要有效的失败原因")
    path, digest = artifact if artifact is not None else (None, None)
    with db:
        db.execute("""INSERT INTO task_records
          (run_id,note_id,kind,slot,status,error_type,error_message,retry_count,
           last_attempt,next_retry,path,digest) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (run, note_id, kind, slot, status, error, ERRORS[error] if error else None,
                    retries, now(), next_retry, path, digest))


def tasks(db, run=None):
    """不指定运行时跨批次取最新记录，指定运行时只返回该批次的最终结果。"""
    where = "" if run is None else "WHERE run_id=?"
    return db.execute(f"""SELECT * FROM task_records WHERE seq IN (
        SELECT max(seq) FROM task_records {where} GROUP BY note_id,kind,slot)
        ORDER BY note_id,kind,slot""", () if run is None else (run,)).fetchall()


def latest(conn, key):
    rows = conn.execute("""SELECT * FROM task_records WHERE seq IN
        (SELECT max(seq) FROM task_records WHERE note_id=? GROUP BY kind,slot)""", (key,))
    return {(r["kind"], r["slot"]): r for r in rows}


def skip_existing(conn, run, key):
    with conn:
        conn.execute("""INSERT OR IGNORE INTO note_sources
                     SELECT ?,entry FROM runs WHERE id=?""", (key, run))
        conn.execute("INSERT OR IGNORE INTO run_notes VALUES(?,?,0,1)", (run, key))
