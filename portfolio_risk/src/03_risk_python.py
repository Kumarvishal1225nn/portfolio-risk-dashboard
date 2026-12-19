"""
Step 3 - Risk analytics in Python (pandas / numpy), independent of the SQL layer, then
reconciliation: every metric computed in both places must agree.

Adds what is awkward in SQL: Sortino, Calmar, VaR / CVaR, risk contribution, rolling metrics,
rebalanced vs buy-and-hold, and Sharpe sensitivity to the risk-free rate.
"""
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "config"))
from settings import RISK_FREE, TRADING_DAYS as N  # noqa: E402

OUT = ROOT / "outputs"
con = sqlite3.connect(ROOT / "data" / "portfolio.db")
meta = dict(con.execute("SELECT k, v FROM portfolio_meta").fetchall())
start = meta["start_date"]
px = pd.read_sql("SELECT ticker, trade_date, close FROM prices", con, parse_dates=["trade_date"]) \
       .pivot(index="trade_date", columns="ticker", values="close")
px = px[px.index >= start]
pos = pd.read_sql("SELECT * FROM positions", con).set_index("ticker")
sec = pd.read_sql("SELECT * FROM securities", con).set_index("ticker")
H = list(pos.index)
rets = px.pct_change().dropna()

# ------------------------------------------------------------------ portfolio NAV (buy and hold)
nav = (px[H] * pos.quantity).sum(axis=1) + float(meta["cash"])
pr = nav.pct_change().dropna()
yrs = (px.index[-1] - px.index[0]).days / 365.25


def metrics(series_px, r):
    cagr = (series_px.iloc[-1] / series_px.iloc[0]) ** (1 / yrs) - 1
    vol = r.std(ddof=1) * np.sqrt(N)
    dd = series_px / series_px.cummax() - 1
    downside = r[r < 0].std(ddof=1) * np.sqrt(N)
    return {"total_return_pct": 100 * (series_px.iloc[-1] / series_px.iloc[0] - 1), "cagr_pct": 100 * cagr, "ann_vol_pct": 100 * vol,
            "sharpe": (cagr - RISK_FREE) / vol,
            "sharpe_arith": (r.mean() * N - RISK_FREE) / vol,
            "sortino": (cagr - RISK_FREE) / downside, "max_drawdown_pct": 100 * dd.min(), "max_dd_date": dd.idxmin().date(),
            "calmar": cagr / abs(dd.min()),
            "var95_1d_pct": -100 * np.percentile(r, 5),                      # historical 1-day VaR (95 %)
            "var95_param_pct": -100 * (r.mean() - 1.645 * r.std(ddof=1)),   # parametric (normal) VaR
            "cvar95_1d_pct": -100 * r[r <= np.percentile(r, 5)].mean(),     # expected shortfall
            "best_day_pct": 100 * r.max(), "worst_day_pct": 100 * r.min(), "pct_positive_days": 100 * (r > 0).mean()}


m = rets["NIFTY50"]
rows = {}
for t in H + ["NIFTY50"]:
    d = metrics(px[t], rets[t])
    d["beta"] = rets[t].cov(m) / m.var(); d["corr_nifty"] = rets[t].corr(m)
    rows[t] = d
pm = metrics(nav, pr); pm["beta"] = pr.cov(m.loc[pr.index]) / m.loc[pr.index].var(); pm["corr_nifty"] = pr.corr(m.loc[pr.index])
rows["PORTFOLIO"] = pm
met = pd.DataFrame(rows).T
met.index.name = "ticker"
met.round(3).to_csv(OUT / "py_metrics.csv")

# ------------------------------------------------------------------ reconciliation with SQL
sq = pd.read_csv(OUT / "sql_Q01_holding_returns_risk.csv").set_index("ticker")
sp = pd.read_csv(OUT / "sql_Q02_portfolio_summary.csv").iloc[0]
sd = pd.read_csv(OUT / "sql_Q03_max_drawdown_by_security.csv").set_index("ticker")
sb = pd.read_csv(OUT / "sql_Q04_beta_vs_nifty.csv").set_index("ticker")
chk = []
for t in H + ["NIFTY50"]:
    for col, sv, tol in [("cagr_pct", sq.loc[t, "cagr_pct"], 0.01), ("ann_vol_pct", sq.loc[t, "ann_vol_pct"], 0.01),
                         ("sharpe", sq.loc[t, "sharpe"], 0.001), ("max_drawdown_pct", sd.loc[t, "max_drawdown_pct"], 0.01)]:
        chk.append({"ticker": t, "metric": col, "sql": sv, "python": round(met.loc[t, col], 3), "diff": abs(sv - met.loc[t, col]) <= tol + 0.005})
    if t != "NIFTY50":
        chk.append({"ticker": t, "metric": "beta", "sql": sb.loc[t, "beta"], "python": round(met.loc[t, "beta"], 3),
                    "diff": abs(sb.loc[t, "beta"] - met.loc[t, "beta"]) < 0.002})
for col, sv in [("cagr_pct", sp.cagr_pct), ("ann_vol_pct", sp.ann_vol_pct), ("sharpe", sp.sharpe), ("max_drawdown_pct", sp.max_drawdown_pct)]:
    chk.append({"ticker": "PORTFOLIO", "metric": col, "sql": sv, "python": round(met.loc["PORTFOLIO", col], 3),
                "diff": abs(sv - met.loc["PORTFOLIO", col]) <= 0.01})
