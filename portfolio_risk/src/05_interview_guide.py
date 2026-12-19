"""Interview-preparation guide.  Out: Project5_Portfolio_Risk_Interview_Guide.pdf"""
from pathlib import Path

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.platypus import KeepTogether, PageBreak, SimpleDocTemplate, Spacer

from pdfkit_helpers import H1, H2, H3, P, box, bullets, code, flat, footer_fn, img, qa, table

ROOT = Path(__file__).resolve().parents[1]
OUT, FIG, SQL = ROOT / "outputs", ROOT / "figures", ROOT / "sql"
rd = lambda n, **k: pd.read_csv(OUT / f"{n}.csv", **k)
met = rd("py_metrics", index_col=0)
S = rd("py_summary", index_col=0)["value"]
rc = rd("py_risk_contribution", index_col=0)
rec = rd("reconciliation_sql_vs_python")
reb = rd("py_rebalancing_comparison", index_col=0)
sens = rd("py_sharpe_sensitivity", index_col=0)
dq = rd("data_quality")
alloc = rd("sql_Q08_exposure_by_asset_class")
pos = pd.read_csv(ROOT / "data" / "powerbi" / "fact_position.csv")
hold = pd.read_csv(ROOT / "config" / "holdings.csv")
P_, N_ = met.loc["PORTFOLIO"], met.loc["NIFTY50"]
f1 = lambda v: f"{v:.1f}"
f2 = lambda v: f"{v:.2f}"


def sql_block(name):
    txt = (SQL / "03_risk_queries.sql").read_text()
    blk = txt.split(f"-- @@ {name}")[1].split("-- @@ ")[0]
    return "\n".join(l for l in blk.split("\n")[1:] if l.strip() and not l.strip().startswith("--")).strip()


story = [Spacer(1, 45 * mm), P("Portfolio Risk Dashboard", "title"), Spacer(1, 3 * mm),
         P("Python · SQL · Power BI: full documentation and interview preparation guide", "sub"), Spacer(1, 10 * mm),
         P("Kumar Vishal  ·  MS Data Science &amp; Management (IIT Ropar × IIM Amritsar)", "sub"), Spacer(1, 14 * mm),
         table(["What was built", "Where"], [
             ["SQLite database: real NSE prices for 12 holdings + Nifty 50, positions, views", "sql/01-02, data/portfolio.db"],
             ["10 risk queries in SQL (returns, volatility, Sharpe, drawdown, beta, correlation matrix, allocation)", "sql/03_risk_queries.sql"],
             ["Python analytics: Sortino, VaR/CVaR, risk contribution, rolling metrics, rebalancing test", "src/03_risk_python.py"],
             [f"Reconciliation: {int(rec.match.sum())} of {len(rec)} metrics match between SQL and Python", "outputs/reconciliation_sql_vs_python.csv"],
             ["Power BI: star schema, 22 DAX measures, what-if risk-free parameter, 3 pages", "powerbi/, data/powerbi/, figures/"],
         ], [0.6, 0.4], font=8.5), PageBreak()]

story += [H1("How to use this guide"),
          box("<b>What is real and what isn't.</b> The <b>prices are real</b>: NSE end-of-day data for 2021-2026 from a public archive "
              "of NSE daily reports, adjusted for splits and bonuses. The <b>portfolio is hypothetical</b>: a model ₹10 lakh allocation "
              "built for the project, not your personal investments. Say so plainly: <i>\"I built a model portfolio and analysed it "
              "on real NSE data.\"</i> Two assumptions to state if asked: prices are <b>not dividend-adjusted</b> (price return, not total "
              "return), and the risk-free rate is a flat 6 % approximation of the 91-day T-bill yield over the period."),
          P("Part A explains every metric with its formula and the actual code. Part B is the pitch. Part C covers finance, SQL, DAX "
            "and behavioural questions. Part D is a formula sheet and checklist."),
          H2("The portfolio"),
          table(["Holding", "Type", "Target", "Units", "Buy price (₹)"],
                [[r.ticker, r.asset_class, f"{100*r.target_weight:.0f} %", int(pos.set_index('ticker').loc[r.ticker, 'quantity']),
                  f"{pos.set_index('ticker').loc[r.ticker, 'buy_price']:,.2f}"] for r in hold.itertuples()], [0.2, 0.33, 0.13, 0.14, 0.2], font=8),
          P(f"Bought on 15-Nov-2021 in whole units (₹9,92,332 invested, ₹7,668 left as cash), then held "
            "without rebalancing. Intent: about 56 % Indian large-cap stocks across sectors, 24 % Indian index ETFs, 8 % US tech via MON100 "
            "and 12 % gold as a diversifier."),
          PageBreak()]

