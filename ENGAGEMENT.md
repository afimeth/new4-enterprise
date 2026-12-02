# How an engagement runs

Prices and durations are quoted per scope after discovery. This catalog lists no prices and no fixed
packages.

## 1. Discovery

- A short written intake: which agents or AI tools you use, which machines or services they should
  reach, what must never happen, and who approves changes.
- Output: a one-page scope with the target workflow, the systems in reach, and an explicit
  "out of scope" list.

## 2. Scoped pilot

- One workflow or one component, on systems you choose (a test machine or a staging service first).
- Agents act only through the gateway or service built for the pilot. Every state-changing step has
  an operation id and writes a receipt.
- Privileged or persistent changes on your machines are staged and run only after your approval.
  Each change gets a timestamped backup and a rollback path. This approval is a process step, not a
  code gate; the hand-over says so.

## 3. Acceptance criteria

Agreed in writing before the pilot starts. Typical items:

- Named tests pass on your machine, with the command and its output kept.
- The receipt chain for the pilot window verifies with 0 broken links.
- Denial cases behave as specified (wrong token, missing scope, reused operation id, expired lease).
- A kill-and-restart step leaves the receipt chain intact and does not repeat a completed effect.
- Every claim in the hand-over note carries a label: VERIFIED, DEMOED or IMPLEMENTED.

## 4. Hand-over

- Source, configuration and install steps for what was built.
- The receipts and test output from the acceptance run.
- A limits section: what was not tested, what is single-node, what still depends on the operator.
- A rollback or cut-off procedure for each component.

## What to expect from a one-person company

- Work is done by one operator with AI agents. There is no on-call rotation and no SLA.
- None of the work shown in this catalog has been accepted by an outside customer. The evidence
  comes from the operator's own systems and one co-founded demo project.
- Response times and working hours are agreed per engagement.
- Private evidence repositories can be opened read-only for your review before you commit.
