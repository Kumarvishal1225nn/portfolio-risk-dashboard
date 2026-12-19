"""Step 2 - Run every SQL risk query and save each result to outputs/sql_<name>.csv"""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
con = sqlite3.connect(ROOT / "data" / "portfolio.db")
for block in (ROOT / "sql" / "03_risk_queries.sql").read_text().split("-- @@ ")[1:]:
    name, sql = block.split("\n", 1)
    df = pd.read_sql(sql, con)
    df.to_csv(ROOT / "outputs" / f"sql_{name.strip()}.csv", index=False)
    print(f"\n--- {name.strip()} ({len(df)} rows)")
    print(df.head(14).to_string(index=False))
con.close()
