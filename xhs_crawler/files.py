"""在归档根目录内发布完整文件，校验时不改变原有文件。"""
import hashlib
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
import os

from .database import identifier, tasks


def safe_name(name, limit=80):
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name)[:limit].strip(" .")
    if not text or re.fullmatch(r"CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]", text.split(".")[0], re.I):
        text = "_" + text
    return text


def target(root, relative):
    rel = Path(relative)
    if rel.anchor or ".." in rel.parts or not rel.parts or any(
        safe_name(part, 255) != part for part in rel.parts
    ):
        raise ValueError("路径不安全")
    path = root / rel
    if not path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("文件不在归档目录内")
    return path


def atomic_write(path, data):
    """在同一目录写完临时文件后用硬链接发布，已有文件永不替换。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False)
    try:
        with tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.link(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def _mp4(data):
    start = 0
    found = set()
    while start + 8 <= len(data):
        size = int.from_bytes(data[start:start+4], "big")
        kind = data[start+4:start+8]
        header = 8
        if size == 1:
            header = 16
            size = int.from_bytes(data[start+8:start+16], "big")
        elif size == 0:
            size = len(data) - start
        if size < header or size > len(data) - start:
            return False
        if size > header:
            found.add(kind)
        start += size
    return start == len(data) and {b"ftyp", b"moov", b"mdat"} <= found


def validate(path, data, note_id, kind):
    """基础结构检查。后续按保存时的摘要验证，不能替代播放或图像解码。"""
    identifier(note_id)
    ext = path.suffix.lower()
    if kind == "body" and ext == ".md":
        head, sep, body = data.decode("utf-8-sig").replace("\r\n", "\n").partition("\n## 正文\n")
        if (sep and head.startswith("# ") and body.strip() and re.search(
                rf"(?m)^- 笔记\s*ID[：:]\s*{re.escape(note_id)}[ \t]*\r?$", head)):
            return
    elif kind == "video" and re.fullmatch(re.escape(note_id) + r"(?:_recovered_[a-f0-9]{8})?\.mp4", path.name) and _mp4(data):
        return
    elif kind == "image" and re.fullmatch(re.escape(note_id) + r"_\d+(?:_recovered_[a-f0-9]{8})?", path.stem):
        if len(data) >= 24 and (
            (ext in (".jpg", ".jpeg") and data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"))
            or (ext == ".png" and data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB\x60\x82"))
            or (ext == ".webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
                and data[12:16] in (b"VP8 ", b"VP8L", b"VP8X")
                and 0 < int.from_bytes(data[16:20], "little") <= len(data)-20
                and int.from_bytes(data[4:8], "little") + 8 == len(data))
            or (ext == ".avif" and data[4:12] == b"ftypavif" and b"mdat" in data)
        ):
            return
    raise ValueError("笔记 ID、文件格式或内容校验失败")


def store(root, relative, data, note_id, kind):
    path = target(root, relative)
    validate(path, data, note_id, kind)
    try:
        atomic_write(path, data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise
    return path.relative_to(root).as_posix(), hashlib.sha256(data).hexdigest()


def audit(db, root):
    """返回异常清单，交给调用者处理，禁止直接删除或覆盖。"""
    known = set()
    issues = []
    for row in tasks(db):
        if row["status"] != "SUCCESS":
            continue
        name = row["path"]
        try:
            path = target(root, name)
            known.add(path)
            data = path.read_bytes()
            validate(path, data, row["note_id"], row["kind"])
            if hashlib.sha256(data).hexdigest() != row["digest"]:
                raise ValueError("内容变更")
        except FileNotFoundError:
            issues.append((name, "missing"))
        except (OSError, ValueError):
            issues.append((name, "invalid"))
    for path in root.rglob("*"):
        if path.is_file() and path not in known and path.suffix.lower() in {
            ".md", ".jpg", ".jpeg", ".png", ".webp", ".avif", ".mp4"
        }:
            issues.append((path.relative_to(root).as_posix(), "untracked"))
    return issues