# ---------------------------------------------------------------- PART A
story += [P("PART A - THE PROJECT", "sub"), H1("1. Data and SQL layer"),
          P("Prices for 13 series × 1,250 trading days were loaded into SQLite with a composite key (ticker, trade_date). Data-quality "
            "checks found no duplicate dates, no non-positive prices and no missing days against the benchmark calendar. Five single-day "
            "moves above 9 % were <b>flagged, not deleted</b>, and checked against known events. HDFC Bank on 4-Apr-2022 is the "
            "HDFC Ltd merger announcement. L&amp;T on 4-Jun-2024 is election-results day. Deleting real crashes would understate risk."),
          table(["Ticker", "Rows", "Moves &gt; 9 %"], [[r.ticker, r.rows, r.moves_over_9pct] for r in dq.itertuples() if r.moves_over_9pct != "-"],
                [0.25, 0.15, 0.6]),
          H2("Views that do the heavy lifting"),
          code((SQL / "02_views.sql").read_text().split("CREATE VIEW v_daily_returns AS")[1].split(";")[0].join(["CREATE VIEW v_daily_returns AS", ";"])),
          code("CREATE VIEW v_portfolio_drawdown AS" + (SQL / "02_views.sql").read_text().split("CREATE VIEW v_portfolio_drawdown AS")[1]),
          H2("Volatility and Sharpe in SQL (no STDEV function in SQLite)"),
          P("Sample standard deviation is computed from its definition: sqrt((Σx² − n·mean²)/(n − 1)). SQLite's math functions (SQRT, "
            "POWER) handle the rest, and JULIANDAY gives the exact number of years for CAGR."),
          code(sql_block("Q01_holding_returns_risk")),
          PageBreak(),
          H2("Correlation matrix with a self-join"),
          code(sql_block("Q05_correlation_pairs")),
          P("The self-join pairs every holding's return with every other holding's return on the same date. The correlation is then "
            "cov / (σx·σy) using AVG(x·y) − AVG(x)·AVG(y). This query takes about 40 s on 1.5 million joined rows. With a real database "
            "you'd index (ticker, trade_date) or materialise the returns table."),
          H2("Reconciliation: SQL vs Python"),
          P(f"Every metric computed in both places was compared: CAGR, volatility, Sharpe, max drawdown and beta for 13 series and the "
            f"portfolio. Result: <b>{int(rec.match.sum())} of {len(rec)} match</b>, and the correlation matrices agree within 0.0005. Two "
            "independent implementations agreeing is how you trust a number before it goes on a dashboard."),
          PageBreak(),
          H1("2. The metrics, explained"),
          table(["Metric", "Formula", "Portfolio", "Nifty 50", "What it tells you"], [
              ["Total return", "V_end / V_start − 1", f"{f1(P_.total_return_pct)} %", f"{f1(N_.total_return_pct)} %", "Growth of ₹10 L to ₹16.75 L"],
              ["CAGR", "(V_end/V_start)^(1/years) − 1", f"{f1(P_.cagr_pct)} %", f"{f1(N_.cagr_pct)} %", "Smoothed yearly growth rate"],
              ["Volatility", "stdev(daily r) × √252", f"{f1(P_.ann_vol_pct)} %", f"{f1(N_.ann_vol_pct)} %", "Typical yearly swing"],
              ["Sharpe", "(CAGR − rf) / volatility", f2(P_.sharpe), f2(N_.sharpe), "Excess return per unit of total risk"],
              ["Sortino", "(CAGR − rf) / downside stdev", f2(P_.sortino), f2(N_.sortino), "Penalises only bad volatility"],
              ["Max drawdown", "min(V / running peak − 1)", f"{f1(P_.max_drawdown_pct)} %", f"{f1(N_.max_drawdown_pct)} %", "Worst peak-to-trough loss"],
              ["Calmar", "CAGR / |max drawdown|", f2(P_.calmar), f2(N_.calmar), "Return per unit of worst loss"],
              ["Beta", "cov(rp, rm) / var(rm)", f2(P_.beta), "1.00", "Sensitivity to the market"],
              ["VaR 95 % (1 day)", "−5th percentile of daily r", f"{f2(P_.var95_1d_pct)} % (₹{float(S['var95_inr']):,.0f})", f"{f2(N_.var95_1d_pct)} %", "1-in-20-days loss threshold"],
              ["CVaR 95 %", "mean of returns ≤ VaR", f"{f2(P_.cvar95_1d_pct)} % (₹{float(S['cvar95_inr']):,.0f})", f"{f2(N_.cvar95_1d_pct)} %", "Average loss on those bad days"],
          ], [0.13, 0.25, 0.17, 0.11, 0.34], font=7.6),
          P("<b>Annualisation:</b> volatility scales with √time (variance adds across independent days), so daily σ × √252. Returns scale "
            "with time. <b>Sharpe definition:</b> this project uses (CAGR − rf)/σ, consistent in SQL, Python and DAX. The classic version "
            f"uses the arithmetic mean daily excess return × 252, which gives {f2(P_.sharpe_arith)} here. Know both, and say which one you used."),
          *img(FIG / "dashboard_p1_overview.png", 1.0, "Page 1 - Overview"),
          PageBreak(),
          H1("3. Where the risk comes from"),
          P("<b>Risk contribution</b> splits portfolio variance into each holding's share: RC_i = w_i·(Σw)_i / (wᵀΣw). The shares add up to "
            "100 %. A holding whose risk share exceeds its weight is a risk <i>concentrator</i>, and one below its weight is a <i>diversifier</i>."),
          table(["Holding", "Weight %", "Risk share %", "Ratio", "Reading"],
                [[t, f1(r.weight_pct), f1(r.risk_contribution_pct), f"×{r.risk_to_weight_ratio:.1f}",
                  "diversifier" if r.risk_to_weight_ratio < 0.9 else ("concentrator" if r.risk_to_weight_ratio > 1.15 else "neutral")]
                 for t, r in rc.iterrows()], [0.2, 0.15, 0.17, 0.13, 0.35], font=7.8),
          P(f"Gold is the largest holding ({f1(rc.loc['GOLDBEES','weight_pct'])} %) but only {f1(rc.loc['GOLDBEES','risk_contribution_pct'])} % of "
            f"the risk, because its correlation with Indian equities is close to zero (beta {f2(met.loc['GOLDBEES','beta'])}). L&amp;T and Reliance "
            f"concentrate risk. Diversification ratio {S['diversification_ratio']}: the portfolio's volatility is about 1/1.7 of the weighted "
            f"average of its holdings' volatilities. Effective number of holdings: {S['effective_n']}."),
          *img(FIG / "dashboard_p2_allocation.png", 1.0, "Page 2 - Allocation & Exposure"),
          PageBreak(),
          *img(FIG / "dashboard_p3_holdings.png", 1.0, "Page 3 - Holdings Compared"),
          H1("4. Extra analysis worth mentioning"),
          table(["Strategy (no costs)", "CAGR %", "Vol %", "Sharpe", "Max DD %"],
                [[c, f1(reb.loc['cagr_pct', c]), f1(reb.loc['ann_vol_pct', c]), f2(reb.loc['sharpe', c]), f1(reb.loc['max_drawdown_pct', c])] for c in reb.columns],
                [0.36, 0.16, 0.16, 0.16, 0.16]),
          P("Buy-and-hold beat quarterly rebalancing here because the winners (gold, Bharti Airtel, Nasdaq) kept winning. Rebalancing "
            "sells winners. That is a property of this period, not a general rule, and after taxes and costs rebalancing would look worse still."),
          table(["", "rf 5 %", "rf 6 %", "rf 7 %"], [[t] + [f"{v:.2f}" for v in sens.loc[t]] for t in sens.index], [0.31, 0.23, 0.23, 0.23]),
          P("Sharpe is sensitive to the assumed risk-free rate, so the dashboard exposes it as a what-if slider."),
          PageBreak()]

