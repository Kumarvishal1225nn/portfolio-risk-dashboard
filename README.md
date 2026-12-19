# Portfolio Risk Dashboard

How much risk does a diversified Indian portfolio take for its return, and which holdings drive that risk?

This project measures the risk and return of a hypothetical ₹10 lakh portfolio of 8 NSE stocks and 4 ETFs over five years, using real market prices. Core metrics are calculated twice, in SQL and in Python, and checked against each other.

**Tools:** Python (pandas, NumPy, Matplotlib), SQL (SQLite), Power BI (DAX)

![Dashboard overview](portfolio_risk/figures/dashboard_p1_overview.png)

## Results

Buy-and-hold, 15 Nov 2021 to 13 Nov 2026:

| Metric | Portfolio | Nifty 50 |
|---|---|---|
| Total return | +67.5% | +38.8% |
| CAGR | 10.9% | 6.8% |
| Annualised volatility | 11.7% | 13.9% |
| Sharpe ratio (6% risk-free rate) | 0.42 | 0.06 |
| Maximum drawdown | -13.1% | -16.5% |
| Beta | 0.77 | 1.00 |

## Key findings

- **Gold added the least risk for its size.** It ended as 18.8% of the portfolio but only 12.2% of its risk.
- **L&T added the most risk for its size.** It was 6.2% of the portfolio but 8.9% of its risk.
- **IT stocks were the weakest holdings.** TCS and Infosys both fell more than 50% from their peaks.
- **Rebalancing did not help in this period.** Quarterly rebalancing returned 10.5% a year, against 10.9% for buy-and-hold.
- **The 1-day 95% Value at Risk is about ₹18,900** on the final value of ₹16.75 lakh. Daily losses were larger than this share of the portfolio on about 1 day in 20.

## Dashboard pages

| Allocation and exposure | Holdings compared |
|---|---|
| ![Allocation page](portfolio_risk/figures/dashboard_p2_allocation.png) | ![Holdings page](portfolio_risk/figures/dashboard_p3_holdings.png) |

These images are previews drawn in Python. The repo includes the Power BI data model, DAX measures and a [build guide](portfolio_risk/powerbi/PowerBI_Build_Guide.md), but not a `.pbix` file.

## How it works

1. **Load:** read NSE prices into SQLite, run data-quality checks and buy the portfolio on day one.
2. **SQL analysis:** 10 queries using window functions, CTEs and self-joins for returns, volatility, Sharpe ratio, drawdown, beta, correlation and allocation drift.
3. **Python analysis:** recalculate the core metrics, then add Sortino and Calmar ratios, VaR, CVaR, risk contribution, rolling metrics and a rebalancing test.
4. **Reconciliation:** compare both sets of results. All 69 metrics match.
5. **Power BI package:** export a star schema and draw the dashboard previews.

## Run it

```bash
git clone https://github.com/Kumarvishal1225nn/portfolio-risk-dashboard.git
cd portfolio-risk-dashboard/portfolio_risk
pip install pandas numpy matplotlib
python run_all.py
```

## Project structure

| Folder in `portfolio_risk/` | Contents |
|---|---|
| `config/` | Holdings, target weights and settings |
| `data/` | Raw prices, SQLite database and Power BI tables |
| `sql/` | Schema, views and risk queries |
| `src/` | Loading, analysis and dashboard scripts |
| `outputs/` | Results from SQL and Python, with the reconciliation |
| `powerbi/` | DAX measures and build guide |
| `figures/` | Dashboard previews |

## Data and limitations

- **Source:** NSE end-of-day prices, adjusted for splits and bonuses, from [eod2_data](https://github.com/BennyThadikaran/eod2_data).
- The portfolio is hypothetical and was chosen for this study, so its outperformance should not be read as stock-picking skill.
- Returns exclude dividends, taxes and trading costs.
- The risk-free rate is fixed at 6%, an approximation of the 91-day T-bill yield.
- This is an educational project, not investment advice.
