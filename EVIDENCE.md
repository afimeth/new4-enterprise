# Evidence index

Each row is one claim used in this catalog. "Where" is a public repository link when the repository
is public, otherwise "private, on request". Visibility is as of the 2026-11-23 repository scan;
every public link on this page answered HTTP 200 without sign-in on 2026-12-02.
Labels: VERIFIED, DEMOED, IMPLEMENTED (see [README](README.md#evidence-labels)).

GH = https://github.com/afimeth

Checks were done by the operator and by AI agents on the operator's machines. None of them is an
independent audit. "Re-run 2026-12-02" means the test suite or the count was run again on a
scratch copy of the current commit while this catalog was assembled.

## Agent control and receipts

| Claim | Label | Where |
|-------|-------|-------|
| Product repo (new4-environment): 266 Node tests pass with the CI command (re-run 2026-12-02: 266/266). Rust tests 9 + 2 passed at the 2026-11-23 review (`cargo test --locked --offline`). | VERIFIED | private, on request |
| One receipt-chain verifier (sha256 previous-hash links, sequence and row-hash checks) is used by the gateway, the revocation log and the receipt-adapter; a Rust CLI test checks the same chain and passes. | VERIFIED | private, on request |
| Live receipt log of one node at the 2026-11-23 review: 4,208 rows (from 2026-11-10), 0 broken previous-hash links, 0 sequence gaps, 1,725 intent and 1,725 result rows. Re-check 2026-12-02: 5,182 rows, 0 broken links, 0 sequence gaps, 0 row-hash mismatches; 2,114 intent, 2,112 result, 2 unknown-outcome rows. | VERIFIED | operator deployment records, private, on request |
| Live services run as systemd user units (gateway, fabric watchdog, tunnel, resource mesh); fabric router unit tests 29/29 pass. External reachability of the tunnel was not tested. | VERIFIED | operator deployment records, private, on request |
| Token checks use timing-safe comparison (`timingSafeEqual`) in the app server and gateway. Code read; no dedicated test. | IMPLEMENTED | private, on request |
| State-changing calls carry an operation id. Reused id with different arguments is refused with 409 `id_conflict`; an intent with no recorded result returns 409 `outcome_unknown` ("Inspect; do not retry"); the same id with the same arguments replays the recorded result. | IMPLEMENTED | private, on request (`realmdoor/src/realmdoor.mjs`) |
| Per-node scoped credentials bound to one audience and one realm; expiry, rotation, revocation to an append-only hash-chained log; an unreadable or broken revocation log fails closed (503). | IMPLEMENTED | private, on request (`realmdoor/src/credentials.mjs`) |
| Signed requests (v2) cover method, path, body hash, timestamp, nonce, audience and realm; refused if older than 60 s, more than 5 s in the future, or before process start + 5 s; nonces single-use. | IMPLEMENTED | private, on request (`SECURITY.md` of the product repo) |
| Strict mode is the default for new installs: bearer accepted from loopback only; shell needs a scoped capability or a single-use owner ask; receipts hold `command_sha256`, not the command. Strict mode has no live track record yet. | IMPLEMENTED | private, on request (`install/install.sh`, `docs/specs/B3-SPEC.md`) |
| Receipts are hash-chained, not signed; a node that rewrites its whole chain is not detected (stated limit in the product repo). | IMPLEMENTED | private, on request |
| Clean-node acceptance in a network-disabled container: install, kill, restart, chain continues, tampered receipt detected, token never in logs. | DEMOED | private, on request (product README "Works today (TESTED 2026-11-21)"; operator's record, not re-run for this catalog) |
| Scoped tool-gateway lab: budget reserved under an in-process lock before the adapter call; scope, expiry, budget and argument checks first; adapter failure records OUTCOME_UNKNOWN and keeps the budget spent. 9 tests pass (re-run 2026-12-02); 20 concurrent invocations on 8 threads, exactly 1 succeeds. | VERIFIED | [GH/scoped-tool-gateway-lab](https://github.com/afimeth/scoped-tool-gateway-lab) (`evidence/local-tests.txt`) |
| Product core licence is AGPL-3.0-only (LICENSE file at the root). | VERIFIED | private, on request |

## Remote MCP gateway

| Claim | Label | Where |
|-------|-------|-------|
| Cloudflare Worker MCP server: OAuth 2.1 with PKCE (S256), dynamic client registration, opaque hashed tokens (1 h access, 30 d refresh), RFC 8414/9728 metadata, owner sign-in through Cloudflare Access. | DEMOED | deploy report 2026-11-11, private, on request |
| Recorded denial checks: no token 401; bogus token 401 `invalid_token`; non-allowlisted tool 403 `capability_denied`; missing signature, wrong key or unknown key id 401. | DEMOED | deploy report 2026-11-11, private, on request |
| Scope filter on `tools/list` and scope check on `tools/call` returning 403 `insufficient_scope`. No denial run is recorded for this case. | IMPLEMENTED | Worker source, private, on request |
| In Worker 0.2.0, node execution accepted only 7 fixed command ids (identity, uptime, os_release, disk, memory, date, gpu); only `identity` appears in a recorded call. | IMPLEMENTED | deploy report and Worker 0.2.0 backup, private, on request |
| Upstream calls from the Worker are Ed25519-signed with a timestamp, a nonce and a replay cache. | IMPLEMENTED | private, on request |
| The Claude.ai connector works through this Worker path. | DEMOED | operator's proof-of-work write-up, private, on request |
| A separate ChatGPT path (the vendor's tunnel client plus a stateless router, not this Worker): 64 tools, 3/3 nodes reachable, end-to-end 28/28 checks via a hub node. | DEMOED | deploy report 2026-11-11, private, on request |
| The real Gemini Web OAuth flow is listed as not yet verified in that report. | stated gap | deploy report 2026-11-11, private, on request |

## Reliable backends for agent workflows

| Claim | Label | Where |
|-------|-------|-------|
| Transfer, idempotency check and outbox job insert run in one `BEGIN IMMEDIATE` SQLite transaction; concurrency tests use real multi-connection threads; 16 tests pass (re-run 2026-12-02 at commit f015aa6). | VERIFIED | [GH/durable-backend-systems-lab](https://github.com/afimeth/durable-backend-systems-lab) (`evidence/baseline.json` is committed; the receipt for f015aa6 is local, on request) |
| Go workflow runtime: interrupted RUNNING jobs move to HOLD on journal open; only retryable errors retry; DAG validation rejects cycles, missing dependencies, duplicates and unknown adapters; 17 Go tests pass (re-run 2026-12-02). | VERIFIED | [GH/workflow-runtime-oss-lab](https://github.com/afimeth/workflow-runtime-oss-lab) (`evidence/baseline.json`) |
| Agent execution fixture with durable dispatch markers, hold on uncertain outcome and replay suppression; 10 tests pass (re-run 2026-12-02). Crashes are injected exceptions. | VERIFIED | [GH/agent-runtime-recovery-lab](https://github.com/afimeth/agent-runtime-recovery-lab) (`evidence/local-tests.txt`) |
| Realtime state feed: replay from cursor, snapshot fallback, slow-consumer eviction with `resync_required`; 15 tests pass (re-run 2026-12-02 at commit ee0314e). | VERIFIED | [GH/realtime-product-systems-lab](https://github.com/afimeth/realtime-product-systems-lab) (`evidence/baseline.json` is committed; the receipt for ee0314e is local, on request) |
| Reference job service: REST submission with Idempotency-Key, Redis Streams hand-off to a worker, Qdrant store, k3s manifests; 8 unit tests of task logic exist, not seen running; no test covers the API, the worker or the 409 path. | IMPLEMENTED | [GH/agent-runtime-proof](https://github.com/afimeth/agent-runtime-proof) |

## Review and hardening

| Claim | Label | Where |
|-------|-------|-------|
| Closed-circuit egress policy: local model endpoints only at literal loopback with no credentials; frontier endpoints only over https to fixed hosts with no port, userinfo or query. 31 Deno tests pass with `--no-check` (re-run 2026-12-02). | VERIFIED | private, on request |
| Acceptance gate requires receipts and a review covering the current sha256 of every subject path, plus a secret scan with 0 findings; 58 tests pass (re-run 2026-12-02); no component is marked runtime-accepted. | VERIFIED | private, on request |
| Citation verifier checks exact quote equality and sha256 per cited item, key sets, status and unique document ids; 21 tests pass (re-run 2026-12-02; 11 of them are in the committed log). The quote match is whole-document, not span-level. | VERIFIED | [GH/evidence-rag-eval-lab](https://github.com/afimeth/evidence-rag-eval-lab) (`evidence/local-tests.txt`) |
| Local-first workbench: approval gate, case-scoped context, exact minor-unit arithmetic; recorded deterministic evaluation on synthetic fixtures 34/34 with 0 model calls. | VERIFIED | [GH/new4-base-runtime](https://github.com/afimeth/new4-base-runtime) (`evidence/local-eval.json`) |
| Intent fence: non-blocking lock per intent id, fails closed when no lock backend exists. 416 tests run, 415 pass, 1 fails (re-run 2026-12-02). Cross-process behaviour not tested. | VERIFIED | private, on request |
| Review of the aviation demo platform (written by an AI agent, not an independent party), then four fixes merged with green CI; each PR lists what was not checked. Deployment of the fixes is not confirmed. | IMPLEMENTED | private, on request |

## Device reach

| Claim | Label | Where |
|-------|-------|-------|
| One probe runs an operation per capability across Linux, Android and iOS devices (SSH with sudo, adb shell, an iPhone screenshot; the local-inference check only lists models) and writes a timestamped JSON receipt; baseline 11/11. | VERIFIED | [GH/new4-mesh-proof](https://github.com/afimeth/new4-mesh-proof) (`receipts/`) |
| Cold-reboot recovery: 7/11 at T+44 s, 9/11 at T+4 min, 10/11 after a service-unit fix, 11/11 after one manual USB step; a second reboot of the same Linux node gave 11/11 with no human action. | VERIFIED | [GH/new4-mesh-proof](https://github.com/afimeth/new4-mesh-proof) (`receipts/`, 8 receipts written by the probe itself) |
| The probe hashes serial numbers and scrubs IPv4 addresses and home paths from error strings. Device node names are not masked. | VERIFIED | [GH/new4-mesh-proof](https://github.com/afimeth/new4-mesh-proof) |
| Android router tools (status, capture, UI tree, lease, input, app launch) on two allowlisted ADB devices; bounded actions; a transport timeout returns an unknown outcome instead of a retry. Primary hub only. | IMPLEMENTED | operator's proof-of-work write-up, private, on request |
| Desktop input needs a per-client tool allowlist, input enabled per surface, a fresh screenshot and an exclusive 5 to 60 s lease; path escapes and sensitive paths are denied. | IMPLEMENTED | private, on request |

## Prototype with a domain expert

| Claim | Label | Where |
|-------|-------|-------|
| Aviation safety demo platform. Rust backend at the 2026-11-23 review (snapshot of 2026-11-10): 6,379 lines in 18 files, 14 unique tests passing offline. Upstream main on 2026-11-28: 23 Rust files, 7,892 lines, 28 test functions (counted, not run for this catalog). Site content labelled synthetic or demo. Not in airline production. | DEMOED | private, on request |
| Live demo site behind authentication: home page and health endpoint return 200, app redirects to login (check of 2026-11-28). The live site runs a Node server and JS worker, not the Rust backend. | DEMOED | live demo site; URL shared on request |
| Co-founder collaboration: 56 of 77 commits on the upstream main branch come from the co-founder's account (local clone, last commit 2026-11-28). | VERIFIED | private, on request |
| Requirements are a commercial airline pilot's requirements, passed on through the co-founder; no written sign-off exists. | owner-reported | not shared |
| Farket (Android quiz app, public beta) backend: 31 pgTAP test files with 300 planned tests, run in CI and not locally; latest 2 CI runs succeeded; one Android unit test file (4 tests) that CI does not run. | VERIFIED | [GH/farket](https://github.com/afimeth/farket) |

## Evaluation and measurement

| Claim | Label | Where |
|-------|-------|-------|
| Local-model measurement store: 2,196 capability rows over 43 models and 14 tasks; 430 case-log rows; confidence intervals filled in 0 of 2,196 rows (counts re-queried 2026-12-02). | VERIFIED | private, on request |
| Retrieval (BM25) hit@5 22/25 on a 25-prompt set vs control 1/25. Stored result, not re-run. Small set. | VERIFIED | private, on request |
| SAT/Z3 cache benchmark: 972/972 result rows verified; semantic cache median 35.3% below fresh Z3 (structural control 29.8%). Small synthetic workload on one desktop machine. | VERIFIED | private, on request |
| T-ladder follow-up: subsumption level recognizes 36/36 variants of the original generator; 0 false merges; Gauss/XOR 144/144 correct on XOR-structured instances only. | VERIFIED | private, on request |
| On-demand model daemon: OpenAI-compatible endpoint, weights fetched from a cold store with SHA-256 verification, llama.cpp or whisper started on request, VRAM freed after a TTL. Test counts not re-run. | IMPLEMENTED | operator's proof-of-work write-up, private, on request |

## On-chain anchoring of agent receipts

Run 2026-12-02 for this catalog: Foundry 1.8.4, solc 0.8.28, Python 3.14. Private local chain only.

| Claim | Label | Where |
|-------|-------|-------|
| Foundry suite 17/17 pass: 16 unit and fuzz tests (3 fuzz tests at 512 runs each) plus 1 invariant campaign of 128 runs and 8,192 calls, 0 reverts, 3 predicates, with a hook requiring accepted and rejected anchors in each run. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`evidence/test-run.txt`) |
| Mutation check: 5 of 5 hand-picked mutants caught. Not a full mutation-testing tool run. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`run_tests.sh`) |
| Python tests 24/24 pass (12 offline, 12 end-to-end on a private anvil node on loopback); tamper cases, a careful rewrite caught against the chain, wrong publisher, broken log refused before sending, exit codes. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`tests/test_e2e.py`) |
| Gas from anvil receipts: deploy 422,248; setPublisher 46,600; first anchor 94,794; later anchor 79,972. Forge gas report for `anchor` over 1,561 calls: min 24,761, median 29,567, max 94,878. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`evidence/e2e-gas.json`) |
| The tool refuses non-loopback RPC addresses and any chain id other than 31337 (exit 3); the chain-id case is checked against a second private loopback node that reports chain id 1. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`tests/test_e2e.py`) |
| A review pass by an AI agent found and fixed repeated JSON keys, a namespace collision and two end-to-end tests that could not fail; each fix has a test that failed first. | VERIFIED | [labs/receipt-anchor](labs/receipt-anchor/) (`README.md`) |
| Solidity router fixture: 16/16 Foundry tests pass (re-run 2026-12-02 on a scratch copy of the local clone, in-process EVM); invariant campaign 128 runs, 4,096 calls. Self-review only. | VERIFIED | [GH/solidity-multichain-security-lab](https://github.com/afimeth/solidity-multichain-security-lab) |
| Anchoring proves the log was unchanged after the checkpoint only; the verifier trusts the RPC node and the contract address it is given; no Merkle proofs; no audit; the lab log format is not the gateway's exact schema. | stated gap | [labs/receipt-anchor](labs/receipt-anchor/) (`README.md`) |

## IoT command gateway

Run 2026-12-02 for this catalog: Python 3.12.16, paho-mqtt 2.2.0, pytest 9.2.0, mosquitto 2.1.2; simulated devices and a private broker on loopback.

| Claim | Label | Where |
|-------|-------|-------|
| 26 tests pass in 44.46 s: allowlist and range refusals, duplicate and concurrent-duplicate ids, `id_conflict`, offline queue and expiry, Last Will after SIGKILL, lost-ack retry, `outcome_unknown` with late ack, receipt tamper detection. | VERIFIED | [labs/iot-command-gateway](labs/iot-command-gateway/) (`evidence/test-run.txt`) |
| Load run, 16 threads, 12 simulated devices: 3,000 submits (2,703 unique ids) all ok; 2,703 actuations; 0 retransmits; 8,418-row chain verifies; 2,939.4 submits/s, p50 5.713 ms, p95 7.098 ms, p99 11.140 ms. Loopback, one machine; timings vary between runs. | VERIFIED | [labs/iot-command-gateway](labs/iot-command-gateway/) (`evidence/load-run.json`) |
| TCP_NODELAY: one client, p50 82.200 ms (13.5 submits/s) off vs 0.429 ms (2,473.1 submits/s) on. | VERIFIED | [labs/iot-command-gateway](labs/iot-command-gateway/) (`evidence/load-run-1client*.json`) |
| An adversarial review pass found and fixed gateway stalls on malformed messages, forged acks, a non-boolean `ok`, stuck ids, infinite TTLs, a receipt chain broken by restart and a verifier that accepted a repeated key; each fix has a test. | VERIFIED | [labs/iot-command-gateway](labs/iot-command-gateway/) (`README.md`) |
| Simulated devices only; anonymous broker (any local client can bypass the gateway); in-memory ledger, queue and device de-duplication; receipts chained, not signed; no real device contacted. | stated gap | [labs/iot-command-gateway](labs/iot-command-gateway/) (`README.md`) |

## Stated gaps (not capabilities)

| Statement | Basis | Where |
|-----------|-------|-------|
| No authentication in any public lab. | lab READMEs and LIMITATIONS files | public lab repositories |
| No model training or fine-tuning is evidenced. | absence in the reviewed evidence | private, on request |
| Enterprise IT administration, MDM and fleet automation are not demonstrated. | operator's self-assessed skill map | private, on request |
| Not built: node scan, agent passport, multi-node acceptance test, phone dashboard; the installer does not yet package the fabric router or the receipt-adapter. | product README | private, on request |
| Strict mode has no live track record yet; the live receipt figures come from an earlier deployment that is not a build of the current product-repo commit. | 2026-11-23 review | private, on request |
| No customer acceptance and no third-party production tenant. | operator's proof-of-work write-up | private, on request |
| No independent security review, penetration test or certification. | no such record exists | - |
| No real IoT device protocol or firmware work (CoAP, Modbus, Zigbee) is evidenced; the IoT lab is simulated. No public-network blockchain deployment, audit or token work exists. | inventory keyword search; lab READMEs | private, on request |