story += [H1("5. Power BI and DAX"),
          P("<b>Star schema:</b> dim_security and dim_date surround four facts: daily prices, daily position values, daily portfolio NAV "
            "and positions. Relationships are single-direction, so slicers filter facts and never the other way round."),
          code('''
Ann. Volatility % =
    STDEVX.S ( FILTER ( fact_portfolio, NOT ISBLANK ( fact_portfolio[ret] ) ), fact_portfolio[ret] ) * SQRT ( 252 )

Sharpe Ratio =
    DIVIDE ( [CAGR %] - SELECTEDVALUE ( 'Risk Free'[Risk Free Value], 0.06 ), [Ann. Volatility %] )

Max Drawdown % =                                  -- recomputed for whatever dates the slicer selects
VAR Dates = VALUES ( fact_portfolio[date] )
RETURN MINX ( Dates,
    VAR d = fact_portfolio[date]
    VAR nav_d = CALCULATE ( SUM ( fact_portfolio[nav] ), fact_portfolio[date] = d )
    VAR peak  = CALCULATE ( MAX ( fact_portfolio[nav] ), FILTER ( ALLSELECTED ( fact_portfolio[date] ), fact_portfolio[date] <= d ) )
    RETURN DIVIDE ( nav_d, peak ) - 1 )

Allocation % = DIVIDE ( [Market Value], CALCULATE ( [Market Value], ALL ( dim_security ) ) )
'''),
          *bullets(["<b>STDEVX.S</b> (sample) matches pandas .std(ddof=1). STDEVX.P would give a slightly different number, which is a common reconciliation bug.",
                    "<b>FILTER(... NOT ISBLANK)</b> drops the first day, which has no return.",
                    "<b>ALLSELECTED</b> in max drawdown restarts the running peak at the slicer's start date, so drawdown is 'within the selected period'. Using ALL would leak in peaks from outside it.",
                    "<b>ALL(dim_security)</b> in Allocation % removes the holding filter from the denominator, so each row is a share of the total.",
                    "<b>What-if parameter</b> 'Risk Free': a generated table plus SELECTEDVALUE, so users can stress-test Sharpe.",
                    "<b>UAT:</b> with the full date range and rf = 6 %, the cards must show the reconciled numbers (value ₹16.75 L, Sharpe 0.42, max drawdown −13.1 %)."]),
          PageBreak()]

