# Portfolio Risk Dashboard (Python · SQL · Power BI)

**Question:** how much risk does a diversified Indian equity/ETF portfolio take for its return, and which holdings drive that risk?

**Portfolio:** ₹10 lakh bought on 15-Nov-2021 and held (buy-and-hold). It has 8 NSE stocks and 4 ETFs: Nifty 50, Nifty Next 50, Nasdaq-100 and Gold.
**Data:** real NSE end-of-day prices, 2021-11 to 2026-11 (split/bonus adjusted), from the
[eod2_data](https://github.com/BennyThadikaran/eod2_data) archive of NSE daily reports. Benchmark: NIFTY 50 index. Risk-free rate: 6 % (91-day T-bill approximation).

## What's computed, and where
| Metric | SQL (`sql/03_risk_queries.sql`) | Python (`src/03_risk_python.py`) |
|---|---|---|
| Daily returns, NAV, drawdown | views with `LAG`, running `MAX() OVER` | pandas |
| CAGR, volatility, Sharpe | ✔ | ✔ |
| Max drawdown | ✔ | ✔ |
| Beta, correlation matrix | ✔ (self-join) | ✔ |
| Sortino, Calmar, VaR / CVaR, risk contribution, rolling metrics, rebalancing test | | ✔ |
| **Reconciliation** | 69 / 69 metrics match between SQL and Python | |

## Results (15-Nov-2021 to 13-Nov-2026)
| | Portfolio | Nifty 50 |
|---|---|---|
| Total return | +67.5 % | +38.8 % |
| CAGR | 10.9 % | 6.8 % |
| Volatility | 11.7 % | 13.9 % |
| Sharpe (rf 6 %) | 0.42 | 0.06 |
| Max drawdown | −13.1 % | −16.5 % |
| Beta | 0.77 | 1.00 |

Gold is 18.8 % of the portfolio but only 12.2 % of its risk. IT stocks (TCS, INFY) fell over 50 % from their peaks.
Buy-and-hold beat quarterly rebalancing over this period.

## Power BI
`data/powerbi/` (star schema), `powerbi/DAX_Measures.dax`, `powerbi/PowerBI_Build_Guide.md`, and a preview in `figures/dashboard_p*.png`.

## Run
`pip install pandas numpy matplotlib reportlab` then `python run_all.py`
