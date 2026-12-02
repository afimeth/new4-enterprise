# receipt-anchor (web3 lab)

Anchor a hash-chained agent receipt log on an EVM chain, so that a third party can later check
that the log was not rewritten after a checkpoint was published.

New4 writes a hash-chained receipt for every agent action. A hash chain on its own shows that
rows were not edited *carelessly*. Whoever holds the log can still rewrite one row and recompute
every hash after it, and the chain stays self-consistent. This lab closes that gap: the operator
publishes small checkpoints (namespace, sequence, head hash, row count) to an append-only
contract, and a verifier compares the log against them.

Status: lab. Runs on a **local** chain only (anvil). It has never been deployed to a public
network, testnet or mainnet, and holds no funds.

## What anchoring proves, and what it does not

| Proves | Does not prove |
|---|---|
| The first `count` rows of the log are the same rows that existed when checkpoint `seq` was published (a sha256 chain ending in the anchored head). | That the actions in the log were authorized, correct or safe. |
| Rows were not deleted, reordered or edited after that point, even by someone who recomputes all hashes, provided the verifier reads the genuine contract (its address is pinned out of band; see Limits). | That the log was complete or honest *before* it was anchored. A publisher who rewrites first and anchors afterwards is not detected. |
| Checkpoints themselves cannot be changed, reordered or skipped. Only the namespace's current publisher key can add one; the admin key chooses that publisher, so the admin can also get a checkpoint added by assigning a key it controls. | Anything about rows written after the last checkpoint (they are checked only for internal consistency). |
| | That the operator anchors at all. Withholding checkpoints is not detected by the contract. |

## Parts

| Path | What |
|---|---|
| `src/ReceiptAnchor.sol` | Contract (Solidity 0.8.28, about 70 lines). Admin assigns one publisher per namespace; `anchor(ns, seq, head, count)` requires `seq == latestSeq + 1`, `count > previous count`, `head != 0`; stored checkpoints are never written again; events `Anchored`, `PublisherSet`. |
| `cli/receipt_anchor.py` | CLI (Python standard library; chain calls through Foundry `cast`): `build-demo`, `check`, `deploy`, `set-publisher`, `publish`, `verify`. |
| `test/ReceiptAnchor.t.sol` | Foundry unit, fuzz and invariant tests (no external test library; a minimal cheatcode interface). |
| `tests/test_e2e.py` | Offline log-format tests and end-to-end tests against a private anvil node on loopback. |
| `run_tests.sh`, `Makefile` | One command: `make test`. Writes `evidence/test-run.txt` and `evidence/e2e-gas.json`. |
| `examples/receipts-demo.jsonl` | Five synthetic receipts in the log format. |

## Receipt log format (JSONL)

One JSON object per line, exactly these fields:

```json
{"seq":0,"ts":"2026-12-02T00:00:00Z","op_id":"op-000000","action":"shell_exec",
 "payload_sha256":"<64 hex>","prev_hash":"<64 hex>","hash":"<64 hex>"}
```

- `seq`: row index from 0.
- `op_id`: the operation id the agent used (idempotent retries reuse it).
- `payload_sha256`: sha256 of the canonical JSON of the action's payload. The payload itself is
  not in the log row and never goes on chain.
- `prev_hash`: `hash` of the previous row; 64 zeros for row 0.
- `hash`: `sha256(canonical(row without "hash"))`, where canonical is
  `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)`.

Rows are parsed strictly: a line that is not a JSON object, a repeated key inside a row (JSON
parsers disagree on which copy wins, so one value could be shown and another hashed),
`NaN`/`Infinity`, a non-integer `seq` (including `true`) or a non-string value in any other field
is rejected.

This is compatible in spirit with New4 gateway receipts (operation id, previous hash, payload
hash), not a byte-for-byte copy of their schema. An adapter for the real schema is a small
mapping step and is not part of this lab.

On chain, a namespace is `keccak256(UTF-8 bytes of name)` (for example `new4/demo-node`; the
CLI always passes the name to `cast keccak` as hex, so a name like `0x41` is not confused with
the byte it spells) and the head is the
32-byte sha256 `hash` of row `count - 1`.

