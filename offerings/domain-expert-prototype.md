# Domain-expert prototype sprint

## The problem

A domain expert knows the field but has no engineering team. They need a working demo that stakeholders can inspect, and an honest list of what is real and what is not.

## What you get

- Environment set-up for the domain expert: repository, CI, hosting accounts.
- Demo platform with synthetic data, clearly labelled.
- CI with tests on core logic.
- Written review listing what is demo-only or not yet real.

## How it is verified at hand-over

1. Run the tests offline from a clean checkout; the count is of unique tests.
2. Open CI and confirm the latest runs are green.
3. Request the site: home and health return 200, the app redirects to login.
4. Compare the review's "not real" list with the demo. Every data set is labelled synthetic or demo.

## Evidence

| Claim | Label | Where |
|-------|-------|-------|
| Aviation safety demo platform with synthetic flight data, built with a non-technical co-founder; the domain requirements are a commercial airline pilot's requirements (owner-reported). Rust backend at the 2026-11-23 review (snapshot of 2026-11-10): 6,379 lines in 18 files, 14 unique tests passing offline. The upstream main branch on 2026-11-28 has 23 Rust files and 7,892 lines with 28 test functions (counted, not run for this catalog). Content is labelled synthetic or demo. Demoed only, not in airline production. | DEMOED | private, shared on request |
| Live site behind authentication: home and health return 200, app redirects to login (HTTP check 2026-11-28). Release pipeline reruns tests, checks health, built to restore the previous release on failure. | DEMOED | live demo site; URL and a demo login shared on request |
| Co-founder collaboration on the upstream repo: 56 of 77 commits on main from the co-founder's account (local clone, last commit 2026-11-28); the owner's separate fork has 11 commits. | VERIFIED | private, shared on request |
| Farket (Android dating-quiz app, public beta) backend: 31 pgTAP test files with 300 planned tests; one Android unit test file (4 tests, not run in CI); latest 2 CI runs success. | VERIFIED | https://github.com/afimeth/farket |
| Review, then four fix PRs merged on 2026-11-27/28 (CI reported green); deployment of these fixes not confirmed. | IMPLEMENTED | private, shared on request |

## Limits

- Demoed, not in airline production. Data is synthetic. Requirements are a commercial airline pilot's requirements, owner-reported; no written sign-off or customer acceptance.
- The live site runs a Node server and JS worker, not the Rust backend.
- Large Rust modules have no tests (X-Plane UDP codec, FDM hub, QAR, DSL). Open items recorded in a 2026-11 code review (review notes shared on request, not re-checked here) include: the DSL evaluator is a stub, the "3-node cluster" is not real, and storage is a single file, not a database.
- Onboarding: one case, and the operator carried the tooling. Remote set-up of a non-technical co-founder's environment is owner-reported only.
- Farket: pgTAP not run locally; no user or revenue evidence.
- Rollback has never been seen firing. Single operator; no third-party production tenant.

## Typical first engagement

First: agree a narrow slice of the domain, set up repository, CI and hosting, list the synthetic data needed. Then: build the slice with the domain expert, with tests on the core rules. Last: run the hand-over checks and deliver the "what is real, what is not" review. Scope, duration and price are agreed before work starts.
