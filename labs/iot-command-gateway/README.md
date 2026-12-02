# iot-command-gateway (lab)

The New4 control idea applied to a device fleet. Clients send device commands to the
gateway, not straight to a device. (The lab broker has no authentication, so any local MQTT
client could still publish to a device topic directly; see Limits.) The gateway:

- checks a **per-device capability allowlist** (unknown device or command: rejected);
- checks **argument types and ranges** per command (for example, a thermostat target outside 10 to 28 °C is rejected);
- gives every command an **operation id**. A retried op id is delivered once and returns the
  recorded result. The same op id with a different request is refused (`id_conflict`);
- holds commands for an **offline device** in a bounded per-device queue with a time-to-live.
  A full queue rejects (`queue_full`). The TTL must be finite, positive and at most `max_ttl`
  (default 3600 s). An expired command is receipted as `expired` and is never delivered;
- **retransmits the same op id** when an ack is lost. The device keeps results per op id,
  so a retransmission is acked again with no second actuation. If no ack arrives
  after `max_attempts`, the result is `outcome_unknown` ("inspect, do not retry"), not
  "failed", because the device may have acted. A late ack still resolves it. An ack is accepted
  only for an op that was actually sent; an ack for a rejected, queued or expired op is
  receipted as `unexpected_ack` and changes nothing;
- treats every incoming MQTT message as untrusted: malformed status or ack payloads are
  receipted (`malformed_status`, `malformed_ack`) and can not stop the gateway's MQTT loop.
  A malformed request (non-object args, non-string device or command) is rejected
  (`invalid_request` / `invalid_args`) instead of leaving its op id stuck;
- writes a **hash-chained receipt** row for each step (intent, rejected, queued,
  dequeued, sent, ack, expired, outcome_unknown, replay, id_conflict, presence).
  `verify()` recomputes every link and parses rows strictly (a repeated key, `NaN`/`Infinity`
  or a non-object line fails). Reopening an existing receipt file continues its chain.
  `ReceiptLog.head()` gives `(seq, hash)`; `verify(path, head=...)` also detects a cut tail.

**Everything here is simulated. No physical device was contacted or driven in this lab.**
The devices are Python MQTT clients on the same machine: a relay, a thermostat with bounds,
and a sensor that drops acks at random. They talk to a private `mosquitto` broker that the test
harness starts on `127.0.0.1` with a random port, anonymous clients allowed and no persistence.
One test runs a device as a separate OS process and kills it with SIGKILL to check that the
broker's Last Will marks it offline.

## Layout

| Path | What |
|------|------|
| `iotgw/gateway.py` | Gateway: op-id ledger, allowlist and range checks, offline queue with TTL, delivery with retransmit, receipts |
| `iotgw/devices.py` | Simulated devices (Relay, Thermostat, FlakySensor): Last Will, per-op-id dedupe, ack dropping |
| `iotgw/receipts.py` | Hash-chained JSONL receipt log and verifier |
| `iotgw/policy.py` | Allowlist templates per device kind |
| `iotgw/harness.py` | Starts the private loopback mosquitto; TCP_NODELAY helper |
| `tests/test_gateway.py` | 15 tests (behaviour) |
| `tests/test_adversarial.py` | 11 tests from the adversarial review (forged and malformed traffic, TTL, receipt chain) |
| `loadrun.py` | Small loopback load run |
| `run_tests.sh` / `make test` | One command: tests + load runs, writes `evidence/` |

## Run

Requires `mosquitto` on PATH and `uv` (it creates `.venv` from `requirements.txt`).

```
make test        # same as ./run_tests.sh
```

It writes `evidence/test-run.txt` (tool versions, pytest output, load output) and
`evidence/load-run.json`, `evidence/load-run-1client.json`,
`evidence/load-run-1client-nodelay-off.json`. Paths in the evidence are rewritten to
relative ones; no hostname is recorded.

## Results of the run on 2026-12-02

The numbers below are from the evidence files written by `./run_tests.sh` (run started
2026-12-02T06:09:57Z) after the adversarial review fixes. Timings vary between runs: a run on a
fresh copy of the lab earlier the same hour gave 2773.7 submits/s (16 threads) and 2166.4
submits/s (1 thread) with the same counts.

Environment from `evidence/test-run.txt`: Linux x86_64, Intel i7-12650H (16 threads),
Python 3.12.16, paho-mqtt 2.2.0, pytest 9.2.0, mosquitto 2.1.2.

**Tests: 26 passed in 44.46 s** (`evidence/test-run.txt`).

