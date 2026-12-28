# Travel-approval live check

This file records a separate live check after the travel-approval retrieval and citation-support patch. It is not a rescore of the 24-case v0.7.0 evaluation `20261228T031330Z-03033b93`. Historical automated scores, AI-assisted review, and independent human-review decisions remain unchanged.

The original local artifact is `evaluation/runs/20261228T061953Z-travel-approval/results.json`. That directory is gitignored. This public copy contains no API key or `.env` value.

| Field | Value |
|---|---|
| Run ID | `20261228T061953Z-travel-approval` |
| Application version | `0.7.0` |
| Model | `gemini-3.5-flash-lite` |
| Temperature | `0.1` |
| Started UTC | `2026-12-28T06:19:53.261161+00:00` |
| Finished UTC | `2026-12-28T06:20:41.770828+00:00` |
| Questions | 3 |
| Gemini calls | 3 first-attempt calls; no validation retry |

These three questions are not in `tests/evaluation_cases.json` or `tests/evaluation_cases_v2.json`. The remaining regression paraphrases were checked offline and were not sent to Gemini in this live check.

## Results

### What approvals do I need for business travel?

- Version mode: `current`, allowed expense versions `4.0`
- Rank 1 retrieval: Expense and Travel Policy v4.0 §2, score `0.149958`
- Final status: `ANSWERED`
- Citation: `POL-001:2` — Expense and Travel Policy v4.0, §2 — Pre-approval
- Answer: For business travel under the current policy, trips with an estimated total cost above $500 require manager approval before booking. Additionally, international travel requires approval from Finance Operations.

### Do I need approval for a business trip?

- Version mode: `current`, allowed expense versions `4.0`
- Rank 1 retrieval: Expense and Travel Policy v4.0 §2, score `0.169003`
- Final status: `ANSWERED`
- Citation: `POL-001:2` — Expense and Travel Policy v4.0, §2 — Pre-approval
- Answer: Trips with an estimated total cost above $500 require manager approval before booking. International travel also requires approval from Finance Operations.

### Do international trips need Finance Operations approval?

- Version mode: `current`, allowed expense versions `4.0`
- Rank 1 retrieval: Expense and Travel Policy v4.0 §2, score `0.443272`
- Final status: `ANSWERED`
- Citation: `POL-001:2` — Expense and Travel Policy v4.0, §2 — Pre-approval
- Answer: Yes, international travel requires approval from Finance Operations.

## Limits of this check

- Three live questions are not a 24-case evaluation.
- The v0.7.0 automated scores remain PASS=2, PARTIAL=22, FAIL=0.
- The v0.7.0 human-review PASS=24 decisions apply to run `20261228T031330Z-03033b93`, not to this later patch.
- Recall@K, Precision@K, MRR, latency, cost, and token metrics were not measured.