## How verification reports a failure

`verify` walks the on-chain checkpoints in order and returns the first problem:

- **Careless edit** (a row changed without recomputing hashes, a row deleted, rows swapped, a
  field added): `first_bad_row` is the exact row, found by recomputing the chain.
- **Careful rewrite** (a row changed and every later hash recomputed): the chain is
  self-consistent, so the exact row cannot be named from the hashes alone. The checkpoint whose
  head no longer matches is reported with `bad_range` = the rows between the last matching
  checkpoint and that one. More frequent checkpoints give a narrower range.
- **Truncation**: the log has fewer rows than a checkpoint covers; `first_bad_row` is the first
  missing row.
- **Damage after the last checkpoint**: reported with `first_bad_row` and the reason
  `not yet anchored`.

Exit codes: `0` verified, `1` verification failed, `2` error, `3` refused (non-local RPC or
non-local chain id).

## Run it

Needs Foundry (`forge`, `anvil`, `cast`; install with `foundryup`) and Python 3.

```sh
make test            # build, Foundry tests, gas report, mutation check, end-to-end on anvil
```

Manual use against your own local anvil (keys are throwaway, created at run time). These steps
mirror what the end-to-end test does; the test, not this snippet, is what was run for the results
below.

```sh
anvil --host 127.0.0.1 --accounts 0 &                       # private local chain, id 31337
forge build
read ADDR KEY < <(cast wallet new --json | python3 -c 'import json,sys; d=json.load(sys.stdin)["data"][0]; print(d["address"], d["private_key"])')
cast rpc anvil_setBalance "$ADDR" 0xde0b6b3a7640000 --rpc-url http://127.0.0.1:8545
export RA_PRIVATE_KEY=$KEY
python3 cli/receipt_anchor.py build-demo --out /tmp/log.jsonl --n 50
python3 cli/receipt_anchor.py deploy                                    # prints the contract address
python3 cli/receipt_anchor.py set-publisher --contract <addr> --ns new4/demo-node --publisher "$ADDR"
python3 cli/receipt_anchor.py publish --contract <addr> --ns new4/demo-node --log /tmp/log.jsonl
python3 cli/receipt_anchor.py verify  --contract <addr> --ns new4/demo-node --log /tmp/log.jsonl
```

Safety guard in the CLI: every chain command refuses an RPC URL that is not plain `http` on a
loopback address, and refuses any chain id other than 31337. Both refusals have a test.

## Results of the run on 2026-12-02

All numbers below are copied from `evidence/test-run.txt` and `evidence/e2e-gas.json`, written
by `make test` on 2026-12-02 (Linux x86_64 laptop; forge, anvil and cast 1.8.4; solc 0.8.28,
optimizer on, 200 runs, EVM cancun; Python 3.14.10). Result line: `RESULT: ALL STEPS PASSED`.

**Foundry: 17/17 tests pass.**

- 13 unit tests: store and emit; wrong publisher; publisher of another namespace; unassigned
  namespace; overwrite of the same sequence; skipped sequence; sequence 0; count going backwards
  or staying equal; zero count and zero head; only admin sets publishers; publisher rotation
  keeps history and revokes the old key; unknown checkpoint; independent namespaces.
- 3 fuzz tests, 512 runs each: any sender other than the publisher is rejected; only the next
  sequence is accepted; a stored checkpoint cannot be overwritten with any payload.
- 1 invariant campaign: 128 runs, 8,192 handler calls (anchor and publisher rotation from four
  actors). The handler catches rejected anchors itself, so the "0 reverts" in the campaign
  summary holds by construction; an `afterInvariant` hook instead requires each run to have both
  accepted and rejected anchors. Three predicates: `invariant_SeqNeverGoesBackwards`,
  `invariant_NoOverwrite` (every stored checkpoint equals a ghost copy taken when it was
  accepted, and counts strictly increase), `invariant_OnlyPublisherWrites`.

