# Roadmap and maintenance

## Shipped in the first release

A local multi-job SQLite state machine, synthetic quick start, process-crash and claim-race tests. No model, network service, account, scheduler or transport is part of the runtime.

## Next, in order

1. Independently reproduce tests on additional platforms and document compatibility. Focus on safe failure and recovery before adding features.
2. Document backup, schema migration and how a coordinator verifies a receipt before it marks a job acknowledged. Add tests for each regression.
3. Consider a narrow, opt-in file-transport example only after the local interface stabilizes. Keep transport separate from approval and execution.

## Working agreement

Start issue reports with the version and a synthetic reproduction. Triage by impact, retain failing tests for regressions, and publish release notes that distinguish verified behavior from planned work. Test every release from a clean clone. Do not open public issues containing private inputs or credentials. For an issue needing confidential disclosure, request a private route without posting the details publicly.

The intended contribution is an inspectable recovery pattern for modest local machines. This is a new project, not a claim of external adoption, existing integrations or a support SLA.
