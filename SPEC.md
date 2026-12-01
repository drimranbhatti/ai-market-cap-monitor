# AI Market Cap Monitor Specification

## Purpose

The AI Market Cap Monitor is a weekly, point-in-time research pipeline for estimating the capitalization of a defined public-company AI-sector basket, producing multi-horizon machine-learning forecasts, and assessing market-bubble risk. It publishes reproducible research artifacts and an accessible report through GitHub Pages, with Hugging Face as a secondary report/data publication destination.

The project is research-only and is not investment advice. It must distinguish observed data, forecasts, reconstructed historical backtests, and realized forecast scores.

## Weekly workflow

1. **Acquire source data.** Fetch public market prices and corporate filings, macroeconomic and financial-account series, and technology-adoption indicators. Use read-only APIs, bounded request timeouts, conservative request pacing, and credentials only from environment variables populated by GitHub Actions secrets. Never commit API keys.
2. **Preserve provenance.** Store raw observations in date-stamped snapshots. Validate each response before accepting it. On refresh failure, use only a previously validated dated cache and disclose that source as cached; if no valid cache is available, mark it unavailable. Do not invent or impute source observations to make a run appear complete.
3. **Build point-in-time features.** Construct a weekly capitalization panel and factor data from information available at each forecast origin. Respect filing publication dates, release vintages, share-count and split basis, and source retrieval dates. Reject future-dated features. Report constituent coverage and denominators whenever coverage is incomplete.
4. **Fit and forecast.** Produce four-, thirteen-, and twenty-six-week forecasts. At each expanding forecast fold, fit feature selection, transformations, and models only with data available by that origin. Train and select models using matured labels only. Compare against simple baselines. If a model cannot produce a valid output, leave that output unavailable; never substitute synthetic forecast values.
5. **Assess risk and evaluate.** Calculate bubble-risk components only from available inputs and display both the partial score and its available-component denominator. Keep issued forecasts append-only and separate from reconstructed backtests and realized scores. Score forecasts only after their outcomes mature, and disclose the matched sample size and denominator for partial evaluations.
6. **Publish.** Generate dated reports, charts, data artifacts, and source-status disclosures. Publish the report site through GitHub Pages and make the designated report/data artifacts available on Hugging Face. A failed or partial source run must remain visibly partial in published outputs.

## Data and modeling requirements

- Use Python 3.11, typed public interfaces, small functions, YAML configuration, structured logging, Ruff, and pytest.
- Public data sources are read-only. Requests must have bounded timeouts and rate limits; cached fallback data must retain its retrieval date and provenance.
- Do not silently hide source failures. Each requested source must have an explicit successful, cached, or unavailable status, and reports must identify flagged feeds.
- Do not use data dated after a forecast origin as a feature. Fit any data-dependent preprocessing, feature selection, and model parameters inside each training fold.
- Labels are eligible for training, selection, or realized scoring only once their forecast horizon has matured.
- No unavailable observation, model output, risk component, or score may be replaced with a fabricated number. Missing values remain missing and are accompanied by coverage/denominator information.
- Issued forecasts are immutable append-only records. Backtests are reconstructed analytical outputs, not edits to issued forecasts.

## Outputs

- Dated raw snapshots and a source-status record.
- Weekly firm, basket, and factor panels; capitalization validation; risk history; and reconstructed forecast/backtest and leaderboard artifacts.
- A dated Markdown report and social/report metadata.
- A static GitHub Pages site with the latest report, methodology, source status, risk indicators, forecasts, and evaluation context.
- A Hugging Face publication of the configured report/data artifacts, using credentials stored as Actions secrets.

## Configuration and operation

Universe, forecast horizons, and other non-secret research settings belong in repository YAML configuration. Source credentials belong only in GitHub Actions secrets (or local environment variables excluded from version control). The scheduled GitHub Actions workflow runs tests and linting before the weekly research and publication steps. Publication must not claim completeness when required inputs or outputs are unavailable.

## Verification

Reproduce fixes with focused pytest coverage before publishing. The repository checks are:

```sh
uv sync --frozen --python 3.11 --extra dev --extra deep
uv run --no-sync ruff check src tests
uv run --no-sync pytest -q
```
