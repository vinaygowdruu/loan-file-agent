"""SQLite storage: uploaded PDFs, the list of files and an audit log that shows tampering."""

import hashlib
import json
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class Store:
    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(folder / "loan-files.db", check_same_thread=False)
        self.lock = threading.RLock()
        with self.lock, self.db:
            self.db.executescript("""
                create table if not exists files(id text primary key, created text not null, label text not null);
                create table if not exists pdfs(file_id text, position int, name text, data blob, primary key(file_id, position));
                create table if not exists audit(n integer primary key, file_id text, at text, who text, action text, detail text, hash text);
                create trigger if not exists audit_no_update before update on audit begin select raise(abort, 'audit is append-only'); end;
                create trigger if not exists audit_no_delete before delete on audit begin select raise(abort, 'audit is append-only'); end;
            """)

    def add_file(self, file_id: str, label: str, pdfs: list[tuple[str, bytes]]) -> None:
        with self.lock, self.db:
            self.db.execute("insert into files values(?,?,?)", (file_id, _now(), label))
            self.db.executemany(
                "insert into pdfs values(?,?,?,?)", [(file_id, i, n, d) for i, (n, d) in enumerate(pdfs)]
            )

    def files(self) -> list[dict[str, str]]:
        with self.lock:
            return [
                dict(zip(("id", "created", "label"), r, strict=True))
                for r in self.db.execute("select id, created, label from files order by rowid desc")
            ]

    def pdfs(self, file_id: str) -> list[tuple[str, bytes]]:
        with self.lock:
            return list(self.db.execute("select name, data from pdfs where file_id=? order by position", (file_id,)))

    def log(self, file_id: str, who: str, action: str, detail: dict[str, Any]) -> None:
        with self.lock, self.db:
            last = self.db.execute("select hash from audit order by n desc limit 1").fetchone()
            row = (file_id, _now(), who, action, json.dumps(detail, sort_keys=True, default=str))
            self.db.execute(
                "insert into audit(file_id, at, who, action, detail, hash) values(?,?,?,?,?,?)",
                (*row, _hash(last[0] if last else "", row)),
            )

    def audit(self, file_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self.db.execute(
                "select at, who, action, detail from audit where file_id=? order by n", (file_id,)
            ).fetchall()
        return [{"at": a, "who": w, "action": x, "detail": json.loads(d)} for a, w, x, d in rows]

    def audit_ok(self) -> bool:
        last = ""
        with self.lock:
            rows = self.db.execute("select file_id, at, who, action, detail, hash from audit order by n").fetchall()
        for *row, stored in rows:
            if _hash(last, tuple(row)) != stored:
                return False
            last = stored
        return True


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _hash(before: str, row: tuple[Any, ...]) -> str:
    return hashlib.sha256((before + "\x1f".join(map(str, row))).encode()).hexdigest()
