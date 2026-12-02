# Reliable job and transaction backends for agent workflows

## The problem

An agent calls an API, the request times out, and the retry repeats the side effect. After a crash nobody can tell whether a job ran. The team needs job and transfer paths that stay correct when callers retry and processes die.

## What you get

- A design note for your workflow's idempotency and recovery rules.
- The job or transfer path in Python or Go (the stacks with evidence below): payload-bound idempotency keys, outbox row in the same transaction, HOLD on uncertain outcomes, DAG validation.
- Concurrency, replay and crash-injection tests.
- A test receipt: commit sha, toolchain, test counts.

## How it is verified at hand-over

1. Run the suite from a clean checkout of the receipt commit; counts match the receipt.
2. Same key and payload twice gives one effect. Same key, different payload is refused.
3. Parallel connections on one key reach the side-effecting adapter once.
4. Fail between state change and commit, then restart: no partial state. A job interrupted mid-run is HOLD, not retried.

## Evidence

Repositories are public at github.com/afimeth. `receipt.json` files are generated locally and not committed; they are on the operator's machine and shared on request. Committed baselines are in each repo's `evidence/` folder.

| Claim | Label | Where |
|---|---|---|
| Transfer, idempotency check and outbox insert in one `BEGIN IMMEDIATE` SQLite transaction; real multi-connection concurrency tests; 16 tests pass (commit f015aa6, Python 3.14.9, SQLite 3.54.0; re-run 2026-12-02: 16 pass). | VERIFIED | durable-backend-systems-lab `evidence/receipt.json` |
| Go runtime: interrupted RUNNING jobs become HOLD; only retryable errors retried; DAG validation rejects cycles, duplicates, unknown adapters; journal is temp file, sync, rename. 17 tests pass (baseline at commit 2d04065, go1.27.1; re-run 2026-12-02 on the current commit: 17 pass). Crash recovery is simulated by reopening a journal with a RUNNING record, not by killing a process. | VERIFIED | workflow-runtime-oss-lab `evidence/baseline.json` |
| SQLite fixture with durable dispatch markers, conservative crash recovery, replay suppression; "Ran 10 tests ... OK" (re-run 2026-12-02: 10 pass). OUTCOME_UNKNOWN is a terminal hold; there is no reconcile path. | VERIFIED | agent-runtime-recovery-lab `evidence/local-tests.txt` |
| Realtime hub with cursor replay and slow-consumer handling; 15 tests pass (commit ee0314e; re-run 2026-12-02: 15 pass). Adjacent, not a job backend. | VERIFIED | realtime-product-systems-lab `evidence/receipt.json` |
| REST job service: Idempotency-Key, Redis Streams to a separate worker, SHA-256 digest, k3s manifests; different payload on a reused key returns 409 (`app/api.py`; no test covers this path). 8 unit tests of task logic exist; not seen running. | IMPLEMENTED | agent-runtime-proof `README.md` |

## Limits

- Demo scale: single local SQLite writer, no PostgreSQL, no auth, no TLS, no tenant isolation, no sustained load. Porting to your database is part of the work.
- No throughput figure is offered; recorded benchmark numbers conflict.
- The Go runtime does not fsync the parent directory after rename.
- Most crash tests use injected exceptions. One test kills a process inside an open SQLite transaction; it checks SQLite's rollback, not the service code. Power loss is not tested.
- The reference service worker has no pending-message recovery: at-least-once.
- No exactly-once guarantee. Uncertain outcomes go to HOLD.
- Single operator, home-lab scale, no production tenant with third-party users yet.

## Typical first engagement

A pilot on one workflow: map its side effects and failure points, write the design note, implement that path with the tests above, and hand over code, receipt and a list of what is not covered. Scope, duration and price are agreed before work starts.
