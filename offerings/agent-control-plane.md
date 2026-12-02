# Agent control plane with receipts

A per-machine gateway that every agent action must pass through: scoped credentials, signed requests, operation ids, a hash-chained receipt per action, and a health check.

## The problem

AI agents run commands on a company's machines. The company needs to know what each agent was allowed to do, what it did, and whether a retry could do it twice. Shell history and trust do not answer that.

## What you get

- Gateway on agreed machines (loopback bind, strict auth)
- Scoped per-node credentials: expiry, rotation, revocation
- Operation-id idempotency and `outcome_unknown` handling
- Hash-chained receipt log and verifier
- Health check ending in `RESULT PASS` or `RESULT FAIL`
- Acceptance run output and receipts

## How it is verified at hand-over

1. Install twice: the second run changes nothing.
2. Run an authorised operation; read its receipt.
3. Kill and restart the gateway; the chain continues.
4. Edit one receipt; the verifier reports it.
5. Search logs for the node token; it is absent.
6. Run the health check; keep the `RESULT` line.

## Evidence

Product repo `new4-environment`: private, shared on request. Sources are on the operator's machine. "Evidence pack" means the private review files from 2026-11-23, also shared on request.

| Claim | Label | Where |
|---|---|---|
| 266 Node tests pass with the CI command (re-run 2026-12-02 on a copy of the current commit: 266/266); Rust tests 9 + 2 passed at the 2026-11-23 review | VERIFIED | evidence pack, `evidence/verify-new4-environment.json` |
| One sha256 chain verifier used by the gateway, the revocation log and the receipt-adapter; a Rust CLI test checks the same chain and passes | VERIFIED | same file |
| Live log of one node at the 2026-11-23 review: 4,208 rows from 2026-11-10, 0 broken links, 0 sequence gaps, 1,725 intent and 1,725 result rows. Re-check on 2026-12-02: 5,182 rows, 0 broken links, 0 sequence gaps, 0 row-hash mismatches; 2,114 intent, 2,112 result and 2 unknown-outcome rows | VERIFIED | evidence pack, `evidence/verify-new4-fabric-live.json`; the node's `receipts.jsonl` |
| Live services run as systemd user units; router tests 29/29 | VERIFIED | same file |
| Token checks use `timingSafeEqual` | IMPLEMENTED | evidence pack, `evidence/verify-new4-environment.json` (code read, no dedicated test) |
| Tool-gateway lab: 9 tests pass; 20 calls on 8 threads, exactly 1 succeeds (in-process lock only); failure records OUTCOME_UNKNOWN | VERIFIED | `scoped-tool-gateway-lab/evidence/local-tests.txt` (public repo) |
| Core licence AGPL-3.0-only | VERIFIED | `new4-environment/LICENSE` |
| Reused id with new arguments gives 409 `id_conflict`; intent without result gives 409 `outcome_unknown`; same id replays the result | IMPLEMENTED | `realmdoor/src/realmdoor.mjs:220` |
| Credentials bound to node and realm; expire, rotate, revoke; no unrevoke; unreadable log gives 503 | IMPLEMENTED | `realmdoor/src/credentials.mjs` |
| Signed requests (v2) cover method, path, body hash, nonce, audience, realm; stale stamps refused | IMPLEMENTED | `SECURITY.md` |
| Strict mode (default for new installs): loopback bearer; shell needs scoped capability or single-use ask; `command_sha256` in receipts | IMPLEMENTED | `install/install.sh`, `docs/specs/B3-SPEC.md` |
| Clean-node run in a network-disabled container, tamper detected. The CI workflow has run the clean-node and lab acceptance scripts since 2026-11-24; the operator's record says 4 of 4 CI runs were green by 2026-11-27 | DEMOED | `README.md` "TESTED 2026-11-21", `tests/acceptance/clean-node.sh`, `.github/workflows/ci.yml`; operator's record, not re-run for this catalog |

## Limits

- Receipts are hash-chained, not signed: a node that rewrites its whole chain is not detected.
- Single operator, home-lab scale, no third-party production tenant.
- The product repo's first commit is 2026-11-21. Its CI history is days long, not months. The live log comes from one node, and its activity is uneven from day to day.
- Strict mode has no live track record yet: its evidence is code and the clean-node acceptance run. The live receipt figures come from an earlier deployment that is not a build of the current repo commit.
- The installer does not yet package the fabric router or the receipt-adapter. It needs Node.js 22 or newer; the service is a systemd user unit.
- Docker acceptance scripts were not re-run for this catalog.
- Owner approval (ASKO) and the bearer are local trust: anyone running as the gateway user can self-approve.

## Typical first engagement

A scoped pilot on two or three of your machines. Agree which agent actions are in scope, install in strict mode, issue scoped credentials, run the steps above, and review the first receipts together. You receive the run output, the verifier and a written list of gaps. Scope, duration and price are agreed before work starts.