# ---------------------------------------------------------------- PART B
story += [P("PART B - YOUR PITCH", "sub"), H1("6. How to talk about it"),
          H2("30-second version"),
          box(f"\"I built a risk dashboard for a model ₹10 lakh portfolio of NSE stocks and ETFs using five years of real daily prices. "
              "I computed returns, volatility, correlations, Sharpe and maximum drawdown in both SQL and Python, and made sure all 69 "
              f"metrics matched. Then I put it into a Power BI dashboard with DAX measures. The portfolio returned {f1(P_.cagr_pct)} % a year "
              f"against the Nifty's {f1(N_.cagr_pct)} %, with less volatility and a smaller worst drawdown. The risk-contribution view showed "
              "that gold was the biggest holding but one of the smallest sources of risk.\""),
          H2("STAR stories"),
          table(["Question", "Story", "Key line"], [
              ["Ensuring accuracy", "SQL vs Python reconciliation", "\"Two independent implementations, 69/69 metrics matching, before anything went on the dashboard.\""],
              ["An insight from data", "Gold: 18.8 % weight, 12.2 % risk", "\"Weight is not risk. Correlation decides what a holding adds.\""],
              ["Handling outliers", "9 %+ daily moves", "\"I traced each one to a real event and kept it. Deleting crashes understates risk.\""],
              ["A counter-intuitive result", "Rebalancing lost to buy-and-hold", "\"It's a feature of a trending market, so I wouldn't generalise it.\""],
              ["Explaining to non-experts", "VaR in rupees", f"\"On 1 day in 20 you can expect to lose more than about ₹{float(S['var95_inr'])/1e3:.0f}k.\""],
          ], [0.24, 0.3, 0.46]),
          H2("Numbers to remember"),
          table(["Metric", "Value"], [
              ["Period · capital", "15-Nov-2021 to 13-Nov-2026 · ₹10 L → ₹16.75 L"],
              ["CAGR · volatility · Sharpe", f"{f1(P_.cagr_pct)} % · {f1(P_.ann_vol_pct)} % · {f2(P_.sharpe)}  (Nifty {f1(N_.cagr_pct)} % · {f1(N_.ann_vol_pct)} % · {f2(N_.sharpe)})"],
              ["Max drawdown · beta", f"{f1(P_.max_drawdown_pct)} % (on {P_.max_dd_date}) · {f2(P_.beta)}"],
              ["VaR / CVaR 95 % 1-day", f"₹{float(S['var95_inr']):,.0f} / ₹{float(S['cvar95_inr']):,.0f}"],
              ["Best / worst holding (Sharpe)", f"GOLDBEES {f2(met.loc['GOLDBEES','sharpe'])} · TCS {f2(met.loc['TCS','sharpe'])}"],
              ["Diversification", f"ratio {S['diversification_ratio']} · effective N {S['effective_n']} · average correlation {S['avg_pairwise_corr']}"],
              ["Exposure now", ", ".join(f"{r.asset_class} {r.pct} %" for r in alloc.itertuples())],
          ], [0.3, 0.7], font=8.3),
          PageBreak()]

