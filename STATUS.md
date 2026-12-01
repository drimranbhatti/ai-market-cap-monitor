# Project status

Last reviewed: 2026-12-01  
Branch: `main`  
Reviewed revision: `a8c087a`

## Specification and instructions

- `SPEC.md` is the project checklist. `AGENTS.md` adds coding and data handling rules.
- `AGENTS.md` requires Python 3.11, typed public interfaces, small functions, YAML configuration, structured logging, Ruff, and pytest. It also requires keeping credentials in Actions secrets, using read-only public APIs with bounded timeouts/rate limits and dated-cache fallbacks, avoiding future-dated features, and never substituting synthetic numbers for unavailable model outputs.

## Validation

- The latest available Tests workflow for the reviewed revision completed successfully: [run](https://github.com/drimranbhatti/ai-market-cap-monitor/actions/runs/46347156507).
- The latest available Weekly research workflow completed successfully: [run](https://github.com/drimranbhatti/ai-market-cap-monitor/actions/runs/46347151347).
- These were GitHub Actions results on the initial deployed revision. The in-progress follow-up adds factors and Hugging Face publishing and requires a new workflow run after its code is pushed.

## Known data-source issue

The open [weekly research source and run status issue](https://github.com/drimranbhatti/ai-market-cap-monitor/issues/1) reports unavailable FRED series, GDELT sources, and PatentsView in the latest research run. The workflow now maps the configured `FRED` secret to `FRED_API_KEY`, uses `HF_TOKEN` for Hub authentication and static publication, and reads `PATENTSVIEW_API_KEY` when available. Gemini is not currently used. The source layer records failures and may use validated dated caches.

## Suggested checks

From the repository root with Python 3.11 and the locked dependencies installed:

```sh
uv sync --frozen --python 3.11 --extra dev --extra deep
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q
```

To run the research pipeline, configure required credentials as Actions secrets (or local environment variables kept out of version control) and run `uv run --no-sync ai-monitor`.
