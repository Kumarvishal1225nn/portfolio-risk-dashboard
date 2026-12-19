"""
Step 4 - Power BI package: star-schema CSVs for import, and a rendered 3-page preview of the dashboard
(every number taken from the reconciled outputs, i.e. what the DAX measures must show).
"""
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT, FIG, PBI = ROOT / "outputs", ROOT / "figures", ROOT / "data" / "powerbi"
FIG.mkdir(exist_ok=True); PBI.mkdir(parents=True, exist_ok=True)
con = sqlite3.connect(ROOT / "data" / "portfolio.db")

# ---------------------------------------------------------------- model tables
pd.read_sql("SELECT * FROM securities", con).to_csv(PBI / "dim_security.csv", index=False)
pd.read_sql("SELECT * FROM positions", con).to_csv(PBI / "fact_position.csv", index=False)
fp = pd.read_sql("SELECT trade_date AS date, ticker, close, ret AS daily_return FROM v_daily_returns", con)
fp.to_csv(PBI / "fact_price.csv", index=False)
pd.read_sql("SELECT trade_date AS date, ticker, quantity, close, market_value FROM v_position_value", con).to_csv(PBI / "fact_position_value.csv", index=False)
port = pd.read_sql("""SELECT d.trade_date AS date, d.nav, d.ret, dd.running_peak, dd.drawdown, n.close AS nifty_close, n.ret AS nifty_ret
                      FROM v_portfolio_daily d JOIN v_portfolio_drawdown dd USING (trade_date)
                      JOIN v_daily_returns n ON n.trade_date = d.trade_date AND n.ticker = 'NIFTY50'""", con)
port.to_csv(PBI / "fact_portfolio.csv", index=False)
dates = pd.DataFrame({"date": pd.to_datetime(port.date)})
dates["year"] = dates.date.dt.year; dates["quarter"] = "Q" + dates.date.dt.quarter.astype(str)
dates["month_no"] = dates.date.dt.month; dates["month"] = dates.date.dt.strftime("%b"); dates["year_month"] = dates.date.dt.strftime("%Y-%m")
dates.to_csv(PBI / "dim_date.csv", index=False)
pd.read_csv(OUT / "py_correlation_matrix.csv").melt(id_vars="ticker", var_name="ticker_2", value_name="corr").to_csv(PBI / "correlation_long.csv", index=False)

# ---------------------------------------------------------------- dashboard preview
met = pd.read_csv(OUT / "py_metrics.csv", index_col=0)
rc = pd.read_csv(OUT / "py_risk_contribution.csv", index_col=0)
roll = pd.read_csv(OUT / "py_rolling.csv", parse_dates=["date"]).set_index("date")
summ = pd.read_csv(OUT / "py_summary.csv", index_col=0)["value"]
alloc = pd.read_csv(OUT / "sql_Q08_exposure_by_asset_class.csv")
drift = pd.read_csv(OUT / "sql_Q07_allocation_drift.csv")
corr = pd.read_csv(OUT / "py_correlation_matrix.csv", index_col=0)
sec = pd.read_sql("SELECT * FROM securities", con).set_index("ticker")
P = met.loc["PORTFOLIO"]

INK, INK2, GRID, PAGE = "#191919", "#666666", "#eeeeee", "#f4f6f9"
BLUE, ORANGE, AQUA, YELLOW, MAG, GREEN, VIOLET, RED = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"
AC = {"Indian Equity": BLUE, "India Equity ETF": AQUA, "International Equity ETF": VIOLET, "Gold ETF": YELLOW}
plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#cccccc", "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.spines.top": False, "axes.spines.right": False})


def card(fig, x, y, w, h, t, v, s=""):
    ax = fig.add_axes([x, y, w, h]); ax.set_xticks([]); ax.set_yticks([]); ax.set_facecolor("white")
    for sp in ax.spines.values():
        sp.set_visible(True); sp.set_color("#dddddd")
    ax.text(.07, .76, t, fontsize=9.5, color=INK2, transform=ax.transAxes)
    ax.text(.07, .33, v, fontsize=19, weight="bold", color=INK, transform=ax.transAxes)
    ax.text(.07, .09, s, fontsize=8.2, color=INK2, transform=ax.transAxes)


