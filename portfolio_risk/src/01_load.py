"""
Step 1 - Load NSE prices + holdings into SQLite, buy the portfolio on START_DATE, create views,
and run data-quality checks.
Run: python src/01_load.py
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "config"))
from settings import END_DATE, INITIAL_CAPITAL, RISK_FREE, START_DATE  # noqa: E402

OUT = ROOT / "outputs"; OUT.mkdir(exist_ok=True)
DB = ROOT / "data" / "portfolio.db"
if DB.exists():
    DB.unlink()
con = sqlite3.connect(DB)
con.executescript((ROOT / "sql" / "01_schema.sql").read_text())

hold = pd.read_csv(ROOT / "config" / "holdings.csv")
sec = hold.assign(is_benchmark=0)
sec = pd.concat([sec, pd.DataFrame([{"ticker": "NIFTY50", "name": "NIFTY 50 Index", "asset_class": "Benchmark",
                                     "sector": "Benchmark", "target_weight": 0, "is_benchmark": 1}])])
sec.to_sql("securities", con, if_exists="append", index=False)

frames, dq = [], []
files = {t: ROOT / "data" / "raw" / f"{t.lower()}.csv" for t in hold.ticker} | {"NIFTY50": ROOT / "data" / "raw" / "nifty50_index.csv"}
for t, f in files.items():
    d = pd.read_csv(f, parse_dates=["Date"])
    d = d[(d.Date >= "2021-11-01") & (d.Date <= END_DATE)]
    d = d.rename(columns={"Date": "trade_date", "Open": "open", "High": "high", "Low": "low", "Close": "close", "Volume": "volume"})
    d["ticker"] = t
    r = d.close.pct_change()
    big = d.loc[r.abs() > 0.09, "trade_date"].dt.strftime("%Y-%m-%d").tolist()
    dq.append({"ticker": t, "rows": len(d), "first": d.trade_date.min().date(), "last": d.trade_date.max().date(),
               "duplicate_dates": int(d.trade_date.duplicated().sum()), "non_positive_close": int((d.close <= 0).sum()),
               "moves_over_9pct": ", ".join(big) if big else "-"})
    d["trade_date"] = d.trade_date.dt.strftime("%Y-%m-%d")
    frames.append(d[["ticker", "trade_date", "open", "high", "low", "close", "volume"]])
prices = pd.concat(frames)
prices.to_sql("prices", con, if_exists="append", index=False)

# calendar alignment: every security should trade on every benchmark day
cal = set(prices.loc[prices.ticker == "NIFTY50", "trade_date"])
for row in dq:
    days = set(prices.loc[prices.ticker == row["ticker"], "trade_date"])
    row["missing_vs_benchmark_days"] = len(cal - days)
    row["extra_days"] = len(days - cal)
dq = pd.DataFrame(dq)
dq.to_csv(OUT / "data_quality.csv", index=False)

# buy on the first trading day >= START_DATE, whole units, leftover stays as cash
buy_day = min(d for d in cal if d >= START_DATE)
px = prices[prices.trade_date == buy_day].set_index("ticker").close
pos = hold.assign(buy_date=buy_day, buy_price=hold.ticker.map(px))
pos["quantity"] = (INITIAL_CAPITAL * pos.target_weight // pos.buy_price).astype(int)
pos["cost"] = pos.quantity * pos.buy_price
cash = INITIAL_CAPITAL - pos.cost.sum()
pos[["ticker", "buy_date", "buy_price", "quantity", "cost"]].to_sql("positions", con, if_exists="append", index=False)
pd.DataFrame([("capital", INITIAL_CAPITAL), ("cash", cash), ("start_date", buy_day), ("end_date", END_DATE),
              ("risk_free", RISK_FREE)], columns=["k", "v"]).to_sql("portfolio_meta", con, if_exists="append", index=False)
con.executescript((ROOT / "sql" / "02_views.sql").read_text())
con.commit()
print(dq.to_string(index=False))
print(f"\nbought on {buy_day}: invested {pos.cost.sum():,.2f}, cash left {cash:,.2f}")
print(pos[["ticker", "buy_price", "quantity", "cost"]].to_string(index=False))
con.close()
