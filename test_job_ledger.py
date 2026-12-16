import concurrent.futures
from contextlib import closing
import multiprocessing
import os
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path

from job_ledger import Conflict, Ledger, LedgerError, MissingJob, initialize

PAYLOAD = b"test payload"


def contend(path, jobs):
    ledger = Ledger(path)
    return [job for job in jobs if ledger.claim(job, PAYLOAD)]


def hard_exit(path, new_state, committed):
    # Fault injection only on a fixture: hold an uncommitted write, or use
    # the real API and exit immediately after it has returned from commit.
    if committed:
        ledger = Ledger(path)
        if new_state == "claimed":
            ledger.claim("fixture", PAYLOAD)
        elif new_state == "result":
            ledger.record_result("fixture", PAYLOAD, b"fixed")
        else:
            ledger.acknowledge("fixture", PAYLOAD)
    else:
        db = sqlite3.connect(path)
        db.execute("BEGIN IMMEDIATE")
        data = b"fixed" if new_state in ("result","ack") else None
        db.execute("UPDATE jobs SET state=?, result=? WHERE id='fixture'", (new_state, data))
    os._exit(72 if committed else 71)


class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "fixture.sqlite3"
        initialize(self.path)
        self.ledger = Ledger(self.path)

    def test_multiple_isolated_jobs(self):
        self.ledger.enqueue("a", PAYLOAD)
        self.ledger.enqueue("b", b"different")
        self.assertTrue(self.ledger.claim("a", PAYLOAD))
        self.assertEqual(self.ledger.inspect("b", b"different"), ("CHECK_AUTH", None))
        self.assertEqual(self.ledger.inspect("a", PAYLOAD), ("RECONCILE", None))

    def test_digest_conflict_preserves_original(self):
        self.ledger.enqueue("a", PAYLOAD)
        with self.assertRaises(Conflict):
            self.ledger.enqueue("a", b"changed")
        self.assertEqual(self.ledger.inspect("a", PAYLOAD), ("CHECK_AUTH", None))

    def test_saved_result_and_ack_are_idempotent(self):
        self.ledger.enqueue("a", PAYLOAD)
        self.ledger.claim("a", PAYLOAD)
        self.assertTrue(self.ledger.record_result("a", PAYLOAD, b""))
        self.assertFalse(Ledger(self.path).claim("a", PAYLOAD))
        self.assertEqual(Ledger(self.path).inspect("a", PAYLOAD), ("RECEIPT_ONLY", b""))
        self.assertFalse(self.ledger.record_result("a", PAYLOAD, b""))
        with self.assertRaises(Conflict):
            self.ledger.record_result("a", PAYLOAD, b"other")
        self.assertTrue(self.ledger.acknowledge("a", PAYLOAD))
        self.assertFalse(self.ledger.acknowledge("a", PAYLOAD))
        self.assertEqual(self.ledger.inspect("a", PAYLOAD), ("DONE", b""))

    def test_bad_transition_and_unknown_job(self):
        with self.assertRaises(MissingJob):
            self.ledger.claim("a", PAYLOAD)
        self.ledger.enqueue("a", PAYLOAD)
        with self.assertRaises(Conflict):
            self.ledger.acknowledge("a", PAYLOAD)
        with self.assertRaises(Conflict):
            self.ledger.record_result("a", PAYLOAD, b"early")
        self.assertEqual(self.ledger.inspect("a", PAYLOAD), ("CHECK_AUTH", None))

    def test_bad_input(self):
        for name, payload in (("../a", PAYLOAD), ("", PAYLOAD), ("a", "text"), ("a", b"X"*1048577)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.ledger.enqueue(name, payload)

    def test_missing_or_corrupt_db_is_never_recreated(self):
        missing = self.path.with_name("missing.sqlite")
        with self.assertRaises(LedgerError):
            Ledger(missing).enqueue("a", PAYLOAD)
        self.assertFalse(missing.exists())
        damaged = self.path.with_name("damaged.sqlite")
        damaged.write_bytes(b"not a database")
        with self.assertRaises(LedgerError):
            Ledger(damaged).inspect("a", PAYLOAD)
        self.assertEqual(damaged.read_bytes(), b"not a database")

    def test_invalid_persisted_state_fails_closed(self):
        self.ledger.enqueue("a", PAYLOAD)
        with closing(sqlite3.connect(self.path)) as cx, cx:
            cx.execute("PRAGMA ignore_check_constraints=ON")
            cx.execute("UPDATE jobs SET state='unexpected' WHERE id='a'")
        with self.assertRaises(LedgerError):
            self.ledger.inspect("a", PAYLOAD)
        with self.assertRaises(LedgerError):
            self.ledger.claim("a", PAYLOAD)

    def test_unrelated_ledger_and_idempotent_setup(self):
        initialize(self.path)
        blank = self.path.with_name("unrelated.sqlite")
        with closing(sqlite3.connect(blank)) as cx, cx:
            cx.execute("CREATE TABLE unrelated (example TEXT)")
        with self.assertRaises(LedgerError):
            initialize(blank)
        with closing(sqlite3.connect(blank)) as cx, cx:
            self.assertEqual(cx.execute("SELECT name FROM sqlite_schema").fetchall(), [("unrelated",)])

    def test_busy_storage_fails_closed(self):
        self.ledger.enqueue("a", PAYLOAD)
        with closing(sqlite3.connect(self.path)) as cx, cx:
            cx.execute("BEGIN IMMEDIATE")
            with self.assertRaises(LedgerError):
                self.ledger.claim("a", PAYLOAD)
            cx.rollback()
        self.assertEqual(self.ledger.inspect("a", PAYLOAD), ("CHECK_AUTH", None))

    def test_16_processes_32_jobs_only_one_claim_each(self):
        jobs = [f"job-{n}" for n in range(32)]
        for job in jobs:
            self.ledger.enqueue(job, PAYLOAD)
        ctx = multiprocessing.get_context("spawn")
        with concurrent.futures.ProcessPoolExecutor(max_workers=16, mp_context=ctx) as pool:
            marker = self.path.parent / "start"
            outputs = [pool.submit(synchronized_contend, self.path, jobs, marker, i)
                       for i in range(16)]
            deadline = time.monotonic() + 15
            while sum(1 for f in marker.parent.glob("ready-*")) < 16:
                if time.monotonic() >= deadline:
                    marker.touch()
                    self.fail("workers did not become ready")
                time.sleep(.01)
            marker.touch()
            winners = [item for f in outputs for item in f.result(timeout=30)]
        self.assertCountEqual(winners, jobs)
        self.assertTrue(all(self.ledger.inspect(job, PAYLOAD)[0] == "RECONCILE" for job in jobs))

    def test_hard_exit_six_commit_boundaries(self):
        ctx = multiprocessing.get_context("spawn")
        scenarios = [("claimed","CHECK_AUTH","RECONCILE"),
                     ("result","RECONCILE","RECEIPT_ONLY"),("ack","RECEIPT_ONLY","DONE")]
        for new_state, before, after in scenarios:
            for committed in (False, True):
                with self.subTest(state=new_state, committed=committed):
                    db = self.path.with_name(f"crash-{new_state}-{committed}.sqlite")
                    initialize(db)
                    ledger = Ledger(db)
                    ledger.enqueue("fixture", PAYLOAD)
                    if new_state != "claimed":
                        ledger.claim("fixture", PAYLOAD)
                    if new_state == "ack":
                        ledger.record_result("fixture", PAYLOAD,b"fixed")
                    p = ctx.Process(target=hard_exit, args=(db,new_state,committed))
                    p.start()
                    p.join(15)
                    if p.is_alive():
                        p.kill()
                        p.join()
                        self.fail("fixture subprocess hung")
                    self.assertEqual(p.exitcode, 72 if committed else 71)
                    self.assertEqual(Ledger(db).inspect("fixture", PAYLOAD)[0],
                                     after if committed else before)


def synchronized_contend(path, jobs, marker, worker):
    (marker.parent / f"ready-{worker}").touch()
    deadline = time.monotonic() + 20
    while not marker.exists():
        if time.monotonic() >= deadline:
            raise TimeoutError("start marker was not created")
        time.sleep(.01)
    return contend(path, jobs)
