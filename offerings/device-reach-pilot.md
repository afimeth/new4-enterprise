# Mixed-device agent reach pilot (Linux, Android, iOS)

A lab-scale pilot that gives agents bounded reach to a small mixed set of Linux, Android and iOS devices and measures, with receipts, what still works after a cold reboot.

## The problem

A team wants agents to operate a handful of test devices: a few Linux machines, an Android phone, an iPhone. It does not know which of them come back by themselves after a power cycle, and it does not want an agent tapping a screen without limits or a record.

## What you get

- A capability probe that runs one real operation per device capability.
- Timestamped JSON receipts with masked device identifiers.
- A cold-reboot recovery measurement, with root-cause notes for each failure.
- Fixes for failures that can be fixed; written limits for the rest.

## How it is verified at hand-over

You can run these yourself:

1. Run the probe once on a healthy mesh. Pass criterion: every capability reports ok in the receipt, and each receipt has a start and finish time.
2. Cold-reboot one device. Run the probe at fixed intervals. Pass criterion: a receipt series that shows which capabilities return, and when.
3. Read the receipts for leaks. Pass criterion: serial numbers appear only as hashes, and no IPv4 addresses or home paths appear in error strings.
4. For agent input to a device: confirm it is refused while input is off, refused without a fresh screenshot, and refused while another lease is active.

## Evidence

| Claim | Label | Where |
|---|---|---|
| The probe runs a real operation per device capability (SSH with sudo, adb shell, an iPhone screenshot; the local-inference check only lists models) and writes a timestamped JSON receipt; baseline receipt is ok 11 of 11. | VERIFIED | `new4-mesh-proof/receipts/20261119T074310Z-baseline.json` (public repo `afimeth/new4-mesh-proof`) |
| Cold-reboot recovery: early 7/11 (T+44s), T+2m 8/11, T+3m and T+4m 9/11; after a service-unit fix 10/11; after one USB adb step 11/11; a second reboot of the same Linux node gave 11/11 with no human action. Rebooted: one Linux node, the Android phone and the TV box. | VERIFIED | `new4-mesh-proof/receipts/` (8 receipts; each `summary` read); `new4-mesh-proof/README.md` (Experiment F2) |
| The health tool hashes serial numbers with sha1 and scrubs IPv4 addresses and home paths from error strings; `bin/new4-health` is 124 lines. | VERIFIED | private evidence pack, `evidence/verify-new4-mesh-proof.json` (on request); the script is in the public repo |
| The fabric services run as systemd user units; router unit tests pass 29/29. | VERIFIED | private evidence pack, `evidence/verify-new4-fabric-live.json` (on request) |
| Android router tools (status, capture, UI tree, lease, input, app launch) on two allowlisted ADB devices; bounded actions; a transport timeout returns an unknown outcome instead of a retry. Primary hub only. | IMPLEMENTED | proof-of-work write-up, Case 1, Android extension (private, on request) |
| Desktop input needs a per-client tool allowlist, input enabled per surface, a fresh screenshot and an exclusive 5 to 60 s lease; path escapes and sensitive paths are denied. | IMPLEMENTED | proof-of-work write-up, Case 1, Architecture (private, on request); gateway `realmdoor.mjs` returns `input_disabled` and `surface_locked` |

## Limits

- Operator's own home devices only; one reboot pair; not fleet scale.
- Enterprise IT administration, MDM and fleet automation are not demonstrated.
- The Android 10 phone did not recover without a USB step. This is documented, not fixed.
- The probe repository has no tests and no CI. Receipts are self-reported by the probe script, and the iPhone tunnel's systemd unit is not in the repository.
- The Android router tools were deployed on one hub only.
- Hashing short serials is weak masking, and device node names are not masked.
- This is not model sharding, and throughput is not measured.

## Typical first engagement

A scoped pilot on a small device set you choose:

1. Inventory the devices, write the capability list, run a baseline probe.
2. Cold-reboot each device and record the recovery series.
3. Fix what is fixable, document the rest, and hand over the receipts and a short root-cause report.

Scope, duration and price are agreed before work starts.

Out of scope: production fleets, MDM rollout, and any uptime guarantee.
