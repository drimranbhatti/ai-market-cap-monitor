# Factor dictionary

The firm panel is indexed by ticker, Friday and information-availability date. Friday market observations use data up to that close. Exchange holidays use the final trading session in that week. Annual USD flows and balance sheet values use the later of the actual filing date and the configured minimum delay (75 days after fiscal year-end for 10-K, actual filing date for 20-F). Quarterly facts, when selected, use 45 days for 10-Q. Cover shares use the actual filing date. Annual values expire after 366 days of availability and quarterly share observations after 98 days. Prior-year financial ratios match adjacent annual publication years. Missing denominators and infinite ratios remain missing.

For each comparable firm factor the basket dataset contains a capitalization-weighted median and a weighted interquartile range. Dispersion measures disagreement across firms. Breadth is an equal-count fraction. In the standardized firm dataset, observations are clipped at each date's 1st and 99th percentiles and divided by the within-date sample standard deviation after demeaning. Constant cross sections are undefined. Derived Friday features inherit the latest contributing input date. Macro and API series have their own timing rules below.

## A · Prices, participation and concentration

Yahoo Finance daily close and volume, with corporate splits reconciled and ADR share ratios from configuration. Computed weekly through Friday. All return measures exclude dividends.

| Factor | Definition and interpretation |
|---|---|
| momentum_4w, momentum_13w, momentum_26w, momentum_52w | Price change over the named number of calendar weeks measures recent appreciation. |
| high_distance | Close divided by the highest weekly close in 52 weeks minus one measures distance below the peak. |
| volatility | Standard deviation of 26 weekly log returns times √52 measures annualized movement. |
| downside_beta | Covariance with SPY divided by its variance on falling-market weeks over the last year measures downside sensitivity. |
| idio_volatility | Annualized residual standard deviation from a rolling 52-week market regression measures issuer-specific volatility. |
| amihud | Weekly average of absolute daily return divided by dollar volume estimates price movement per dollar traded. |
| turnover | Weekly volume divided by shares on the same split basis measures how much equity changed hands. |
| skewness, kurtosis | Rolling 52-week skew and excess kurtosis describe asymmetry and tail weight. |
| above_50d, above_200d | Close above the named daily moving average indicates participation in the uptrend. |
| high_low | A new 252-session high adds one and a new low subtracts one. Its cross-sectional mean measures net participation at extremes. |
| hhi | Sum of squared capitalization weights rises when fewer issuers dominate. |
| basket_us_share, top5_us_share | The full basket or its five largest observable caps divided by the most recently released domestic equity denominator measures relative size. |
| spy-issuer-weights_top5_pct | State Street SPY holdings, grouped by issuer CUSIP prefix, proxy the combined weight of the five largest S&P 500 issuers. Retrieval dates govern model access. |

## B · Valuation

Latest available annual EDGAR USD financials and weekly market prices. A multiple compares the market's valuation with the amount of the corresponding accounting item.

| Factor | Definition and interpretation |
|---|---|
| price_sales, price_book | Equity value divided by annual sales or positive book equity. |
| ev_sales, ev_ebit | Equity value plus short and long debt less cash, divided by sales or positive operating profit. |
| expectations_gap | 52-week capitalization growth less annual revenue growth measures how far market expectations have moved ahead of sales. |
| implied_growth | (0.09 × enterprise value − free cash flow) / (enterprise value + free cash flow) is the perpetual revenue growth needed at constant free cash flow margin and a 9% discount rate. Requires positive free cash flow. |
| buffett_indicator | Latest released US public equity value divided by annualized nominal GDP measures equity valuation relative to economic output. |

## C · Operations and DuPont

Annual SEC financial statements as filed, with the annual availability rule above. Average balance-sheet stocks use this year and the prior year.

