"""本地完成状态、跨入口互斥及作者目录映射。"""
from contextlib import contextmanager
import hashlib
import os
from pathlib import Path
import re
from . import database as db
from .files import target, safe_name, validate


@contextmanager
def exclusive(paths):
    """进程退出时由操作系统自动释放，避免两个入口共用 Chrome 或覆盖文件。"""
    paths.data.mkdir(parents=True, exist_ok=True)
    with (paths.data / ".collector.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("已有采集进程或数据目录不可用") from exc
        yield


def author_folder(conn, root, account, nickname):
    db.identifier(account)
    original = conn.execute("SELECT folder FROM author_dirs WHERE account_id=?", (account,)).fetchone()
    if not original:
        row = conn.execute("""SELECT path FROM task_records t JOIN notes n ON t.note_id=n.id
                              WHERE n.author=? AND path IS NOT NULL ORDER BY seq DESC LIMIT 1""",
                           (account,)).fetchone()
        old = Path(row[0]).parts[0] if row else None
    else:
        old = original[0]
    name = safe_name(nickname, 48)
    for candidate in (name, f"{name}_{account}"):
        occupied = conn.execute("""SELECT 1 FROM author_dirs WHERE folder=? COLLATE NOCASE
                                   AND account_id<>?""", (candidate, account)).fetchone()
        if not occupied and (candidate == old or not target(root, candidate).exists()):
            name = candidate
            break
    else:
        raise FileExistsError("作者目录冲突")
    source = target(root, old) if old else None
    dest = target(root, name)
    moved = False
    try:
        with conn:
            conn.execute("""INSERT INTO author_dirs VALUES(?,?) ON CONFLICT(account_id)
                            DO UPDATE SET folder=excluded.folder""", (account, name))
            if old and old != name:
                if not source.is_dir() or dest.exists():
                    raise FileExistsError("作者目录迁移失败")
                source.rename(dest)
                moved = True
                conn.execute("""UPDATE task_records SET path=? || substr(path,?)
                                WHERE substr(path,1,?)=? AND note_id IN
                                (SELECT id FROM notes WHERE author=?)""",
                             (name, len(old)+1, len(old)+1, old+"/", account))
            conn.execute("UPDATE accounts SET nickname=? WHERE id=?", (nickname, account))
    except BaseException:
        if moved and not source.exists():
            dest.rename(source)
        raise
    return Path(name)


def valid(root, row):
    if not row or row["status"] != "SUCCESS":
        return False
    try:
        path = target(root, row["path"])
        data = path.read_bytes()
        validate(path, data, row["note_id"], row["kind"])
        return hashlib.sha256(data).hexdigest() == row["digest"]
    except (OSError, ValueError):
        return False


def local_docs(root):
    result = {}
    for path in root.glob("*/*/*.md"):
        try:
            path = target(root, path.relative_to(root))
            data = path.read_bytes()
            match = re.search(r"(?m)^- 笔记\s*ID[：:]\s*([A-Za-z0-9_-]+)[ \t]*\r?$",
                              data.decode("utf-8-sig").split("## 正文", 1)[0])
            if match:
                validate(path, data, match[1], "body")
                result[match[1]] = path
        except (ValueError, OSError):
            continue
    return result


def needs(row, root, retry=False):
    if not row:
        return True
    if row["status"] == "SUCCESS":
        return not valid(root, row)
    if row["status"] == "NO_MEDIA":
        return False
    if row["status"] in ("SKIPPED", "MANUAL_REVIEW"):
        return retry
    return True
