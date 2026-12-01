# Project status

Last reviewed: 2026-12-01  
Branch: `main`  
Reviewed revision: `43bf7689d862a2237e69b577d68db91f64a28b1d`

## Specification and instructions

- No `SPEC.md` or `PEC.md` exists in the repository tree at the reviewed revision, so there is no project specification to use as an implementation checklist.
- `AGENTS.md` requires Python 3.11, typed public interfaces, small functions, YAML configuration, structured logging, Ruff, and pytest. It also requires keeping credentials in Actions secrets, using read-only public APIs with bounded timeouts/rate limits and dated-cache fallbacks, avoiding future-dated features, and never substituting synthetic numbers for unavailable model outputs.

## Validation

- The latest available Tests workflow for the reviewed revision completed successfully: [run](https://github.com/drimranbhatti/ai-market-cap-monitor/actions/runs/46347156507).
- The latest available Weekly research workflow completed successfully: [run](https://github.com/drimranbhatti/ai-market-cap-monitor/actions/runs/46347151347).
- These are GitHub Actions results; no local build or test run was performed during this review.

## Known data-source issue

The open [weekly research source and run status issue](https://github.com/drimranbhatti/ai-market-cap-monitor/issues/1) reports unavailable FRED series, GDELT sources, and PatentsView in the latest research run. The workflow already reads `FRED_API_KEY` and `PATENTSVIEW_API_KEY` from Actions secrets, and the source layer records failures and may use validated dated caches. Check that the required secrets are configured in the repository's Actions settings and that the affected public services are reachable before treating those data as available. Do not commit credentials or replace missing observations with synthetic values.

## Suggested checks

From the repository root with Python 3.11 and the locked dependencies installed:

```sh
uv sync --frozen --python 3.11 --extra dev --extra deep
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q
```

To run the research pipeline, configure required credentials as Actions secrets (or local environment variables kept out of version control) and run `uv run --no-sync ai-monitor`.
