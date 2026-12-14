"""Run with python3 recovery_demo.py. Only synthetic temporary data is used."""
from pathlib import Path
from tempfile import TemporaryDirectory

from job_ledger import Ledger, initialize


def main():
    with TemporaryDirectory() as scratch:
        db = Path(scratch) / "example.sqlite3"
        initialize(db)
        ledger = Ledger(db)
        for job, payload in (("demo-a", b"example A"), ("demo-b", b"example B")):
            ledger.enqueue(job, payload)
            assert ledger.claim(job, payload)
            ledger.record_result(job, payload, b"example result")
            # New connection simulates a retried request after receipt was lost.
            reopened = Ledger(db)
            assert not reopened.claim(job, payload)
            print(job, reopened.inspect(job, payload)[0])
            reopened.acknowledge(job, payload)
            print(job, reopened.inspect(job, payload)[0])


if __name__ == "__main__":
    main()
