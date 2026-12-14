# Reproducing the tests

Run `python3 -m unittest -v` from the repository root. Verified on Linux, Python 3.12.16 and SQLite 3.53.1. Other environments have not been verified.

The concurrent fixture starts 16 processes competing for all 32 fictional jobs (512 claim attempts): exactly one successful claim per ID. The six forced exits cover before/after each of three commits; the before cases inject an uncommitted SQLite write, the after cases use the real API. Busy, missing, incompatible and corrupt storage are covered. This is process-exit testing on local storage, not a power-loss guarantee or a test of a real external side effect.

```text
test_16_processes_32_jobs_only_one_claim_each (test_job_ledger.Tests.test_16_processes_32_jobs_only_one_claim_each) ... ok
test_bad_input (test_job_ledger.Tests.test_bad_input) ... ok
test_bad_transition_and_unknown_job (test_job_ledger.Tests.test_bad_transition_and_unknown_job) ... ok
test_busy_storage_fails_closed (test_job_ledger.Tests.test_busy_storage_fails_closed) ... ok
test_digest_conflict_preserves_original (test_job_ledger.Tests.test_digest_conflict_preserves_original) ... ok
test_hard_exit_six_commit_boundaries (test_job_ledger.Tests.test_hard_exit_six_commit_boundaries) ... ok
test_invalid_persisted_state_fails_closed (test_job_ledger.Tests.test_invalid_persisted_state_fails_closed) ... ok
test_missing_or_corrupt_db_is_never_recreated (test_job_ledger.Tests.test_missing_or_corrupt_db_is_never_recreated) ... ok
test_multiple_isolated_jobs (test_job_ledger.Tests.test_multiple_isolated_jobs) ... ok
test_saved_result_and_ack_are_idempotent (test_job_ledger.Tests.test_saved_result_and_ack_are_idempotent) ... ok
test_unrelated_ledger_and_idempotent_setup (test_job_ledger.Tests.test_unrelated_ledger_and_idempotent_setup) ... ok

----------------------------------------------------------------------
Ran 11 tests in 3.138s

OK
```
