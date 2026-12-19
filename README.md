# Sansan Open Agent

[![Python tests](https://github.com/snowaoxue/sansan-open-agent/actions/workflows/python-tests.yml/badge.svg?branch=main)](https://github.com/snowaoxue/sansan-open-agent/actions/workflows/python-tests.yml)

An offline Python/SQLite reference for making local jobs safe to retry. It is for developers who need to tell “I lost the receipt” apart from “the work never ran,” without requiring a broker, cloud account, or model.

## Quick start

Download the repository or clone it, then run from its root with Python 3.12 and SQLite 3.37+ (Python's standard-library module):

```sh
python3 recovery_demo.py
python3 -m unittest -v
```

On Windows use `py -3.12` in place of `python3`. See [TESTS.md](TESTS.md) for the environments actually verified. There is nothing to install with pip. The commands use temporary synthetic data and do not contact any service.

## How it works

`request (job ID + SHA-256 of input bytes) → durable claim → saved result → acknowledgement`

- **Enqueue:** One ID identifies one input digest. Changed input under the same ID is a conflict, not a replacement.
- **Claim:** A serialized SQLite transaction allows one successful claim per job. The caller must perform work only after a confirmed claim.
- **Recover:** A claim without a result requires reconciliation, not automatic re-execution. A record with a result can be used to recover the receipt without redoing work.
- **Acknowledge:** Repeat acknowledgements are harmless; a different result cannot overwrite the original.
- **Fail closed:** Missing or unreadable storage stops ordinary operations. Initialization is a separate, explicit operator step.

The module records state; it does not execute jobs or send messages. Cooperating processes must use a trusted, local database directory and a single trusted coordinator must control results and acknowledgement. Do not put SQLite on a network share or sync its live database file. Keep backups; do not recreate a lost ledger as an automatic retry strategy. This is not a distributed queue, standalone authentication layer, or exactly-once guarantee for external side effects. Stored result bytes are not encrypted; use only synthetic inputs in reports and examples.

## Field validation

See the [three-node and interrupted-link validation report](docs/field-validation.md) for isolated, maintainer-run observations. The public demo remains fully offline; the lab harness is not part of this repository.

See the [Arthur × Sansan two-device handoff report / 阿瑟 × 三三双机闭环](docs/two-device-workflow.md) for the verified lesson transfer, receipt, reboot recovery, and acceptance method. The live workflow is separate from this public reference implementation.

## Maintenance and community

See [ROADMAP.md](ROADMAP.md). Useful contributions include a small synthetic reproduction, portability results or a test for a documented recovery edge. Never include real job inputs, credentials or private logs in an issue.

License: [Apache-2.0](LICENSE).