| Test | What it shows |
|------|---------------|
| `test_command_delivered_acked_and_receipted` | intent, sent, ack rows; chain verifies |
| `test_duplicate_op_id_is_delivered_once_and_returns_recorded_result` | second submit replays; 1 send, 1 actuation |
| `test_concurrent_duplicates_of_one_op_id_actuate_once` | 16 threads, same op id: 1 send, 1 actuation |
| `test_same_op_id_with_different_request_is_refused` | `id_conflict`; device state unchanged |
| `test_command_outside_allowlist_is_rejected_and_receipted` | `capability_denied` for an unlisted command and an unknown device; device never sees it; the rejection is receipted |
| `test_out_of_range_and_malformed_values_are_rejected` | 40, 9.99, string, bool, extra key, missing key rejected; 10 and 28 accepted |
| `test_offline_device_gets_queued_command_once_when_back` | queued once even when retried while offline; delivered once on return |
| `test_offline_command_expires_and_is_never_delivered` | TTL 0.3 s: `expired`; the device that comes back never sees it |
| `test_offline_queue_is_bounded` | queue limit 2: the third command is rejected `queue_full` |
| `test_crashed_device_is_marked_offline_by_last_will` | device process SIGKILLed; the broker's Last Will marks it offline; the next command is queued and delivered to the replacement |
| `test_lost_ack_is_retried_without_double_actuation` | first ack dropped: 2 sends, 1 ack, 1 actuation |
| `test_no_ack_at_all_gives_outcome_unknown_and_late_ack_resolves` | all acks dropped: `outcome_unknown` while the device did actuate; a retry does not resend; a late ack resolves it to `ok` |
| `test_flaky_sensor_each_op_handled_once` | 50 % ack loss, 20 reads: each op read exactly once despite retransmits |
| `test_receipt_chain_verifies` | chain verifies after mixed traffic |
| `test_receipt_chain_detects_edit_deletion_and_rehash` | edited row (hash mismatch), deleted row (sequence gap), forged row with recomputed own hash (broken link at the next row) are all detected |
| `test_garbage_on_status_and_ack_topics_does_not_kill_gateway` | non-UTF-8 status and acks with list/object op ids from a rogue client; the gateway still delivers the next command |
| `test_malformed_command_does_not_kill_device` | commands with missing fields, a list op id and missing args; the device still handles the next command |
| `test_ack_for_rejected_or_expired_op_does_not_flip_it_to_ok` | a forged ack for a denied and for an expired op: both stay as they were, no `ack` row |
| `test_ack_with_non_bool_ok_is_malformed` | `"ok": "false"` (a truthy string) is receipted as malformed, not read as success |
| `test_malformed_request_is_rejected_not_stuck` | list args, `None` args, list device, list command: rejected at once, replay also rejected, device never sees them |
| `test_ttl_must_be_finite_positive_and_capped` | TTL inf, NaN, -1, 0 and 1e9 rejected `invalid_ttl`; 60 accepted with `max_ttl=60` |
| `test_full_queue_reason_is_queue_full` | the rejection reason is `queue_full` |
| `test_replay_wait_uses_the_recorded_ttl` | a replay without a TTL waits for the op's own TTL (8 s), not `default_ttl` |
| `test_reopened_receipt_log_continues_the_chain` | a second `ReceiptLog` on the same file continues the chain; the file verifies |
| `test_tail_truncation_is_detected_against_a_kept_head` | the last 2 rows cut: plain `verify()` still passes (documented limit); `verify(head=...)` fails |
| `test_duplicate_key_or_unreadable_row_fails_verify` | a row with `kind` twice (parsers disagree on which copy wins) fails `verify()`; a non-JSON line, a non-object line and `NaN` are reported as unreadable instead of raising |

**Load run (loopback measurement, one machine, not a network or fleet benchmark).**
12 simulated devices (8 relays, 4 thermostats). 10 % of submits reuse an earlier op id with
the same request. Latency is the time for one `submit()` call: checks, publish, device handling,
ack and receipts.

| Run (file) | Submits | Throughput | p50 | p95 | p99 | Result |
|------------|---------|-----------|-----|-----|-----|--------|
| 16 client threads, `load-run.json` | 3000 (2703 unique op ids) | 2939.4 submits/s | 5.713 ms | 7.098 ms | 11.140 ms | 3000 ok, 2703 actuations = unique ops, 0 retransmits, chain of 8418 rows verifies |
| 1 client thread, `load-run-1client.json` | 300 (269 unique) | 2473.1 submits/s | 0.429 ms | 0.572 ms | 0.756 ms | 300 ok, 269 actuations = unique ops |
| 1 client thread, TCP_NODELAY off, `load-run-1client-nodelay-off.json` | 300 (269 unique) | 13.5 submits/s | 82.200 ms | 83.951 ms | 84.112 ms | 300 ok, 269 actuations = unique ops |

Optimization found in this run: paho-mqtt does not set `TCP_NODELAY`. Without it, each small
publish/ack exchange waits on Nagle plus delayed ACK, and a sequential command took about 82 ms
on loopback (p50 82.200 ms, against 0.429 ms with it set). The harness now sets `TCP_NODELAY` on every client socket and in the broker config
(`set_tcp_nodelay true`). The last row reproduces the old behaviour (`IOTGW_NODELAY=0`) so the
difference can be measured again.

## Limits

- **Simulated devices only, on loopback.** No radio, no lossy network, no real device firmware,
  no physical actuation. The numbers are for one Python process (gateway plus 12 device clients)
  talking to a local broker. They say nothing about a real fleet.
- **The ledger and the offline queue live in memory.** A gateway restart loses them. A durable
  store (as in the New4 gateway) is not part of this lab. The op-id ledger (gateway) and the
  per-op-id result map (device) are never pruned, so memory grows with the number of op ids.
- **Device-side dedupe is in memory too.** A device that reboots between a lost ack and the
  retransmit would actuate again. Real devices need a persisted last-op-id or idempotent commands.
- **No authentication on the broker.** It is anonymous on loopback. Any local MQTT client can
  publish a command straight to a device topic (bypassing the allowlist), fake a device's
  status, or send acks. The gateway survives malformed traffic and ignores acks for ops it never
  sent, but it can not tell a forged well-formed ack for an in-flight op from a real one. A
  deployment needs per-device credentials or client certificates, TLS, and broker ACLs that let
  only the gateway publish commands and limit each device to its own topics.
- **Receipts are chained, not signed.** A writer that rewrites the whole file is not detected.
  Deleting the last rows leaves a valid chain unless `verify()` is given a head `(seq, hash)`
  kept somewhere else; the lab exposes `head()` but does not store it anywhere.
- **Command ordering per device is not enforced.** Queued commands are dispatched concurrently
  when the device comes back.
- **The load run is small** (3000 submits, about 1 s). Long runs, broker failover and memory
  growth were not measured.
