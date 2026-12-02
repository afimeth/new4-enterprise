# New4 Enterprise

New4 is a vendor-neutral environment for running AI agents (Claude, ChatGPT, Gemini, local models)
against real machines under explicit limits: scoped credentials, an operation id on every change,
and a hash-chained receipt for every action.

This repository is a catalog of scoped services and deployable components that a company can
engage the New4 operator for today. It is offered by a one-person company founded in Türkiye on
2026-11-30. GitHub: [afimeth](https://github.com/afimeth). Site: [n4u.tech](https://n4u.tech).

This catalog is not the "New4 Enterprise" product tier that n4u.tech lists as a long-term roadmap
item. Nothing here is a released, self-serve product. Each offering is a pilot delivered by the
operator, built on the components and evidence listed below.

Türkçe özet: [README.tr.md](README.tr.md).

## In two minutes

- **What you can buy:** one of the nine scoped pilots in the catalog below. Each one has a fixed
  list of deliverables and a list of checks you run yourself at hand-over.
- **How it is verified:** every factual statement carries a label (VERIFIED, DEMOED, IMPLEMENTED)
  and a source. The index is [EVIDENCE.md](EVIDENCE.md). Private sources are opened read-only on
  request.
- **What the limits are:** one operator, home-lab scale, no production tenant with third-party
  users, no independent security review, no certification, no SLA. See
  [Honest limits](#honest-limits).
- **How an engagement runs:** discovery, scoped pilot, written acceptance criteria, hand-over.
  See [ENGAGEMENT.md](ENGAGEMENT.md). Prices are quoted per scope; none are listed here.

## Catalog

| # | Offering | What you get | Strongest evidence |
|---|----------|--------------|--------------------|
| 1 | [Agent control plane with receipts](offerings/agent-control-plane.md) | A per-machine gateway that agent actions go through: scoped credentials, operation ids, hash-chained receipts, a health check | 266/266 Node tests on the product repo (re-run 2026-12-02); one live node's receipt chain re-checked on 2026-12-02: 5,182 rows, 0 broken links (VERIFIED) |
| 2 | [Remote MCP gateway with OAuth](offerings/remote-mcp-gateway.md) | A Cloudflare Worker MCP endpoint so a hosted assistant reaches your tools with OAuth 2.1 + PKCE, a tool allowlist and signed upstream calls | Token, allowlist and signature denials recorded at deploy (DEMOED). Shown with Claude.ai; the Gemini flow is not verified |
| 3 | [Reliable job and transaction backends for agent workflows](offerings/reliable-agent-backends.md) | Idempotent, crash-aware job or transfer paths: idempotency keys, outbox, HOLD-on-uncertainty recovery, DAG validation | Four public labs with 16, 17, 10 and 15 tests passing (VERIFIED, re-run 2026-12-02) |
| 4 | [Agent-workflow review and hardening](offerings/review-and-hardening.md) | An evidence-labelled review of an existing agent workflow or application, then fixes with tests | Egress policy (31 tests), acceptance gate with sha256 review coverage (58 tests), citation verifier (21 tests) (VERIFIED, re-run 2026-12-02) |
| 5 | [Mixed-device agent reach pilot (Linux, Android, iOS)](offerings/device-reach-pilot.md) | One probe that runs an operation per device capability and writes receipts; reboot-recovery measurement | 11/11 capabilities at baseline; 7/11 after a cold reboot; 11/11 after one service fix and one manual USB step (VERIFIED, public receipts written by the probe itself) |
| 6 | [Domain-expert prototype sprint](offerings/domain-expert-prototype.md) | A working demo platform built with your non-technical domain expert, with CI and a written review | Aviation safety demo platform with a login-gated live site and tests on its Rust backend (DEMOED, not in airline production) |
| 7 | [Local-model and retrieval evaluation harness](offerings/evaluation-harness.md) | A measurement store and repeatable checks for local models and retrieval, with controls | 2,196 capability rows over 43 models; retrieval hit@5 22/25 vs control 1/25; SAT cache benchmark 972/972 verified (VERIFIED, small samples) |
| 8 | [On-chain anchoring of agent receipts (local-chain pilot)](offerings/onchain-receipt-anchoring.md) | A small contract plus a command line tool that anchors the head of a receipt log on an EVM chain and checks a log against it, with a written statement of what that proves | [Lab](labs/receipt-anchor/): Foundry 17/17, Python 24/24, 5/5 hand-picked mutants caught, all on a private local chain (VERIFIED, run 2026-12-02; no public network) |
| 9 | [Command gateway for IoT devices (simulated)](offerings/iot-command-gateway.md) | A gateway over MQTT with a capability allowlist, operation ids, an offline queue with expiry and hash-chained receipts, tested against simulated devices | [Lab](labs/iot-command-gateway/): 26 tests pass; 16-thread load run 3,000 submits ok, actuations = unique ids, 8,418-row chain verifies (VERIFIED, run 2026-12-02; loopback, no physical device) |

Each offering file in `offerings/` lists the problem, what is delivered, how it is verified at
hand-over, the evidence it rests on, and its limits.

## Labs in this repo

Two runnable labs sit next to the catalog. Each has a README, a one-command test run and the
evidence files that run wrote.

- [labs/receipt-anchor](labs/receipt-anchor/): offering 8. Foundry and Python tests on a private
  local chain. It never contacts a public network.
- [labs/iot-command-gateway](labs/iot-command-gateway/): offering 9. Pytest and load runs against
  simulated devices and a private broker on loopback. It never contacts a physical device.

Both are lab-scale, written and reviewed by the operator and AI agents, and have no independent
audit.

## Evidence labels

| Label | Meaning |
|-------|---------|
| VERIFIED | A test run, receipt or log was seen and re-checked by the operator or an AI agent. Not an independent audit. |
| DEMOED | Shown working in a recorded demo or deploy report; not re-run for this catalog. |
| IMPLEMENTED | Code exists and was read; it was not seen running for this catalog. |

Statements from the operator that no file supports are left out or marked owner-reported. The full
list is in [EVIDENCE.md](EVIDENCE.md).

## Honest limits

- **Single operator.** One person does discovery, build and hand-over, working with AI agents.
  There is no team, no on-call rotation and no SLA.
- **Home-lab scale.** All live systems run on the operator's own machines. There is no production
  tenant with third-party users yet, and no customer has signed an acceptance.
- **Receipts are hash-chained, not signed.** Edits inside a chain are detected. Someone with write
  access to a node's log can rebuild that node's whole chain. Receipts are self-generated.
- **No independent security review.** Reviews so far were done by the operator and by AI agents.
  There is no certification of any kind.
- **The aviation platform is demoed, not in airline production.** Its data is synthetic.
- **Offerings 8 and 9 are lab-only.** The anchoring lab has run on a private local chain only: no
  testnet, no mainnet, no audit, no funds. The IoT lab has run against simulated devices on
  loopback only: no physical device, no radio, no device firmware.
- **Not demonstrated:** enterprise IT administration, MDM, fleet automation at company scale,
  model training or fine-tuning, enterprise SSO, multi-tenant identity, throughput SLOs.
- **Product core is young.** The private product repo's first commit is 2026-11-21. Strict mode,
  the default for new installs, has no live track record yet: its evidence is code and a clean-node
  acceptance run. The live receipt figures come from an earlier deployment that is not a build of
  the current repo commit.

## Private repositories and live demos

Several evidence repositories are private. They are shared on request, read-only, for the scope of
an evaluation. A live demo of the gateway, receipts and MCP path can be arranged the same way.
Ask through GitHub ([afimeth](https://github.com/afimeth)) or through the contact link on
[n4u.tech](https://n4u.tech).

## Files

- [EVIDENCE.md](EVIDENCE.md): claim, label, where it lives
- [ENGAGEMENT.md](ENGAGEMENT.md): how an engagement runs
- [SECURITY.md](SECURITY.md): how agent actions are constrained and audited
- [LICENSE-NOTE.md](LICENSE-NOTE.md): licensing of New4 and of this catalog
- [README.tr.md](README.tr.md): Turkish summary of this page
- [offerings/](offerings/): one file per offering
- [labs/](labs/): the two runnable labs
