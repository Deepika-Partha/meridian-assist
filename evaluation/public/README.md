# Public evaluation evidence

This directory is the sanitized evaluation package for a public repository.

Original local run artifacts remain under `evaluation/runs/<run_id>/`. Those directories are ignored by Git and were not modified when this package was created.

The JSON and Markdown files named for a run ID are derived copies of the original local artifacts. They preserve the original questions, assistant responses, statuses, citations, automated scores, run IDs, and application versions. They are not new evaluation runs.

This package does not contain API keys or `.env` values. Automated scores do not replace AI-assisted semantic review or independent human review.

## Contents

- [Dataset versions](datasets.json)
- [Methodology](methodology.md)
- [Baseline summary](baseline-summary.md)
- [Smoke and retest summaries](other-runs.md)
- [Local artifact hashes](artifact-hashes.json)
- [Baseline responses](baseline-20261228T024324Z-4c19f9aa-results.json)
- [Baseline report](baseline-20261228T024324Z-4c19f9aa-report.md)
- [v0.6.0 retest responses](retest-v060-20261228T025713Z-e86314e9-results.json)
- [v0.6.0 retest report](retest-v060-20261228T025713Z-e86314e9-report.md)
- [v0.7.0 retest responses](retest-v070-20261228T031330Z-03033b93-results.json)
- [v0.7.0 retest report](retest-v070-20261228T031330Z-03033b93-report.md)
- [Travel-approval live check](travel-approval-live-check-20261228T061953Z.md)

## Review records

- Automated scores are preserved in the derived response copies.
- AI-assisted semantic review of the v0.7.0 run is in `docs/16-V070-SEMANTIC-REVIEW.md`.
- Independent human review of the v0.7.0 run is recorded in `docs/17-V070-HUMAN-REVIEW-WORKSHEET.md`. All 24 cases are `PASS`. Automated scores remain PASS=2, PARTIAL=22, FAIL=0.

## Reproduction

Offline scoring can be repeated with a mock-response file:

```bash
python scripts/evaluate.py --mock-responses path/to/mock_responses.json
```

A live rerun requires separate authorization and creates a new run ID. Do not overwrite the preserved local artifacts listed in `artifact-hashes.json`.
