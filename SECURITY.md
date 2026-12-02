# Security: how agent actions are constrained and audited

This describes the New4 gateway design and its known limits. It is not a certification and not the result of an independent audit. Labels are explained in the [README](README.md#evidence-labels).

## Constraints on agent actions

- **One door per machine.** Each machine runs a local gateway that binds to loopback by default.
  The design routes agent actions through it. (IMPLEMENTED)
- **Scoped credentials.** Each credential is bound to one node and one realm, can expire, rotate and
  be revoked. Revocations go to an append-only, hash-chained log; if that log cannot be read the
  gateway refuses requests (fail closed). (IMPLEMENTED)
- **Signed requests.** Signatures cover method, path, body hash, timestamp, nonce, audience and
  realm. Old, future-dated and replayed requests are refused. All auth refusals return the same 401
  body; the reason goes only to the receipt. (IMPLEMENTED)
- **Timing-safe token comparison** in the app server and gateway. Code read; no dedicated test. (IMPLEMENTED)
- **Shell is not open by default.** In strict mode, the default for new installs, a shell command
  needs a scoped capability or a single-use owner approval. Receipts store a sha256 of the command,
  not the raw command. Strict mode has no live track record yet; its evidence is code and a
  clean-node acceptance run. (IMPLEMENTED)
- **Desktop input is fenced.** Input is off until enabled per surface, needs an exclusive lease and a
  fresh screenshot; path escapes and sensitive paths are denied. (IMPLEMENTED)
- **Remote MCP access** uses OAuth 2.1 with PKCE, a tool allowlist and signed upstream calls; token,
  allowlist and signature denials were recorded at deploy. (DEMOED) Scopes are checked on listing
  and on calling in the code; no denial run is recorded for a missing scope. (IMPLEMENTED)
- **Model egress policy** (closed-circuit runtime): local endpoints only at literal loopback, frontier
  endpoints only over https to fixed hosts. 31 tests pass; this lives in a separate private
  repository, not in the gateway. (VERIFIED)

## Audit

- **Operation ids.** Every state-changing call carries one. A reused id with different arguments is
  refused; an intent without a recorded result is reported as `outcome_unknown` so the caller reads
  the receipt instead of retrying. (IMPLEMENTED)
- **Hash-chained receipts.** Every action writes a receipt linked to the previous one by sha256. A
  re-check of one live node's log on 2026-12-02 found 5,182 rows with 0 broken links, 0 sequence
  gaps and 0 row-hash mismatches (4,208 rows at the 2026-11-23 review). (VERIFIED)

## Known limits

- Receipts are **not signed** and not anchored outside the node. Edits inside a chain are detected;
  a party with write access who rebuilds the whole chain is not.
- Receipts are self-generated. No independent party has verified them.
- The remote MCP gateway authorizes one owner account. Per-customer identity and multi-tenant
  separation are not demonstrated.
- The CI secret scan checks a fixed list of patterns; it is not a full secret-detection product.
- Approval of deploys and privileged changes is a process step. The one approval enforced in code
  is the single-use owner approval for shell in strict mode, and it is local trust: anyone running
  as the gateway user can approve their own request.
- No external port scan has confirmed the "no inbound port" design of the outbound tunnel path.

## Review status

- **Done:** self-review by the operator; adversarial review findings from AI agents, recorded in the
  product repo's decision log; evidence re-check of the operator's repositories by AI agents.
- **Not done:** independent third-party security review or penetration test; any certification.

## Reporting a problem

Open an issue on GitHub ([afimeth](https://github.com/afimeth)) without exploit details and ask for a
private channel, or use the contact link on [n4u.tech](https://n4u.tech).
