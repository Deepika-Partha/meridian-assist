# Public evaluation evidence

This directory is the sanitized evaluation package for a public repository.

Original local run artifacts remain under `evaluation/runs/<run_id>/`. Those directories are ignored by Git and were not modified when this package was created.

This package contains dataset versions, methodology, and recorded summaries. It does not contain API keys, `.env` values, or a claim that automated scores replace human review.

## Contents

- [Dataset versions](datasets.json)
- [Methodology](methodology.md)
- [Baseline summary](baseline-summary.md)
- [Smoke and retest summaries](other-runs.md)
- [Local artifact hashes](artifact-hashes.json)

## Reproduction

Offline scoring can be repeated with a mock-response file:

```bash
python scripts/evaluate.py --mock-responses path/to/mock_responses.json
```

A live rerun requires separate authorization and creates a new run ID. Do not overwrite the preserved local artifacts listed in `artifact-hashes.json`.