| Factor | Definition and interpretation |
|---|---|
| revenue_growth, high_growth | Annual sales growth and its greater-than-20% indicator identify rapid expansion. |
| gross_margin, operating_margin, net_margin | Gross profit, EBIT or net income divided by revenue isolates successive layers of profitability. |
| asset_turnover, leverage | Sales / average assets and average assets / average equity distinguish asset utilization from financial leverage. |
| roa, roe | Income / average assets or equity measures return on the asset or shareholder base. Net margin × asset turnover × leverage reconciles to ROE. |
| profit_persistence | Trailing annual AR(1) slope of income/assets across at most eight comparable annual observations measures continuity in profitability. |
| capex_intensity, rd_intensity | Capital spending or R&D divided by revenue measures investment relative to current sales. |
| capex_excess_growth, depreciation_growth | Capex growth less sales growth and growth in depreciation show investment acceleration and future margin pressure. |
| cash_conversion, fcf_margin | Operating cash flow / income and (operating cash flow − capex) / revenue show conversion of accounting profit into cash. |

## D · Working capital and trade credit

Annual as-filed EDGAR balances and flows, refreshed weekly when a new filing clears the lag.

| Factor | Definition and interpretation |
|---|---|
| dso | 365 × average receivables / sales estimates collection time. |
| dio | 365 × average inventories / cost of goods sold estimates inventory days. |
| dpo | 365 × average trade payables / cost of goods sold estimates supplier financing time. |
| ccc, ccc_change | DSO + DIO − DPO and the year-over-year change measure cash tied up in the operating cycle. |
| inventory_sales_gap | Annual inventory growth less annual sales growth detects stock accumulation. |
| credit_extended, credit_received | Receivables / sales and payables / sales measure trade credit supplied and received. |

## E · Distress and financing

Annual as-filed EDGAR financials with contemporaneous equity value and 26-week equity volatility. Distress scores are research diagnostics.

| Factor | Definition and interpretation |
|---|---|
| debt_assets, cash_assets | Short plus long debt / assets and cash / assets compare financing with liquid reserves. |
| net_debt_ebitda, interest_cover | Debt net of cash / (EBIT + depreciation) and EBIT / interest expense measure debt-servicing capacity. |
| current_ratio | Current assets / current liabilities measures short-term liquidity. |
| altman_z | Original five-term manufacturing Z using working capital, retained earnings, EBIT, market equity and sales. Lower scores indicate greater stress. |
| altman_zpp | Four-term Z-double-prime using book equity and omitting sales turnover. Lower scores indicate greater stress. |
| ohlson_nominal_proxy | Nine-term Ohlson-style score using nominal assets in millions and operating cash flow as funds from operations. The lack of the original price-level adjustment limits calibration. |
| distance_default_proxy, merton_distance | Weekly approximation and current structural Merton solution using short debt + half long debt as default barrier. The structural estimate assumes one year and a fixed 3.5% rate. |
| distress probability | Expanding US-issuer annual sample with interest cover currently at least one and a realized next annual cover below one. Histogram boosting follows the onset design in the author's notebook 12. The output includes event counts. |

## F · Earnings quality and governance

Annual as-filed SEC data, plus Form 4 public filing dates for trading. Accounting red flags need interpretation in the context of an issuer's business.

| Factor | Definition and interpretation |
|---|---|
| dsri, gmi | Year-over-year index of receivables/sales and inverse index of gross margin detect slower collections and margin pressure. |
| aqi, sgi | Change in the share of assets outside current assets and PPE, and the annual sales ratio, capture asset composition and growth. |
| depi, sgai | Inverse depreciation-rate index and SG&A-to-sales index describe changing expense recognition. |
| lvgi, tata | Leverage index and (income − operating cash flow) / assets measure borrowing and accrual pressure. |
| beneish_m | Eight-variable Beneish model combines the preceding measures using published coefficients. |
| sloan_accruals | (Income − operating cash flow) / average assets measures earnings unsupported by operating cash. |
| cost_stickiness | Log SG&A change divided by log revenue change when sales fall estimates how slowly overhead adjusts. |
| effective_tax, sbc_sales | Tax / pretax income and stock-based compensation / sales show tax exposure and equity-paid cost. |
| issuance_52w | Split-neutral change in shares over 52 weeks measures dilution or buybacks. |
| insider_sales_30d, insider_sales_90d | Filed Form 4 open-market sales less purchases in dollars over the stated calendar days. Incomplete current-quarter archives are missing. |

