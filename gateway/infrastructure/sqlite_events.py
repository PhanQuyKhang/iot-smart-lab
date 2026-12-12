"""SQLite event journal and bounded JPEG snapshots; no continuous video storage."""
import json
from pathlib import Path
import sqlite3
import threading
import time
import uuid


class EventStore:
    def __init__(self, directory, max_events=10000, retention_days=30):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, exist_ok=True)
        self.snapshots = self.directory / "snapshots"
        self.snapshots.mkdir(exist_ok=True)
        self.lock = threading.RLock()
        self.max_events, self.retention_days = max_events, retention_days
        self.db = sqlite3.connect(self.directory / "events.db", check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, time REAL NOT NULL, type TEXT NOT NULL,
            status TEXT NOT NULL, snapshot TEXT, metadata TEXT NOT NULL)""")
        self.db.execute("CREATE INDEX IF NOT EXISTS events_time ON events(time)")
        self.db.commit()
        self.prune()

    def add(self, kind, metadata, jpeg=None, status="recorded"):
        with self.lock:
            name = None
            if jpeg:
                name = uuid.uuid4().hex + ".jpg"
                temporary = self.snapshots / (name + ".tmp")
                temporary.write_bytes(jpeg)
                temporary.replace(self.snapshots / name)
            try:
                with self.db:
                    cursor = self.db.execute(
                        "INSERT INTO events(time,type,status,snapshot,metadata) VALUES(?,?,?,?,?)",
                        (time.time(), kind, status, name, json.dumps(metadata, allow_nan=False)))
            except Exception:
                if name:
                    (self.snapshots / name).unlink(missing_ok=True)
                raise
            if cursor.lastrowid % 100 == 0:
                self.prune()
            return cursor.lastrowid

    @staticmethod
    def _filter(kind, after, before):
        conditions, args = [], []
        for column, op, value in (("type", "=", kind), ("time", ">=", after), ("time", "<=", before)):
            if value is not None:
                conditions.append(f"{column} {op} ?")
                args.append(value)
        return (" WHERE " + " AND ".join(conditions) if conditions else ""), args

    def count(self, kind=None, after=None, before=None):
        where, args = self._filter(kind, after, before)
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM events" + where, args).fetchone()[0]

    def list(self, kind=None, after=None, before=None, limit=50, offset=0):
        where, args = self._filter(kind, after, before)
        with self.lock:
            rows = self.db.execute("SELECT * FROM events" + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
                                   (*args, min(max(limit, 1), 200), max(0, offset))).fetchall()
        return [dict(id=r[0], time=r[1], type=r[2], status=r[3], snapshot=r[4],
                     metadata=json.loads(r[5])) for r in rows]

    def prune(self):
        with self.lock:
            cutoff = time.time() - self.retention_days * 86400
            with self.db:
                self.db.execute("DELETE FROM events WHERE time < ? OR id NOT IN "
                                "(SELECT id FROM events ORDER BY id DESC LIMIT ?)", (cutoff, self.max_events))
            used = {r[0] for r in self.db.execute("SELECT snapshot FROM events WHERE snapshot IS NOT NULL")}
            for path in self.snapshots.iterdir():
                if path.name not in used and path.is_file():
                    path.unlink()

    def snapshot(self, name):
        if len(name) != 36 or not name.endswith(".jpg") or any(c not in "0123456789abcdef" for c in name[:-4]):
            return None
        path = self.snapshots / name
        return path if path.is_file() else None

    def close(self):
        with self.lock:
            self.db.close()