def panel(fig, rect, t):
    ax = fig.add_axes(rect); ax.set_facecolor("white"); ax.set_title(t, loc="left", fontsize=11.5, color=INK, pad=9)
    ax.grid(color=GRID); ax.set_axisbelow(True)
    return ax


def header(fig, t, s):
    fig.patch.set_facecolor(PAGE)
    fig.text(.03, .955, t, fontsize=19, weight="bold", color=INK); fig.text(.03, .925, s, fontsize=10, color=INK2)


slicer = f"{summ['start_date']} to {summ['end_date']}  ·  ₹10 lakh, buy-and-hold  ·  risk-free {6.0:.1f} %  ·  Slicers: Date range · Asset class · Holding"

# Page 1 - Overview
fig = plt.figure(figsize=(16, 9), dpi=130)
header(fig, "Portfolio Risk Dashboard | Overview", slicer)
cards = [("Portfolio value", f"₹{float(summ['end_nav'])/1e5:.2f} L", f"from ₹10.00 L · {P.total_return_pct:+.1f} %"),
         ("CAGR", f"{P.cagr_pct:.1f} %", f"Nifty 50: {met.loc['NIFTY50','cagr_pct']:.1f} %"),
         ("Volatility (ann.)", f"{P.ann_vol_pct:.1f} %", f"Nifty 50: {met.loc['NIFTY50','ann_vol_pct']:.1f} %"),
         ("Sharpe ratio", f"{P.sharpe:.2f}", f"Nifty 50: {met.loc['NIFTY50','sharpe']:.2f}"),
         ("Max drawdown", f"{P.max_drawdown_pct:.1f} %", f"Nifty 50: {met.loc['NIFTY50','max_drawdown_pct']:.1f} %"),
         ("Beta vs Nifty", f"{P.beta:.2f}", f"correlation {P.corr_nifty:.2f}"),
         ("1-day VaR 95 %", f"₹{float(summ['var95_inr'])/1e3:.1f}k", f"{P.var95_1d_pct:.2f} % of value")]
cw = 0.128
for i, (t, v, s) in enumerate(cards):
    card(fig, .03 + i * (cw + .006), .76, cw, .13, t, v, s)
ax = panel(fig, [.05, .4, .9, .3], "Growth of ₹10 lakh: portfolio vs Nifty 50")
ax.plot(roll.index, roll.nav / 1e5, color=BLUE, lw=2, label="Portfolio")
ax.plot(roll.index, roll.nifty_rebased / 1e5, color=INK2, lw=1.5, label="Nifty 50 (rebased)")
ax.set_ylabel("₹ lakh"); ax.legend(frameon=False, loc="upper left")
ax.text(roll.index[-1], roll.nav.iloc[-1] / 1e5, f"  {roll.nav.iloc[-1]/1e5:.2f}", va="center", fontsize=9, color=BLUE)
ax.text(roll.index[-1], roll.nifty_rebased.iloc[-1] / 1e5, f"  {roll.nifty_rebased.iloc[-1]/1e5:.2f}", va="center", fontsize=9, color=INK2)
ax = panel(fig, [.05, .06, .42, .26], "Drawdown from peak (%)")
ax.fill_between(roll.index, roll.drawdown_pct, 0, color=RED, alpha=.25, lw=0, label="Portfolio")
ax.plot(roll.index, roll.drawdown_pct, color=RED, lw=1)
ax.plot(roll.index, roll.nifty_drawdown_pct, color=INK2, lw=1, label="Nifty 50")
ax.legend(frameon=False, loc="lower left", fontsize=9)
ax = panel(fig, [.54, .06, .41, .26], "Rolling 3-month volatility (annualised %)")
ax.plot(roll.index, roll.rolling_vol_63d_pct, color=BLUE, lw=1.6, label="Portfolio")
ax.plot(roll.index, roll.nifty_rolling_vol_63d_pct, color=INK2, lw=1.2, label="Nifty 50")
ax.legend(frameon=False, fontsize=9, ncol=2, loc="lower right", bbox_to_anchor=(1, 1.0))
fig.savefig(FIG / "dashboard_p1_overview.png", facecolor=PAGE); plt.close(fig)