# ---------------------------------------------------------------- PART C
story += [P("PART C - INTERVIEW Q&amp;A", "sub"), H1("7. Finance and risk")]
story += qa([
    ("What does a Sharpe of 0.42 mean, and is it good?", f"For each unit of volatility the portfolio earned 0.42 units of return above the "
     f"risk-free rate. It is modest in absolute terms, but much better than the Nifty's {f2(N_.sharpe)} over the same period, which was a weak "
     "5 years for Indian large caps after accounting for a 6 % risk-free rate."),
    ("Limitations of Sharpe?", "It treats upside and downside volatility the same (hence Sortino), assumes roughly normal returns, depends "
     "on the risk-free assumption and the period chosen, and can be gamed by smoothing returns. Use it alongside drawdown and VaR."),
    ("Why √252?", "Daily returns are roughly independent, so variances add over days. Over 252 trading days variance is 252 × the daily "
     "variance, and the standard deviation is √252 × the daily one."),
    ("Historical vs parametric VaR?", f"Historical takes the actual 5th percentile of past returns ({f2(P_.var95_1d_pct)} %). Parametric assumes "
     f"normality: mean − 1.645σ ({f2(P_.var95_param_pct)} %). Historical captures fat tails present in the sample. Parametric is smoother but understates tail risk."),
    ("Why is CVaR better than VaR?", "VaR says 'losses exceed X on 5 % of days' but not by how much. CVaR (expected shortfall) is the average "
     "loss on those days, and it is the measure Basel III moved to for market risk."),
    ("What does beta 0.77 mean?", "If the Nifty falls 1 %, the portfolio tends to fall about 0.77 %. Gold, pharma and the Nasdaq ETF pull "
     "beta down. Correlation 0.91 means the Nifty still explains most of the day-to-day moves."),
    ("Why did the ETF beat the index it tracks?", "The index series is a price index without dividends. NIFTYBEES's price reflects the "
     "dividends it receives. So the ETF looks better by roughly the dividend yield minus fees. Comparing against a total-return index would be fairer."),
    ("What biases could affect this analysis?", "Price-only returns understate dividend payers like ITC. The holdings were chosen today, "
     "with hindsight about which companies are large caps (selection bias). Five years is one market regime. Costs and taxes are ignored."),
    ("How would you reduce this portfolio's risk?", "Use risk-contribution, not weight: trim the concentrators (L&amp;T, Reliance, MON100), "
     "consider a risk-parity tilt, and keep gold as a hedge. Then check the trade-off against expected return."),
    ("Correlation of IT stocks?", "TCS and Infosys correlate at 0.74, the highest pair. Holding both is close to a double position in one sector, "
     "and both fell more than 50 % from their peaks."),
])
story += [PageBreak(), H1("8. SQL, Python and DAX")]
story += qa([
    ("How did you compute daily returns in SQL?", "LAG(close) OVER (PARTITION BY ticker ORDER BY trade_date). Partitioning restarts the window for each ticker, so one stock's price never leaks into another's return."),
    ("How do you get a running maximum in SQL?", "MAX(nav) OVER (ORDER BY trade_date ROWS UNBOUNDED PRECEDING). Drawdown is then nav / running_max − 1."),
    ("SQLite has no STDEV. What did you do?", "Used the definition: sqrt((Σx² − n·x̄²)/(n − 1)). I verified it against pandas .std(ddof=1). MySQL and SQL Server have STDDEV_SAMP / STDEV built in."),
    ("How did you validate your numbers?", f"Two independent implementations (SQL and pandas) compared automatically: {int(rec.match.sum())}/{len(rec)} metrics match. The Power BI cards are then checked against the same outputs (UAT)."),
    ("STDEVX.S vs STDEVX.P?", "S is the sample standard deviation (n − 1), P is the population one (n). Use S to match the pandas/SQL convention, otherwise the dashboard disagrees slightly with the analysis."),
    ("Why ALLSELECTED in the drawdown measure?", "It keeps the user's slicer selection but removes the row context, so the running peak is computed from the start of the <i>selected</i> period. ALL would ignore the slicer and use peaks from outside it."),
    ("What is a what-if parameter?", "A generated table of values plus a slicer. Measures read it with SELECTEDVALUE. Here it lets users change the risk-free rate and watch Sharpe update."),
    ("Why a star schema?", "Facts at the right grain (daily prices, daily position values, daily NAV) with dimensions (security, date) around them. Filters flow one way, the DAX stays simple, and the model compresses well."),
    ("How would you automate this?", "A scheduled job pulls the latest NSE bhavcopy, appends to the prices table, reruns the views and reconciliation, and refreshes the Power BI dataset. The same pattern as my AWS EventBridge + Lambda pipeline at Annam AI."),
])
story += [H1("9. Behavioural")]
story += qa([
    ("Why this project?", "I wanted to connect data skills with finance decisions: compute risk properly, in more than one tool, and show it so a non-expert can compare holdings in one view."),
    ("What would you improve?", "Dividend-adjusted total returns, a time-varying risk-free rate from RBI T-bill data, look-through of ETF holdings (NIFTYBEES also holds Reliance and HDFC Bank, so real concentration is higher), and stress tests (2020 COVID crash, 2008)."),
])
story.append(PageBreak())

