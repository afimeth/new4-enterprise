# Agent-workflow review and hardening

An evidence-labelled review of an existing agent setup or application, followed by fixes that each ship with tests and a list of what was not checked.

## The problem

A team has an agent workflow, or a codebase that grew quickly, and it runs. The team does not know what it actually does, which of its claims are true, or what to fix first.

## What you get

- A claim-by-claim review. Each claim is labelled VERIFIED, DEMOED or IMPLEMENTED, and a separate list names the claims the evidence contradicts.
- A prioritised fix list.
- Fixes as pull requests with tests. Each PR has a "not checked" section.
- Optional: an egress policy, an acceptance gate or a citation verifier, adapted to your system.

## How it is verified at hand-over

- Every VERIFIED line names a command you can run yourself and the result that was seen.
- Each fix PR runs its tests in your CI. A fix is not called done until CI is green.
- The review lists what was not run, so you can see where it stops.
- A hand-over secret scan is part of the checklist; findings must be 0.

## Evidence

| Claim | Label | Where |
|-------|-------|-------|
| Egress policy: local model endpoints only at literal loopback with no credentials; frontier endpoints only over https to fixed hosts with no port, userinfo or query. Deno tests: 31 passed, 0 failed (run with `--no-check`, so no type-check; re-run 2026-12-02 with the same result). | VERIFIED | Private, on request |
| Acceptance gate (OSAL) requires receipts and a review covering the current sha256 of every subject path, plus a secret scan with 0 findings. 58 unittest tests pass (re-run 2026-12-02). No brick is marked runtime-accepted. | VERIFIED | Private, on request |
| Citation verifier checks exact quote equality and sha256 per cited item, key sets, status and unique document ids. Tests include fabricated quote, modified source and false abstention. 21 tests pass (11 recorded in the evidence file + 10 quality tests; all 21 re-run 2026-12-02). The quote match is whole-document, not span-level. | VERIFIED | [evidence-rag-eval-lab](https://github.com/afimeth/evidence-rag-eval-lab) (public), `evidence/local-tests.txt` |
| Local-first workbench: approval gate, case-scoped context, exact minor-unit arithmetic. Recorded deterministic evaluation on synthetic local fixtures passed 34/34, model_calls 0. | VERIFIED | [new4-base-runtime](https://github.com/afimeth/new4-base-runtime) (public), `evidence/local-eval.json` |
| Intent fence takes a non-blocking lock per intent id (fcntl flock; msvcrt on Windows) and fails closed when no lock backend exists. 416 tests run, 415 pass, 1 fails (same result on the 2026-12-02 re-run). Cross-process behaviour was not tested. | VERIFIED | Private, on request |
| Commissioned a code review of the aviation demo platform (the review was written by an AI agent, not by an independent party), then merged four fixes with green CI: EFB result conservative at high pressure; ISA-consistent speed conversion (250 kt CAS at FL350 = M 0.741 / 427 kt TAS); corrected flap and radio-altitude data. Each PR lists what was not checked. | IMPLEMENTED | Operator's written proof-of-work record; PRs private, on request |

## Limits

- The reviewer is one operator plus AI agents. This is not an independent security firm and gives no certification.
- The egress-policy repo has a Go gateway that fails `go vet`, no CI test workflow, and the type-check was skipped.
- OSAL: runtime acceptance is not demonstrated. Of the 60 CI runs on record at the 2026-11-23 scan, 21 succeeded and 39 failed; failure causes were not read.
- In the intent-fence repo, main CI failed on the latest push and the four main pushes before it, because of one parser test. A fix exists on a branch but is not on main.
- The aviation fixes are not confirmed deployed; deployment there is manual. The platform is demoed, not in airline production.
- No production tenant with third-party users yet. Work so far is at home-lab scale.

## Typical first engagement

A scoped pilot in two steps:

1. You pick one workflow or one codebase. The operator reads it, runs what can be run, and delivers the claim list with labels and the contradicted-claims list.
2. The top fixes are agreed with you and shipped as PRs with tests and "not checked" sections. If it fits, one of the optional components is adapted.

Scope, duration, price, access and data handling are agreed in writing before work starts. Private repositories are shared on request.