chk.append({"ticker": "PORTFOLIO", "metric": "beta", "sql": sb.loc["PORTFOLIO", "beta"], "python": round(pm["beta"], 3),
            "diff": abs(sb.loc["PORTFOLIO", "beta"] - pm["beta"]) < 0.002})
rec = pd.DataFrame(chk).rename(columns={"diff": "match"})
rec.to_csv(OUT / "reconciliation_sql_vs_python.csv", index=False)
print(f"reconciliation: {rec.match.sum()} of {len(rec)} metrics match")
if not rec.match.all():
    print(rec[~rec.match])

# ------------------------------------------------------------------ correlation matrix
corr = rets[H].corr()
corr.round(3).to_csv(OUT / "py_correlation_matrix.csv")
sqc = pd.read_csv(OUT / "sql_Q05_correlation_pairs.csv").pivot(index="t1", columns="t2", values="corr").loc[H, H]
print("max |SQL - Python| correlation difference:", round(float((sqc - corr).abs().max().max()), 4))

# ------------------------------------------------------------------ risk contribution (current weights)
mv = px[H].iloc[-1] * pos.quantity
w = mv / (mv.sum() + float(meta["cash"]))
cov = rets[H].cov() * N
port_var = float(w @ cov @ w)
mrc = cov @ w                                    # marginal contribution
rc = w * mrc / port_var                          # share of portfolio variance
w_t = sec.loc[H, "target_weight"]
rc_t = w_t * (cov @ w_t) / float(w_t @ cov @ w_t)
risk = pd.DataFrame({"weight_pct": 100 * w, "risk_contribution_pct": 100 * rc, "target_weight_pct": 100 * w_t,
                     "risk_contribution_at_target_pct": 100 * rc_t, "asset_class": sec.loc[H, "asset_class"]})
risk["risk_to_weight_ratio"] = risk.risk_contribution_pct / risk.weight_pct
risk.round(2).sort_values("risk_contribution_pct", ascending=False).to_csv(OUT / "py_risk_contribution.csv")
div_ratio = float((w * np.sqrt(np.diag(cov))).sum() / np.sqrt(port_var))
eff_n = float(1 / (w ** 2).sum())

# ------------------------------------------------------------------ rolling metrics
roll = pd.DataFrame({
    "nav": nav,
    "rolling_vol_63d_pct": 100 * pr.rolling(63).std() * np.sqrt(N),
    "nifty_rolling_vol_63d_pct": 100 * m.rolling(63).std() * np.sqrt(N),
    "rolling_corr_nifty_126d": pr.rolling(126).corr(m.loc[pr.index]),
    "rolling_sharpe_252d": (pr.rolling(252).mean() * N - RISK_FREE) / (pr.rolling(252).std() * np.sqrt(N)),
    "drawdown_pct": 100 * (nav / nav.cummax() - 1),
    "nifty_drawdown_pct": 100 * (px.NIFTY50 / px.NIFTY50.cummax() - 1),
    "nifty_rebased": nav.iloc[0] * px.NIFTY50 / px.NIFTY50.iloc[0],
})
roll.index.name = "date"
roll.round(4).to_csv(OUT / "py_rolling.csv")

# ------------------------------------------------------------------ buy-and-hold vs quarterly rebalancing (no costs)
def rebalanced(freq="QE"):
    w0 = sec.loc[H, "target_weight"]
    val, out = 1.0, []
    holdings = val * w0 / px[H].iloc[0]
    rebal_days = set(px.resample(freq).last().index)
    for d, row in px[H].iterrows():
        val = float((holdings * row).sum())
        out.append(val)
        if d in rebal_days:
            holdings = val * w0 / row
    return pd.Series(out, index=px.index)


qr = rebalanced()
qrm = metrics(qr, qr.pct_change().dropna())
bh = metrics(nav / nav.iloc[0], pr)
strat = pd.DataFrame({"Buy-and-hold": bh, "Quarterly rebalanced": qrm}).loc[
    ["cagr_pct", "ann_vol_pct", "sharpe", "max_drawdown_pct", "var95_1d_pct"]]
strat.to_csv(OUT / "py_rebalancing_comparison.csv")

# ------------------------------------------------------------------ Sharpe sensitivity to the risk-free rate
sens = pd.DataFrame({f"rf {int(rf*100)}%": {t: ((met.loc[t, "cagr_pct"] / 100) - rf) / (met.loc[t, "ann_vol_pct"] / 100)
                                            for t in ["PORTFOLIO", "NIFTY50"]} for rf in (0.05, 0.06, 0.07)})
sens.round(3).to_csv(OUT / "py_sharpe_sensitivity.csv")

nav_now = float(nav.iloc[-1])
summary = {"start_date": start, "end_date": str(px.index[-1].date()), "years": round(yrs, 2), "start_nav": round(float(nav.iloc[0])),
           "end_nav": round(nav_now), "var95_inr": round(nav_now * pm["var95_1d_pct"] / 100), "cvar95_inr": round(nav_now * pm["cvar95_1d_pct"] / 100),
           "diversification_ratio": round(div_ratio, 2), "effective_n": round(eff_n, 1), "port_vol_current_weights_pct": round(100 * np.sqrt(port_var), 2),
           "avg_pairwise_corr": round(float(corr.where(~np.eye(len(H), dtype=bool)).stack().mean()), 3)}
pd.Series(summary).to_csv(OUT / "py_summary.csv", header=["value"])
print(met.loc[["PORTFOLIO", "NIFTY50"]].T.to_string())
print(risk.round(1).sort_values("risk_contribution_pct", ascending=False).to_string())
print(strat.round(2)); print(sens.round(3)); print(summary)
