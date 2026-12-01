# AI Market Cap Monitor

A weekly, point-in-time research project tracking the capitalization of a public-company AI-sector basket. The pipeline retrieves market, filing, macroeconomic, and adoption data; builds point-in-time factors; runs expanding-fold forecasts; evaluates bubble-risk indicators; and generates dated research reports and a GitHub Pages site.

This is descriptive research, not investment advice. Forecasts are not guarantees. Source outages, stale caches, incomplete coverage, and unavailable model outputs must remain visible rather than being replaced with fabricated values. See [SPEC.md](SPEC.md) for the project requirements and [site methodology](https://drimranbhatti.github.io/ai-market-cap-monitor/methodology.html) for the current methodology.

## What it produces

- Weekly basket capitalization estimates and validation checks.
- Four-, thirteen-, and twenty-six-week forecasts and historical backtests. Forecast-fold transformations and models are fitted using information available at the origin and matured labels only.
- Bubble-risk indicators that report the number of available components in any partial score.
- Dated source-status records, research reports, charts, and publication metadata.
- A static report site published through GitHub Pages.

The weekly workflow publishes the static dashboard to GitHub Pages and, when `HF_TOKEN` is configured, synchronizes the same self-contained site to the public static Hugging Face Space `drimranbhatti/ai-market-cap-monitor`.

## Requirements

- Python 3.11
- [uv](https://docs.astral.sh/uv/)
- The dependencies pinned in `uv.lock`

Install the locked project dependencies, including development/test and deep-learning extras:

```sh
uv sync --frozen --python 3.11 --extra dev --extra deep
```

The repository's GitHub Actions Tests workflow runs this same frozen sync command. The last clean CI run passed before the current changes. The latest local run after these changes passed Ruff and all 13 pytest checks.

## Run locally

Set any credentials you have as environment variables (never commit them), then run:

```sh
uv run --no-sync ai-monitor
```

This runs research and exports the report/site artifacts. To regenerate exports from existing verified research outputs without fetching data or rerunning the models:

```sh
uv run --no-sync ai-monitor --publish-only
```

Local runs use the configured public data sources and can be affected by service availability, rate limits, missing credentials, and cache availability. Check `data/sources.json` for per-source status. A source may be unavailable or served from a dated cache; these outcomes should not be treated as fresh complete data.

## GitHub Actions secrets

Add secrets under **Repository → Settings → Secrets and variables → Actions → New repository secret**. Never put secret values in YAML, source files, commits, issues, or logs.

| Secret name | Use and current status |
| --- | --- |
| `FRED` | Mapped by the weekly workflow to `FRED_API_KEY` for vintage-history requests. |
| `PATENTSVIEW_API_KEY` | Also read by the current weekly research workflow for PatentsView. It is not in the requested list, but configure it if you want to enable that feed. |
| `HF_TOKEN` | Needs write access to the configured Space. Used for Hub API calls and static dashboard publication. |
| `GEMINI_API_KEY` | Stored in GitHub Actions. The current research pipeline does not require it. |

The current workflow maps `FRED` to the source client variable `FRED_API_KEY`, and maps `HF_TOKEN` to Hugging Face publication. PatentsView uses `PATENTSVIEW_API_KEY` if configured. Gemini is not needed for the scheduled research run.

## Configuration and data handling

The company universe, forecast horizons, and research settings live in `config/universe.yaml`. Keep credentials out of configuration files. The pipeline uses read-only public data endpoints, bounded request timeouts, request pacing, validation, and date-stamped cache fallbacks. Features dated after a forecast origin must not enter that forecast; unavailable features and model results must remain unavailable.

Research outputs are stored under `data/`, `reports/`, `posts/`, and `site/`. Issued forecasts are append-only and kept distinct from reconstructed backtests and realized scores. Review source status and coverage/denominators before interpreting partial indicators or scores.

## Checks

Run linting and tests before submitting changes:

```sh
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q
```

Or run the full CI setup and checks:

```sh
uv sync --frozen --python 3.11 --extra dev --extra deep
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q
```

## Contributing

1. Open an issue or discussion to describe a proposed change, especially for changes to data sources, definitions, or model evaluation.
2. Create a focused branch and keep changes scoped to this repository.
3. Follow `AGENTS.md` and `SPEC.md`: use Python 3.11, typed public interfaces, small functions, YAML for non-secret configuration, and structured logging. Respect point-in-time data, fold-local fitting, matured labels, source provenance, and append-only issued forecasts.
4. Add or update pytest coverage for behavior changes. Do not publish a fix until it has been reproduced by tests.
5. Run Ruff and pytest, describe the validation and any limitations in your pull request, and disclose source failures or score denominators where relevant.

Never add credentials, synthetic observations, or synthetic model output to make a run appear complete. Keep reports clear about unavailable inputs and partial coverage.

## License

See [LICENSE](LICENSE).
