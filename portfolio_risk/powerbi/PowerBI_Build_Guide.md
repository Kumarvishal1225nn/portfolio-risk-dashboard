# Power BI build guide (about 60 minutes)

The `.pbix` is built in Power BI Desktop (Windows). The data model, every DAX measure and the page layouts are ready:
`figures/dashboard_p1_overview.png`, `dashboard_p2_allocation.png` and `dashboard_p3_holdings.png` show the target. Every
number on them comes from the reconciled Python/SQL outputs, so your measures must reproduce them.

## 1. Load (Get Data → Text/CSV, folder `data/powerbi/`)
`dim_security, dim_date, fact_price, fact_position, fact_position_value, fact_portfolio, correlation_long`
Data types: date columns = Date; close, nav, market_value and cost = Decimal; ret, daily_return, drawdown and nifty_ret = Decimal (format as %).

## 2. Relationships (Model view, single direction, many-to-one)
fact_price, fact_position_value and fact_portfolio [date] → dim_date[date]
fact_price, fact_position_value and fact_position [ticker] → dim_security[ticker]
Mark dim_date as the date table. Leave correlation_long unrelated (it feeds the matrix visual only).

## 3. Risk-free what-if parameter
Modeling → New parameter → Numeric range: name `Risk Free`, min 0.04, max 0.08, increment 0.0025, default 0.06. It adds a slicer
the user can move to see the Sharpe ratio change.

## 4. Measures
Create an empty table `_Measures` and paste each measure from `powerbi/DAX_Measures.dax`.

## 5. Pages
* **Overview:** 7 cards (Portfolio Value, CAGR %, Ann. Volatility %, Sharpe Ratio, Max Drawdown %, Beta vs Nifty, VaR 95% 1-day (INR)).
  A line chart of fact_portfolio[nav] and the rebased Nifty. An area chart of fact_portfolio[drawdown]. A date-range slicer.
* **Allocation & Exposure:** a bar chart of dim_security[asset_class] by Allocation %. A clustered bar of ticker by Target Weight % and
  Allocation %. A table of ticker, Market Value, Allocation %, Drift vs Target (pp) and Unrealised P&L. Import
  `outputs/py_risk_contribution.csv` for the weight-vs-risk chart.
* **Holdings Compared:** a scatter with x = Holding Volatility %, y = Holding CAGR %, size = Market Value and legend = asset class.
  A matrix of correlation_long (rows ticker, columns ticker_2, values corr) with conditional formatting. A table of Holding CAGR %,
  Holding Volatility %, Holding Sharpe and Allocation %.
* Slicers on every page: date range, asset class, holding.

## 6. Check before you show it (UAT)
With the full date range and rf = 6 %, the cards must show: value ₹16.75 L, CAGR 10.9 %, volatility 11.7 %, Sharpe 0.42,
max drawdown −13.1 %, beta 0.77. These are the same values as `outputs/sql_Q02_portfolio_summary.csv` and `py_metrics.csv`.
If a number differs, check (a) the relationships, (b) that blank first-day returns are excluded, and (c) STDEVX.S (sample), not STDEVX.P.