# ---------------------------------------------------------------- PART D
story += [P("PART D - FORMULA SHEET &amp; CHECKLIST", "sub"), H1("10. Formula sheet"),
          table(["Metric", "Formula"], [
              ["Daily return", "r_t = P_t / P_(t−1) − 1"], ["CAGR", "(V_T / V_0)^(1/years) − 1"],
              ["Annualised volatility", "σ_daily × √252"], ["Sharpe", "(R − r_f) / σ"], ["Sortino", "(R − r_f) / σ_downside"],
              ["Drawdown", "V_t / max(V_0..V_t) − 1; max drawdown = min over t"], ["Calmar", "CAGR / |max drawdown|"],
              ["Beta", "cov(r_p, r_m) / var(r_m)"], ["Correlation", "cov(x, y) / (σ_x σ_y)"],
              ["Portfolio variance", "wᵀ Σ w"], ["Risk contribution", "w_i (Σw)_i / wᵀΣw"],
              ["Historical VaR (95 %)", "−5th percentile of returns"], ["Parametric VaR", "−(μ − 1.645 σ)"], ["CVaR / ES", "−mean(r | r ≤ VaR threshold)"],
              ["Diversification ratio", "Σ w_i σ_i / σ_p"], ["Effective N", "1 / Σ w_i²"],
          ], [0.35, 0.65]),
          H2("Checklist before the interview"),
          *bullets(["Run <font name='DVM'>python run_all.py</font> and read every SQL query out loud.",
                    "Build the .pbix with powerbi/PowerBI_Build_Guide.md (about 60 minutes), and check the cards against the UAT numbers.",
                    "Memorise the numbers table and the formula sheet.",
                    "Practise explaining VaR and Sharpe to a non-finance person in one sentence each.",
                    "Say 'model portfolio on real NSE data' in your first sentence about the project."]),
          H2("Resume line → proof"),
          table(["Resume claim", "Proof"], [
              ["Assess risk vs return of an equity/ETF portfolio", "12 NSE holdings (8 stocks, 4 ETFs) vs Nifty 50, 5 years of daily data"],
              ["Computed returns, volatility and correlations from price data in Python and SQL", "sql/03 Q01, Q05 and src/03; 69/69 reconciled"],
              ["Sharpe ratio and maximum drawdown", f"Sharpe {f2(P_.sharpe)} vs {f2(N_.sharpe)}; max drawdown {f1(P_.max_drawdown_pct)} % vs {f1(N_.max_drawdown_pct)} %"],
              ["Interactive Power BI dashboard with DAX measures", "22 measures, what-if rf parameter, 3 pages (build guide + preview)"],
              ["Allocation, exposure and risk KPIs; holdings compared in a single view", "Pages 2-3: allocation drift, exposure, risk contribution, scorecard"],
          ], [0.45, 0.55])]

doc = SimpleDocTemplate(str(ROOT / "Project5_Portfolio_Risk_Interview_Guide.pdf"), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                        topMargin=16 * mm, bottomMargin=17 * mm, title="Project 5 - Portfolio Risk Dashboard - Interview Guide", author="Kumar Vishal")
doc.build(list(flat(story)), onFirstPage=lambda c, d: None, onLaterPages=footer_fn("Project 5 - Portfolio Risk Dashboard  |  Interview guide"))
print("guide written")