## G · Competition

Annual as-filed SEC sales and costs plus weekly capitalization.

| Factor | Definition and interpretation |
|---|---|
| sales_cogs | Revenue / cost of goods sold is the unscaled markup proxy. Industry output elasticities are required for a production-function markup. |
| sector_sales_share | Company sales / available sales in its configured peer group estimates within-basket market share. |
| sales_hhi, semiconductors_hhi, software_hhi | Squared revenue shares for the basket and squared capitalization shares within each subsector quantify concentration. |

## H · Financial screening

As-filed annual EDGAR accounts and Friday capitalization. The author’s notebook 14 uses **asset** denominators. Both that financial screen and market-value ratios are reported to make the denominator explicit. Sector and revenue exclusions require separate evidence.

| Factor | Definition and interpretation |
|---|---|
| asset_debt, asset_cash, asset_liquid | Debt/assets, cash/assets and (cash + receivables)/assets assess balance-sheet exposure against thresholds of one third, one third and one half. |
| debt_cap, cash_receivables_cap | Debt/market cap and (cash + receivables)/market cap express exposures relative to market valuation. |
| asset_financial_pass, market_financial_pass | Complete inputs passing all respective financial thresholds. Unknown accounting items remain unknown. A pass is a financial-ratio result only. |
| pass_fraction, pass_return, fail_return | Fraction passing among assessed firms, plus preceding-Friday-cap-weighted price returns for the passing and failing cohorts. |

## I · Factor exposure and common movement

Kenneth French daily five factors, risk-free rate and momentum compounded to weekly frequency. Rolling excess basket return regressions use 104 calendar weeks with at least 78 matched observations. Reconstructed, revisable French factor files are kept in a descriptive parquet outside point-in-time prediction inputs. PCA uses contemporaneously available price returns.

| Factor | Definition and interpretation |
|---|---|
| alpha, Mkt_RF, SMB, HML, RMW, CMA, Mom | Regression intercept and exposures to market, size, value, profitability, investment and momentum separate common risk from residual return. |
| crowding | Falling alpha and rising momentum beta over 13 weeks flag dependence on a common trade. |
| pca_first | Largest eigenvalue / total variance in a trailing 52-week firm-return covariance matrix measures common movement. |

## J · Volatility, tails and contagion

Weekly log returns through the cutoff. Realized forecast evaluation uses lagged thresholds. Diagnostics calculated at the latest cutoff are stored separately from historical prediction inputs.

| Factor | Definition and interpretation |
|---|---|
| garch_volatility, gjr_volatility, egarch_volatility | Fitted conditional annualized volatility from GARCH(1,1), asymmetric GJR and exponential GARCH measures current risk. |
| gjr_leverage, egarch_leverage | Asymmetric innovation terms measure the different impact of negative and positive returns. |
| dcc_SPY, dcc_TLT | Bivariate DCC-GARCH correlation with broad equities and Treasuries measures changing co-movement. |
| total_spillover_pct, basket_received_pct, basket_transmitted_pct, basket_net_pct | Generalized 10-step VAR(1) forecast-error variance decomposition measures shock transmission across issuers and ETF proxies. |
| forbes_rigobon_p | Variance-adjusted crisis versus non-crisis correlation comparison uses a 20% trailing-peak drawdown to define crisis weeks. |
| var_95, var_99, es_95, es_99 | Historical loss quantiles and average exceedance losses describe downside magnitude. Filtered versions rescale past shocks with lagged exponentially weighted volatility. |
| kupiec_p, christoffersen_p | Unconditional and joint conditional coverage tests score prior weekly thresholds at both confidence levels. |
| evt_shape, t_copula_tail_dependence | Generalized Pareto shape above the 90th loss percentile and bivariate Student-t copula coefficient describe heavy tails and joint extremes. |
| low_vol_probability, mid_vol_probability, high_vol_probability | A fitted three-state Gaussian HMM orders states by variance and reports filtered end-of-sample probabilities. |
| LPPLS confidence | Fraction of eligible 26/39/52/65-week windows qualifying on a bounded grid of exponents, frequencies and critical times, with negative power coefficient, damping and oscillation checks. |