**Mutation check: 5/5 mutants killed.** `run_tests.sh` copies the project, breaks one rule in
the contract and requires the Foundry suite to fail:

| Mutant | Killed by (failing tests) |
|---|---|
| publisher check removed | 6, including `invariant_OnlyPublisherWrites` |
| sequence may repeat (overwrite) | 5, including `invariant_SeqNeverGoesBackwards` |
| count check removed | 3, including `invariant_NoOverwrite` |
| anyone may set publishers | 1 (`test_OnlyAdminSetsPublisher`) |
| zero head allowed | 1 (`test_ZeroCountAndZeroHeadRejected`) |

**Python: 24/24 tests pass** (12 offline log-format and CLI tests, 12 end-to-end on a private anvil node
on a random loopback port). End-to-end scenario: 50-row log, checkpoints at 20 and 50 rows, then:

| Case | Verifier result |
|---|---|
| Untouched log | ok, 2 checkpoints, 50 rows covered |
| `op_id` of row 33 edited | fails, `first_bad_row` 33, at checkpoint 2 |
| Rows 6 and 41 edited | fails, `first_bad_row` 6 (the earlier one) |
| Row 27 rewritten and all later hashes recomputed (offline check passes) | fails at checkpoint 2, `bad_range` [20, 49] |
| Row 4 rewritten and recomputed | fails at checkpoint 1, `bad_range` [0, 19] |
| Last 5 rows removed | fails, `first_bad_row` 45 |
| 3 unanchored rows appended, one edited | fails, `first_bad_row` 51, "not yet anchored" |
| Anchor sent with a non-publisher key (53 rows, so the count rule alone would accept it) | rejected on chain with `NotPublisher`; latest sequence stays 2 |
| Broken log given to `publish` (53 rows, otherwise acceptable) | refused by the CLI before any transaction; latest sequence stays 2 |
| CLI with an RPC at a non-loopback address | exit 3, refused |
| CLI (`verify`, `publish`) against a second private loopback node that reports chain id 1 | exit 3, refused; the test fails if chain id 1 is added to the allowed set |

**Gas** (from the same run):

| Operation | Gas used | Source |
|---|---|---|
| Deploy `ReceiptAnchor` | 422,248 | anvil transaction receipt |
| `setPublisher` | 46,600 | anvil transaction receipt |
| First `anchor` in a namespace | 94,794 | anvil transaction receipt |
| Later `anchor` | 79,972 | anvil transaction receipt |
| `anchor` in Foundry tests (1,561 calls, includes rejected calls) | min 24,761 / median 29,567 / max 94,878 | `forge test --gas-report` |

Transaction gas includes the 21,000 base cost and calldata. Gas is the same for any log size:
one checkpoint costs the same for 20 rows or 20 million. The Foundry gas report prints
"Deployment Cost 0" for this contract in this run; the deploy figure above comes from anvil.
No fee in any currency is claimed: gas price depends on the network, and no public network was
used.

## Limits

- Local chain only. No testnet or mainnet deployment, no finality or reorg handling, no
  multi-chain anchoring. On a public chain a checkpoint is only as final as that chain.
- The verifier trusts the RPC node it reads from. A real third party should use their own node.
- The verifier also trusts the `--contract` address it is given. Anyone can deploy their own
  copy of the contract and anchor a rewritten log there, so the address (and its admin) must be
  published once through a channel the verifier already trusts. The CLI does not pin it.
- A careful rewrite is located to a checkpoint window, not to an exact row. There are no Merkle
  inclusion proofs.
- A compromised publisher key can append false checkpoints for rows not yet anchored; it cannot
  change earlier ones. The admin key can rotate publishers. Neither key is protected by a
  multisig or a timelock in this lab.
- The CLI passes the private key to `cast` on its command line, which is visible to other local
  processes on the same machine. Acceptable for a local lab, not for production.
- Timestamps in the log are not checked; `ts` is just hashed.
- The log format is a lab format modelled on New4 receipts, not the gateway's exact schema.
- Tests are the author's own; no independent audit. The mutation check covers five hand-picked
  mutants, not a full mutation-testing tool run.
