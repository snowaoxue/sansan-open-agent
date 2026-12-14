"""Local, single-host SQLite job ledger. This module never runs a job."""
import hashlib
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

MAX_BYTES = 1024 * 1024
APP_ID = 0x53414E53
SCHEMA = """CREATE TABLE jobs (
  id TEXT PRIMARY KEY NOT NULL,
  digest TEXT NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('ready','claimed','result','ack')),
  result BLOB,
  CHECK ((state IN ('ready','claimed') AND result IS NULL)
      OR (state IN ('result','ack') AND typeof(result) = 'blob'))
) STRICT"""


class LedgerError(RuntimeError):
    """A blocked operation; inspect storage before retrying work."""


class Conflict(LedgerError):
    """This identifier or transition conflicts with durable state."""


class MissingJob(LedgerError):
    """No known job; never treat an absent record as permission to run."""


def _validate(job_id, payload):
    if not isinstance(job_id, str) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", job_id):
        raise ValueError("job ID must use 1–80 ASCII letters, digits, dots, dashes or underscores")
    if not isinstance(payload, bytes) or len(payload) > MAX_BYTES:
        raise ValueError("expected bytes, at most 1 MiB")
    return hashlib.sha256(payload).hexdigest()


def _uri(path, mode):
    return Path(path).absolute().as_uri() + "?mode=" + mode


def initialize(path):
    """Explicitly create or verify a ledger in a trusted local directory."""
    try:
        with closing(sqlite3.connect(_uri(path, "rwc"), uri=True, timeout=2)) as cx:
            with _transaction(cx):
                ident = cx.execute("PRAGMA application_id").fetchone()[0]
                if ident == APP_ID:
                    _check(cx)
                    return
                populated = cx.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone()
                if ident != 0 or populated:
                    raise LedgerError("refusing to initialize an unrelated database")
                cx.execute(SCHEMA)
                cx.execute(f"PRAGMA application_id={APP_ID}")
                cx.execute("PRAGMA user_version=1")
    except sqlite3.Error as exc:
        raise LedgerError("cannot initialize ledger") from exc


@contextmanager
def _transaction(cx):
    cx.execute("BEGIN IMMEDIATE")
    try:
        yield
        cx.commit()
    except BaseException:
        cx.rollback()
        raise


def _check(cx):
    if (cx.execute("PRAGMA application_id").fetchone()[0],
        cx.execute("PRAGMA user_version").fetchone()[0]) != (APP_ID, 1):
        raise LedgerError("unknown database or unsupported schema; do not recreate")
    # A missing or damaged table is an error, not permission to re-run a job.
    cx.execute("SELECT id, digest, state, result FROM jobs LIMIT 0")


class Ledger:
    """Pass the same input bytes each time. Keep the database off synced folders.

    This interface is for cooperating trusted processes. It is not authentication
    or a process ownership system. One trusted coordinator handles result/ack.
    """

    def __init__(self, path):
        self.path = Path(path).absolute()

    @contextmanager
    def _write(self):
        try:
            with closing(sqlite3.connect(_uri(self.path, "rw"), uri=True, timeout=2)) as cx:
                with _transaction(cx):
                    _check(cx)
                    yield cx
        except sqlite3.Error as exc:
            raise LedgerError("ledger unavailable or corrupt; reconcile before retrying") from exc

    @staticmethod
    def _read(cx, job_id, digest):
        row = cx.execute("SELECT digest, state, result FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise MissingJob("unknown job")
        if row[0] != digest:
            raise Conflict("job ID already belongs to other input")
        state, result = row[1:]
        if not ((state in ("ready", "claimed") and result is None)
                or (state in ("result", "ack") and isinstance(result, bytes)
                    and len(result) <= MAX_BYTES)):
            raise LedgerError("invalid stored state or result; reconcile before retrying")
        return state, result

    def enqueue(self, job_id, payload):
        digest = _validate(job_id, payload)
        with self._write() as cx:
            cx.execute("INSERT INTO jobs VALUES (?,?,'ready',NULL) ON CONFLICT(id) DO NOTHING",
                       (job_id, digest))
            return self._read(cx, job_id, digest)[0]

    def claim(self, job_id, payload):
        digest = _validate(job_id, payload)
        with self._write() as cx:
            state, _ = self._read(cx, job_id, digest)
            if state != "ready":
                return False
            cx.execute("UPDATE jobs SET state='claimed' WHERE id=?", (job_id,))
            return True

    def record_result(self, job_id, payload, result):
        digest = _validate(job_id, payload)
        _validate(job_id, result)
        with self._write() as cx:
            state, old = self._read(cx, job_id, digest)
            if state in ("result", "ack") and old == result:
                return False
            if state != "claimed":
                raise Conflict("result conflicts with existing state")
            cx.execute("UPDATE jobs SET state='result', result=? WHERE id=?", (result, job_id))
            return True

    def acknowledge(self, job_id, payload):
        digest = _validate(job_id, payload)
        with self._write() as cx:
            state, _ = self._read(cx, job_id, digest)
            if state == "ack":
                return False
            if state != "result":
                raise Conflict("cannot acknowledge without a saved result")
            cx.execute("UPDATE jobs SET state='ack' WHERE id=?", (job_id,))
            return True

    def inspect(self, job_id, payload):
        digest = _validate(job_id, payload)
        try:
            with closing(sqlite3.connect(_uri(self.path, "ro"), uri=True, timeout=2)) as cx:
                _check(cx)
                state, data = self._read(cx, job_id, digest)
        except sqlite3.Error as exc:
            raise LedgerError("ledger unavailable or corrupt; do not re-execute") from exc
        return {"ready": "CHECK_AUTH", "claimed": "RECONCILE",
                "result": "RECEIPT_ONLY", "ack": "DONE"}[state], data
