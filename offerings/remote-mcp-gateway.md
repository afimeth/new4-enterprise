# Remote MCP gateway with OAuth

## The problem

A team wants Claude, ChatGPT or Gemini to call a few internal tools without opening inbound ports or giving a hosted assistant a free shell. It needs to know which tools the assistant can reach and how to cut it off.

## What you get

- Cloudflare Worker MCP server: OAuth 2.1/PKCE, dynamic client registration, RFC 8414/9728 metadata.
- Sign-in gated by Cloudflare Access.
- Scope map per tool, enforced on tools/list and tools/call.
- Fixed command allowlist.
- Ed25519-signed upstream calls to the gateway.
- Recorded denial-case checks at hand-over, and a rollback / cut-off procedure.

## How it is verified at hand-over

Run each check and record the HTTP status:

1. No token: 401. Bogus token: 401 `invalid_token`.
2. Metadata documents: 200. Client registration: 201.
3. Authorize without an Access session: redirect to login.
4. Missing scope: 403 `insufficient_scope`.
5. Tool outside the allowlist: 403 `capability_denied`.
6. Upstream call with no signature, wrong key or unknown key id: 401.
7. Disable the tunnel unit and confirm calls fail.

## Evidence

Sources are on the operator's machine and private, shared on request. `REPORT` = the gateway's deploy report of 2026-11-11.

| Claim | Label | Where |
|---|---|---|
| OAuth 2.1 with PKCE S256, DCR, opaque hashed tokens (1 h access, 30 d refresh), RFC 8414/9728 metadata; owner sign-in via Cloudflare Access | DEMOED | REPORT line 8 |
| Recorded checks: no token 401, bogus token 401 invalid_token; non-allowlisted tool 403 capability_denied; missing signature / wrong key / unknown key id 401 | DEMOED | REPORT lines 31, 35 |
| Scope filter on tools/list and scope check on tools/call returning 403 insufficient_scope (no recorded denial run for this case) | IMPLEMENTED | REPORT line 19; `worker/src/index.js` lines 115-117, 136-138 |
| In Worker 0.2.0, node_exec accepted only 7 fixed command ids (identity, uptime, os_release, disk, memory, date, gpu); only `identity` appears in a recorded call | IMPLEMENTED | REPORT lines 26, 34; `backup/v0.2.0-20261112/index.js` |
| Claude.ai connector works through this Worker path | DEMOED | proof-of-work write-up, Case 1 results table |
| Separate ChatGPT path recorded in the same report (the vendor's tunnel client plus a stateless router, not this Worker): 64 tools, 3/3 nodes reachable, end-to-end 28/28 checks via a hub node | DEMOED | REPORT line 37; proof-of-work write-up, Case 1 |
| Tunnel runs as a systemd user unit on the live fabric (external reachability not tested) | VERIFIED | competency evidence pack, `evidence/verify-new4-fabric-live.json` |
| Claude.ai connector design: Ed25519-signed upstream calls with timestamp, nonce and replay cache | IMPLEMENTED | proof-of-work write-up `PROOF_OF_WORK_EN.md`, Case 1 and claims table |

## Limits

- Single-tenant: only the owner's account is authorized; Claude.ai and Gemini share one signed principal.
- The Worker path is recorded working with Claude.ai only. The real Gemini Web OAuth flow is listed as not verified. ChatGPT reached the same gateways through a different, outbound-tunnel path.
- The Worker has no automated test file.
- No latency numbers.
- In the 2026-11-11 report only one node was reachable through this gateway; other nodes needed an HTTP ingress that was not built then. Later Worker code lists more nodes; that was not re-verified for this page.

## Typical first engagement

A scoped pilot: choose a handful of tools, set scopes and the allowlist, deploy the Worker and tunnel in your Cloudflare account, run and record the checks above, test the real client flow, and write the cut-off procedure with you. Output: the deployed gateway, the check log, and a list of what was not tested. Scope, duration and price are agreed before work starts.
