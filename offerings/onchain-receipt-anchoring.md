# On-chain anchoring of agent receipts (local-chain pilot)

A pilot that anchors the head of an agent action log on an EVM chain, so a later rewrite of the log can be detected by someone who does not trust the log's owner. The lab runs on a private local chain only.

## The problem

Agent actions are written to a hash-chained receipt log. A hash chain catches an edit inside the log, but whoever can write the file can rebuild the whole chain and nobody can tell. A team wants a small, cheap, external fact that pins the log at a point in time, and wants to know exactly what that fact does and does not prove.

## What you get

- A small Solidity contract (73 lines) that stores checkpoints per namespace. One publisher key per namespace is assigned by an admin; a checkpoint is accepted only for the next sequence number, with a larger row count and a non-zero head, and a stored checkpoint is never written again.
- A command line tool (Python standard library only) that checks a JSONL receipt log offline, deploys the contract, sets the publisher, publishes a checkpoint and verifies a log against the chain. Exit codes: 0 verified, 1 verification failed, 2 error, 3 refused.
- A test suite: Foundry unit, fuzz and invariant tests, a mutation check, and end-to-end tests on a private local node.
- A written statement of what anchoring does not prove.

## How it is verified at hand-over

You can run these yourself with Foundry installed:

1. Run `make test` in `labs/receipt-anchor`. Pass criterion: the final line is `RESULT: ALL STEPS PASSED` and the exit code is 0.
2. Edit one row of the demo log and run `check`. Pass criterion: the tool names the first bad row and does not exit 0.
3. Rewrite a row and recompute every later hash, then run `verify` against the chain. Pass criterion: the offline check passes, the chain check fails and names the checkpoint window that contains the row.
4. Try to publish from a key that is not the namespace publisher, and from a broken log. Pass criterion: the first is rejected on chain, the second is refused before any transaction is sent.
5. Point the tool at a non-loopback RPC address or a chain id other than 31337. Pass criterion: exit code 3.

## Evidence

All numbers below are from a run on 2026-12-02 for this catalog (Foundry 1.8.4, solc 0.8.28, Python 3.14).

| Claim | Label | Where |
|---|---|---|
| Foundry suite 17/17 pass: 16 unit and fuzz tests (3 fuzz tests at 512 runs each) plus 1 invariant campaign of 128 runs and 8,192 calls with 0 reverts and 3 predicates. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`evidence/test-run.txt`) |
| The invariant campaign has a hook that requires each run to include at least one accepted and one rejected anchor; "0 reverts" alone would be true by construction because the handler catches reverts. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`test/ReceiptAnchor.t.sol`, `README.md`) |
| Mutation check: 5 of 5 hand-picked mutants of the contract are caught by the tests (no publisher check, sequence overwrite, no count check, anyone can set publishers, zero head allowed). Not a full mutation-testing tool run. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`run_tests.sh`, `evidence/test-run.txt`) |
| Python tests 24/24 pass: 12 offline log-format and CLI tests, 12 end-to-end tests on a private anvil node on loopback. They cover edited, deleted, swapped and truncated rows, a careful rewrite that passes the offline check but fails against the chain, a wrong publisher, a broken log refused before sending, and exit codes. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`tests/test_e2e.py`, `evidence/test-run.txt`) |
| A separate review pass by an AI agent found and fixed: repeated JSON keys in a row (parser differential), a namespace collision between "A" and "0x41", and two end-to-end tests that could not fail on the rule they named. Each fix has a test that failed before the fix. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`README.md`, `tests/`) |
| Gas from anvil transaction receipts: deploy 422,248; set publisher 46,600; first anchor 94,794; later anchor 79,972. The Foundry gas report for `anchor` over 1,561 calls (rejected calls included) shows min 24,761, median 29,567, max 94,878. No fee in any currency is claimed. | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`evidence/e2e-gas.json`, `evidence/test-run.txt`) |
| The tool refuses any RPC URL that is not plain http on loopback, and any chain id other than 31337 (checked against a second private loopback node that reports chain id 1; exit 3). | VERIFIED | [labs/receipt-anchor](../labs/receipt-anchor/) (`test_non_local_rpc_refused`, `test_non_local_chain_id_refused`) |
| Separate Solidity fixture: a native-asset router with an owner adapter allowlist, replay protection, a minimum output check, a deadline, a reentrancy lock and a local deployment guard; 16/16 Foundry tests pass (re-run 2026-12-02 on a scratch copy of the local clone, in-process EVM), including an invariant campaign of 128 runs and 4,096 calls. Self-review only, no audit. | VERIFIED | [GH/solidity-multichain-security-lab](https://github.com/afimeth/solidity-multichain-security-lab) (`evidence/baseline.json`) |
| The log format in the lab is modelled on New4 receipts; it is not the gateway's exact schema and no adapter is included. | stated gap | [labs/receipt-anchor](../labs/receipt-anchor/) (`README.md`) |

## Limits

- Anchoring proves the log was not changed after the checkpoint. It does not prove the actions were authorized or correct, does not catch a rewrite made before anchoring, and does not detect an operator who never anchors.
- Local chain only. No testnet, no mainnet, no finality or reorg handling, no real funds; keys in the tests are generated at run time on a private node.
- The verifier trusts the RPC node it reads from and the contract address it is given. Anyone can deploy their own copy and anchor a rewritten log there; the tool does not pin the address.
- A careful rewrite is located to a checkpoint window, not to an exact row. There are no Merkle inclusion proofs.
- A compromised publisher key can anchor false checkpoints for rows not yet anchored. The admin can rotate publishers; there is no multisig and no timelock.
- The tool passes the private key to `cast` on its command line, so other local processes can see it while it runs. Do not use it with a key that holds value.
- The timestamp field is hashed but not validated.
- The tests are the author's own and the review was done by AI agents. There is no independent audit.
- No token, no financial product, no gas price or cost estimate for any public network.

## Typical first engagement

A scoped pilot on your own log format:

1. Write an adapter from your agent or system log to the hash-chained format, and agree what each field means.
2. Run the anchoring flow on a private local chain, with tamper cases chosen by you.
3. Hand over the contract, the tool, the tests and a short written note on what the checkpoint proves for your case and what it does not.

Scope, duration and price are agreed before work starts.

Out of scope: public-network deployment, token design, custody of keys, and any financial use.
