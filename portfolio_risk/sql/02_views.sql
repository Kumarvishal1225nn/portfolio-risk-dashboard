-- =====================================================================
-- 02_views.sql  -  Reusable views: daily returns, position values, portfolio NAV, drawdown
-- =====================================================================

-- Daily simple return per security: close / previous close - 1  (LAG over each ticker's own dates)
CREATE VIEW v_daily_returns AS
SELECT ticker, trade_date, close,
       close / LAG(close) OVER (PARTITION BY ticker ORDER BY trade_date) - 1 AS ret
FROM prices
WHERE trade_date >= (SELECT v FROM portfolio_meta WHERE k = 'start_date');

-- Market value of each position every day (buy-and-hold quantities)
CREATE VIEW v_position_value AS
SELECT p.trade_date, p.ticker, s.asset_class, s.sector, q.quantity, p.close, q.quantity * p.close AS market_value
FROM prices p
JOIN positions q USING (ticker)
JOIN securities s USING (ticker)
WHERE p.trade_date >= q.buy_date;

-- Portfolio NAV (positions + uninvested cash) and daily return
CREATE VIEW v_portfolio_daily AS
WITH nav AS (
  SELECT trade_date, SUM(market_value) + (SELECT CAST(v AS REAL) FROM portfolio_meta WHERE k = 'cash') AS nav,
         COUNT(*) AS n_positions
  FROM v_position_value GROUP BY trade_date
)
SELECT trade_date, nav, n_positions,
       nav / LAG(nav) OVER (ORDER BY trade_date) - 1 AS ret
FROM nav;

-- Drawdown: distance from the running peak (window MAX)
CREATE VIEW v_portfolio_drawdown AS
SELECT trade_date, nav,
       MAX(nav) OVER (ORDER BY trade_date ROWS UNBOUNDED PRECEDING) AS running_peak,
       nav / MAX(nav) OVER (ORDER BY trade_date ROWS UNBOUNDED PRECEDING) - 1 AS drawdown
FROM v_portfolio_daily;
