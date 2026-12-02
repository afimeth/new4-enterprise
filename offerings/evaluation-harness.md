# Local-model and retrieval evaluation harness

## The problem

A team choosing between local and hosted models, or tuning retrieval, usually has impressions and no recorded runs: one model felt better, and search seems to find the right documents most of the time. The team wants small, repeatable measurements on its own tasks, each with a control, so a choice can be defended later.

## What you get

- Task set and controls agreed with you
- Measurement store (SQLite) with one row per run
- Retrieval hit@k check against a control
- Citation-verifying evaluation fixtures
- Report with sample sizes and stated limits

## How it is verified at hand-over

You can run these yourself:

1. Re-run the retrieval check on the agreed task set and compare hit@k with the stored control result.
2. Query the store read-only and confirm row counts and which columns are filled (for example, whether confidence intervals exist).
3. Run the fixture tests: a fabricated quote, a modified source and an unknown source must each be rejected, and an unanswerable question must abstain.
4. Read the report and check that every number carries its sample size.

## Evidence

| Claim | Label | Where |
|---|---|---|
| Local-model measurement store: 2,196 capability rows over 43 models and 14 tasks; 430 case-log rows; confidence intervals filled in 0 of 2,196 rows (counts re-queried 2026-12-02) | VERIFIED | private competency review, `evidence/verify-claude-duzen--measurement.json` (private, on request) |
| Retrieval (BM25) hit@5 22/25 on a 25-prompt set vs control 1/25 (0.04) | VERIFIED (stored result, not re-run in the review) | same file |
| Local SAT/Z3 benchmark: 972 of 972 cases verified from files; semantic cache median 35.3% below fresh Z3 (structural control 29.8%); 0 false merges in the T-ladder; Gauss/XOR 144/144 correct | VERIFIED | private competency review, `evidence/verify-local-builds.json` (private, on request) |
| T-ladder: subsumption (T2) recognizes all 36 V1 variants (36/36); 0 false merges; median 0.42 ms (21-48 vars) vs 25.5 ms for T4 | VERIFIED (recomputed from `exp1_rows.jsonl`) | `new4-sat-t/RESULTS.md`, `new4-sat-t/exp1_rows.jsonl` (private, on request) |
| Evidence RAG lab: extractive citations, source digest verification, abstention fixtures; 11 tests pass in the saved log; a second test file adds 10, and all 21 pass when re-run on 2026-12-02 | VERIFIED | `evidence-rag-eval-lab/evidence/local-tests.txt` (public: github.com/afimeth/evidence-rag-eval-lab) |
| On-demand model daemon: OpenAI-compatible endpoint, fetches weights from a cold store with SHA-256 verification, starts llama.cpp or whisper on request, frees VRAM after a TTL | IMPLEMENTED (test counts not re-run) | proof-of-work write-up, Case 2 (voice pipeline), Architecture (private, on request) |

## Limits

- No bootstrap confidence intervals exist in the main store. Samples are small: 25 prompts for retrieval, and in the independent benchmark table only 3 rows have n=25 (the other 13 have n=15).
- The SAT workload is small, synthetic and repetition-heavy. The T-ladder variant families were written by the same author as the ladder, on a small corpus. CaDiCaL covers 89 of 144 runs. The Gauss/XOR result holds only on XOR-structured instances and says nothing about general SAT.
- The retrieval result is a recorded result with 25 cases. In a related threshold run, 5 of 20 prompts (25%) returned empty.
- No model training or fine-tuning is offered or evidenced.
- No throughput figure is quoted here.
- Single operator, home-lab hardware, no third-party production tenant.

## Typical first engagement

A scoped pilot. First: agree a few tasks, sample sizes and controls, and set up the store. Then: run your candidate models or retrieval settings and record every run. Last: deliver the report and walk through the acceptance checks above. Scope, duration and price are agreed before work starts.
