# A two-node job round trip without duplicate work

**Problem.** A requester sends a job to a separate worker. A restart or a missing receipt should not turn an already completed job into a new execution.

**Design.** Keep file synchronization separate from execution and state. Use a stable job ID and an input digest. The worker keeps its ledger local, not in a synchronized folder. The requester checks that the returned result and acknowledgement refer to the same job before marking it complete. On an identical retry, recover the existing result and receipt; a changed input under the same ID is a conflict. If a claim exists but a result does not, reconcile before taking any further action.

**Recorded pilot.** One isolated two-node test using synthetic work completed task delivery, execution, result return and acknowledgement. The requester observed one job and one acknowledgement. Its host resumed after reboot. The worker host required manually reopening its Linux environment after reboot; once opened, the workflow resumed without terminal commands. This was a limited pilot over a file-sync transport, not a test of the public v0.1.0 library as a complete multi-node service. It does not demonstrate unattended startup on both hosts or exactly-once external effects.

**Try the local recovery logic.** From the [public v0.1.0 tag](https://github.com/snowaoxue/sansan-open-agent/tree/v0.1.0), run `python3 recovery_demo.py` and `python3 -m unittest -v`. The local tests use synthetic data and a temporary database. An existing result leads to `RECEIPT_ONLY`, a recorded acknowledgement leads to `DONE`, and changed input under the same identifier is rejected. These tests do not exercise remote delivery.

**Next validation.** Reproduce the tagged release from a clean checkout on a second operating system and document the actual environment and outcome.