## K · Macro and market context

FRED first-release observations enter on the later of observation date and vintage start. Daily/weekly series expire after ten days, monthly M2 after 40 days, and quarterly GDP or domestic capitalization after 100 days. All are sampled weekly. The Federal Reserve release archive provides an independent denominator with the dated release as its availability date.

| Factor | Definition and interpretation |
|---|---|
| DFF, DGS2, DGS10, DFII10 | Fed funds, two- and ten-year nominal yields and ten-year real yield measure funding and discount rates. |
| T10Y2Y, T10Y3M | Ten-year less two-year or three-month Treasury yields measure curve slope. |
| BAMLH0A0HYM2, BAMLC0A0CM | High-yield and investment-grade option-adjusted spreads measure corporate credit pricing. |
| NFCI, M2SL, m2_growth | Financial conditions and 52-week growth in money supply track financing availability. |
| VIXCLS, VXNCLS, DTWEXBGS | Equity option volatility indexes and the broad US dollar index provide risk and currency context. |
| DGS1MO through DGS30, nss_level, nss_slope, nss_curvature1/2 | Available Treasury maturities and a bounded Nelson–Siegel–Svensson fit separate level, slope and two curvatures. |

## L · Adoption and attention

Mutable counters are stamped with the date the API was accessed. First-week snapshots become usable only at a later forecast cutoff, and expire after seven days. Original data periods are retained when provided.

| Factor | Definition and interpretation |
|---|---|
| github-stars, github-commits | Stars and trailing-week commit counts for PyTorch and Transformers proxy developer attention and activity. |
| hf-downloads-bert, hf-new-models | Hub-reported rolling downloads for the tracked model and paginated newly created public model counts measure usage and supply. |
| arxiv-papers | Submission count for the union of cs.AI, cs.LG and cs.CL in the weekly date window measures research activity. |
| indeed-us-ai-share | Indeed Hiring Lab's latest US share of postings mentioning AI measures hiring demand. |
| patentsview | Granted patents whose current CPC group starts with G06N measure a narrow slice of AI innovation. Requires a free API credential. |
| google-trends, gdelt-volume, gdelt-tone | Search interest for AI stocks and AI bubble, normalized news volume and mean tone measure public attention. |
| eia-retail | EIA-861M state commercial revenue and MWh yield a national weighted price. Total retail MWh proxies electricity demand, which includes many uses beyond data centres. |
| hype_gap | Annual search-interest growth less annual basket revenue growth compares attention with business growth. Requires comparable snapshots a year apart. |

## M · Efficiency and panel inference

Point-in-time positive inputs are assets, operating expenses, capex and R&D. Outputs are revenue and EBIT. Firms with missing or nonpositive inputs/outputs are excluded from that frontier.

| Factor | Definition and interpretation |
|---|---|
| ccr, bcc | Input-oriented linear programs under constant or variable returns to scale measure input use relative to observed peers. |
| malmquist | Geometric mean of adjacent-year CRS distance ratios measured against both annual frontiers tracks productivity change. |
| panel_forecast_signal | Annual firm fixed-effects and random-effects fits relate realized next-year returns and valuation changes to each candidate. Firm-clustered errors and a scalar Hausman diagnostic accompany the estimates. Only matured annual outcomes inform the historical selector. |

## Coverage limits

The current monitor does not infer non-permissible revenue from a financial ratio, infer missing accounting tags as zero, or map today's mutable downloads and search readings backward in time. CAPE, a fully price-level-adjusted Ohlson score, validated industry output elasticities and fully classified business-revenue screens require additional verified inputs. Detailed source availability, observation counts and model coverage accompany each run.
