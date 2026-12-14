# Field validation: one job across three machines

This report documents two isolated, maintainer-run tests with synthetic inputs on December 14, 2026. It records observations from a separate integration harness, not capabilities shipped by this repository. The public repository is an offline Python/SQLite reference: it does not include the synchronization, remote execution, or signing harness.

## Results

| Scenario | What was verified | Limit |
| --- | --- | --- |
| Three-node handoff | The coordinator sent one logical job with the same ID and input digest. A second node acknowledged the exact input before the coordinator released the job to a third node. The third node recorded one claim, one computation, and one signature. The coordinator independently verified the returned result against a public-key fingerprint registered separately from the result, then both nodes acknowledged the same signed closure. | One successful isolated run using a fixed synthetic job; no production traffic. |
| Result recovery after a link interruption | In a separate run, the worker sealed a signed result. Only the temporary receiver was stopped. The worker confirmed the link was down and published the sealed bytes once. The same receiving profile was restarted once. It received the original bytes and independently verified the signature and matching full-package SHA-256. The worker's computation and signature counts remained one each. | One induced interruption of the test receiver, not a host reboot, total network outage, or availability benchmark. |

The second scenario distinguishes a missing acknowledgement from an unexecuted job: the receiver had not acknowledged the result, but the worker had already finished. Recovery transferred the existing artifact instead of repeating the work. Both tests used temporary, isolated transfers; ordinary sync and unrelated services were not modified.

## Reproduce the state transitions locally

From the repository root, use Python 3.12 and SQLite 3.37 or newer:

```sh
python3 recovery_demo.py
python3 -m unittest -v
```

These commands exercise the public ledger and recovery rules with synthetic data; they do not reproduce the private network or its signing setup. See [the public test notes](../TESTS.md) for the test environment and [the roadmap](../ROADMAP.md) for future work.

## What is not claimed

These observations do not establish exactly-once execution for arbitrary external side effects, production reliability, unattended restart recovery, or adoption beyond these maintainer-run tests. Live SQLite databases should not be synchronized. Only synthetic inputs and aggregate observations are published here; raw device logs, topology and credentials are not included.