# Page 2 - Allocation & exposure
fig = plt.figure(figsize=(16, 9), dpi=130)
header(fig, "Portfolio Risk Dashboard | Allocation & Exposure", slicer)
ax = panel(fig, [.16, .52, .3, .33], "Exposure by asset class (current, % of holdings)")
a = alloc.sort_values("pct")
ax.barh(a.asset_class, a.pct, color=[AC[c] for c in a.asset_class], height=.6)
for y, (v, mv) in enumerate(zip(a.pct, a.market_value)):
    ax.text(v + .6, y, f"{v:.1f} %  (₹{mv/1e5:.2f} L)", va="center", fontsize=9, color=INK2)
ax.set_xlim(0, 65); ax.grid(axis="y", visible=False)
ax = panel(fig, [.52, .52, .44, .33], "Target vs current weight (drift from buy-and-hold)")
d = drift.sort_values("drift_pp")
y = np.arange(len(d))
ax.barh(y - .19, d.target_pct, .36, color="#c5d9f3", label="Target %")
ax.barh(y + .19, d.current_pct, .36, color=BLUE, label="Current %")
ax.set_yticks(y); ax.set_yticklabels(d.ticker, fontsize=8.5); ax.legend(frameon=False, fontsize=9, ncol=2, loc="lower right", bbox_to_anchor=(1, 1.0))
for yy, dp in zip(y, d.drift_pp):
    ax.text(max(d.target_pct.max(), d.current_pct.max()) + 1, yy, f"{dp:+.1f} pp", va="center", fontsize=8, color=RED if dp < 0 else GREEN)
ax.set_xlim(0, 24); ax.grid(axis="y", visible=False)
ax = panel(fig, [.05, .07, .9, .35], "Weight vs share of portfolio risk: who really drives volatility?")
r = rc.sort_values("risk_contribution_pct", ascending=False)
x = np.arange(len(r))
ax.bar(x - .2, r.weight_pct, .38, color="#c5d9f3", label="Weight %")
ax.bar(x + .2, r.risk_contribution_pct, .38, color=ORANGE, label="Risk contribution %")
ax.set_xticks(x); ax.set_xticklabels(r.index, fontsize=9); ax.legend(frameon=False, fontsize=9)
for xx, ratio in zip(x, r.risk_to_weight_ratio):
    ax.text(xx, max(r.weight_pct.max(), r.risk_contribution_pct.max()) + .8, f"×{ratio:.1f}", ha="center", fontsize=8, color=INK2)
ax.set_ylim(0, 23); ax.grid(axis="x", visible=False)
fig.text(.05, .015, f"Risk contribution = w_i·(Σw)_i / wᵀΣw, covariance from 5 years of daily returns. Diversification ratio {summ['diversification_ratio']} · "
         f"effective number of holdings {summ['effective_n']} · average pairwise correlation {summ['avg_pairwise_corr']}", fontsize=8.5, color=INK2)
fig.savefig(FIG / "dashboard_p2_allocation.png", facecolor=PAGE); plt.close(fig)

# Page 3 - Holdings comparison
fig = plt.figure(figsize=(16, 9), dpi=130)
header(fig, "Portfolio Risk Dashboard | Holdings Compared", slicer)
H = [t for t in met.index if t not in ("PORTFOLIO", "NIFTY50")]
ax = panel(fig, [.06, .53, .4, .33], "Risk vs return (bubble = current value)")
mv = drift.set_index("ticker").market_value
for t in H:
    c = AC[sec.loc[t, "asset_class"]]
    ax.scatter(met.loc[t, "ann_vol_pct"], met.loc[t, "cagr_pct"], s=mv[t] / 1500, color=c, alpha=.85, edgecolors="white", lw=1)
    ax.annotate(t, (met.loc[t, "ann_vol_pct"], met.loc[t, "cagr_pct"]), xytext=(6, 4), textcoords="offset points", fontsize=8, color=INK2)
