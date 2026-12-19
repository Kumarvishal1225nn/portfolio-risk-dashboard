"""Portfolio settings (assumptions are documented in the README and interview guide)."""
INITIAL_CAPITAL = 1_000_000          # INR 10 lakh
START_DATE = "2021-11-15"            # buy date (first trading day used)
END_DATE = "2026-11-13"              # last available close in the data
RISK_FREE = 0.06                     # 6.0 % p.a. - approx. average 91-day T-bill yield over the window (RBI auctions ~5.3-7 %)
TRADING_DAYS = 252
BENCHMARK = "NIFTY50"
