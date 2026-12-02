# Command gateway for IoT devices (simulated, loopback)

A pilot that puts one gateway between agents and device commands over MQTT: a capability allowlist, argument checks, operation ids for safe retries, an offline queue with expiry, and a hash-chained receipt for each step. The lab uses simulated devices on loopback only.

## The problem

An agent turns a heater on, the acknowledgement is lost, and the retry turns it on again or leaves the caller not knowing whether it happened. A device goes offline and a stale command arrives hours later. Nothing records which commands were refused. A team wants these cases handled in one place before any real device is attached.

## What you get

- A gateway (Python) that checks each command against a per-device capability allowlist and per-command argument types and ranges, then publishes it over MQTT.
- Operation ids: a duplicate is delivered once and returns the recorded result; the same id with a different request is refused with `id_conflict`.
- A bounded per-device queue with a time limit for offline devices (`queue_full`, `expired`), resend of the same operation id after a lost acknowledgement, and an `outcome_unknown` result when no acknowledgement ever arrives, resolved if a late one comes.
- Simulated devices (relay, thermostat, a flaky sensor that drops acknowledgements) that use MQTT Last Will for presence and de-duplicate by operation id.
- A hash-chained JSONL receipt for every step, with a verifier, and a measured load run.

## How it is verified at hand-over

You can run these yourself with mosquitto and uv installed:

1. Run `make test` in `labs/iot-command-gateway`. Pass criterion: all tests pass, then three load runs exit 0.
2. Read the load-run files. Pass criterion: every submit is ok, the number of device actuations equals the number of unique operation ids, and the receipt chain verifies.
3. Send a command that is not on the allowlist and one outside the argument range. Pass criterion: both are refused, and both appear in the receipts.
4. Drop all acknowledgements for one command. Pass criterion: the result is `outcome_unknown`, the device actuated once, and nothing is resent after the attempt limit.
5. Edit, delete and re-hash a receipt row. Pass criterion: the verifier reports each.

## Evidence

All numbers below are from a run on 2026-12-02 for this catalog (Python 3.12.16, paho-mqtt 2.2.0, pytest 9.2.0, mosquitto 2.1.2, one Linux machine, loopback).

| Claim | Label | Where |
|---|---|---|
| 26 tests pass in 44.46 s against a private mosquitto broker on a random loopback port. They cover delivery with receipts, duplicate and concurrent duplicate ids (16 threads, 1 send, 1 actuation), `id_conflict`, capability and range refusals, offline queueing, expiry, the bounded queue, Last Will after a device process is killed, lost-ack retry, `outcome_unknown` with a late ack, a flaky sensor at 50% ack loss, and receipt tamper detection. | VERIFIED | [labs/iot-command-gateway](../labs/iot-command-gateway/) (`evidence/test-run.txt`) |
| Load run with 16 client threads, 12 simulated devices: 3,000 submits (2,703 unique ids, 297 duplicates), all ok, 2,703 device actuations, 0 retransmits, receipt chain of 8,418 rows verifies. 2,939.4 submits/s; latency p50 5.713 ms, p95 7.098 ms, p99 11.140 ms. Loopback on one machine; not a fleet benchmark. | VERIFIED | [labs/iot-command-gateway](../labs/iot-command-gateway/) (`evidence/load-run.json`) |
| Optimization: paho-mqtt does not set TCP_NODELAY. With one client thread, p50 latency was 82.200 ms (13.5 submits/s) without it and 0.429 ms (2,473.1 submits/s) with it set on client sockets and in the broker config. | VERIFIED | [labs/iot-command-gateway](../labs/iot-command-gateway/) (`evidence/load-run-1client.json`, `evidence/load-run-1client-nodelay-off.json`) |
| A review pass broke the first version with adversarial inputs and fixed it, with a failing test first: malformed or non-UTF-8 messages on status and ack topics stopped the gateway; a forged ack could turn a refused or expired command into ok; a non-boolean `ok` counted as success; a malformed request left its id stuck; an infinite TTL left a queue slot held forever; a restarted gateway broke the receipt chain; the receipt verifier accepted a row with a repeated key. | VERIFIED | [labs/iot-command-gateway](../labs/iot-command-gateway/) (`README.md`, `tests/`) |
| Pre-existing device work: a mixed Linux, Android and iOS reach probe with reboot-recovery receipts. This is a different system from the lab above and uses real devices. | VERIFIED | [GH/new4-mesh-proof](https://github.com/afimeth/new4-mesh-proof); see [device reach pilot](device-reach-pilot.md) |
| No other IoT protocol work (CoAP, Modbus, Zigbee) is evidenced. | stated gap | inventory keyword search, private, on request |

## Limits

- Simulated devices on loopback only. No radio, no lossy network, no real firmware, no physical actuation. No physical device was contacted for this lab.
- The broker is anonymous: no per-device credentials, TLS or topic ACLs. Any local client can publish straight to a device topic, fake a status, or acknowledge an operation in flight, so the allowlist protects only callers that go through the gateway.
- The operation ledger, the offline queue and the device-side de-duplication are in memory. A gateway restart loses the first two; a device reboot between a lost ack and the resend could actuate twice. The ledger is never pruned.
- Receipts are hash-chained, not signed or anchored. A full rewrite of the file is not detected, and cutting the tail is detected only if the head is kept elsewhere; the lab does not store it.
- No per-device command ordering. An operation in flight when its device drops offline ends as `outcome_unknown` and is not requeued.
- Load timings vary from run to run (a second run the same hour on the same machine gave 2,773.7 submits/s for the 16-thread case and 2,166.4 for one thread). The run is about one second long; long runs, broker failover and memory growth were not measured.
- Not demonstrated: real device protocols or firmware, device identity and provisioning, fleet scale, MDM.

## Typical first engagement

A scoped pilot on a device class you choose:

1. Write the capability list and argument ranges for the commands you care about.
2. Build simulated devices that fail the way yours do (offline, lost acknowledgement, slow), and run the gateway against them.
3. Hand over the gateway, the tests, the receipts and a written list of what must change before a real device is attached (broker authentication, persistence, signed receipts).

Scope, duration and price are agreed before work starts.

Out of scope: attaching production devices, safety-critical actuation, and any uptime guarantee.