for t, mk in [("PORTFOLIO", "*"), ("NIFTY50", "D")]:
    ax.scatter(met.loc[t, "ann_vol_pct"], met.loc[t, "cagr_pct"], s=140, marker=mk, color=INK)
    ax.annotate(t.title() if t == "PORTFOLIO" else "Nifty 50", (met.loc[t, "ann_vol_pct"], met.loc[t, "cagr_pct"]), xytext=(7, -10),
                textcoords="offset points", fontsize=8.5, weight="bold", color=INK)
ax.axhline(6, color=INK2, lw=.8, ls=":"); ax.text(27, 6.4, "risk-free 6 %", fontsize=8, color=INK2, ha="right")
ax.set_xlabel("Annualised volatility %"); ax.set_ylabel("CAGR %")
from matplotlib.lines import Line2D
ax.legend(handles=[Line2D([], [], marker="o", ls="", color=c, ms=8, label=k) for k, c in AC.items()], frameon=False, fontsize=8, loc="lower left")
ax = fig.add_axes([.54, .52, .42, .35]); ax.set_title("Correlation of daily returns", loc="left", fontsize=11.5, color=INK, pad=9)
from matplotlib.colors import LinearSegmentedColormap
cm = LinearSegmentedColormap.from_list("div", ["#e76624", "#f2f2f2", "#1b64be"])
C = corr.loc[H, H]
im = ax.imshow(C.values, cmap=cm, vmin=-1, vmax=1)
ax.set_xticks(range(len(H))); ax.set_xticklabels(H, rotation=60, ha="right", fontsize=7.5); ax.set_yticks(range(len(H))); ax.set_yticklabels(H, fontsize=7.5)
for i in range(len(H)):
    for j in range(len(H)):
        ax.text(j, i, f"{C.values[i, j]:.2f}", ha="center", va="center", fontsize=6.3, color=INK)
for sp in ax.spines.values():
    sp.set_visible(False)
ax = fig.add_axes([.05, .02, .9, .35]); ax.axis("off")
ax.set_title("Holdings scorecard (5 years, daily data)", loc="left", fontsize=11.5, color=INK)
cols = ["cagr_pct", "ann_vol_pct", "sharpe", "sortino", "max_drawdown_pct", "beta", "var95_1d_pct"]
tbl_rows = []
for t in sorted(H, key=lambda t: -met.loc[t, "sharpe"]) + ["PORTFOLIO", "NIFTY50"]:
    rr = met.loc[t]
    tbl_rows.append([t, sec.loc[t, "asset_class"] if t in sec.index else "-", f"{rr.cagr_pct:.1f}", f"{rr.ann_vol_pct:.1f}", f"{rr.sharpe:.2f}",
                     f"{rr.sortino:.2f}", f"{rr.max_drawdown_pct:.1f}", f"{rr.beta:.2f}", f"{rr.var95_1d_pct:.2f}"])
tb = ax.table(cellText=tbl_rows, colLabels=["Holding", "Asset class", "CAGR %", "Vol %", "Sharpe", "Sortino", "Max DD %", "Beta", "VaR95 1d %"],
              loc="upper left", cellLoc="left", colWidths=[.12, .2, .09, .09, .09, .09, .1, .08, .1])
tb.auto_set_font_size(False); tb.set_fontsize(8.3); tb.scale(1, 1.18)
for (rr_, cc), cell in tb.get_celld().items():
    cell.set_edgecolor("#e5e5e5")
    if rr_ == 0:
        cell.set_facecolor("#1F3864"); cell.get_text().set_color("white")
    elif tbl_rows[rr_ - 1][0] in ("PORTFOLIO", "NIFTY50"):
        cell.get_text().set_weight("bold"); cell.set_facecolor("#eef3fb")
fig.savefig(FIG / "dashboard_p3_holdings.png", facecolor=PAGE); plt.close(fig)
print("Power BI tables:", sorted(p.name for p in PBI.glob("*.csv")))
