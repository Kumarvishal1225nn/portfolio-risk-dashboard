-- =====================================================================
-- 03_risk_queries.sql - return and risk metrics computed in SQL.
-- Python (src/03_risk_python.py) recomputes the same numbers independently;
-- src/02_run_sql.py reconciles the two.  Marker line = two dashes, space, @@, name.
-- Sample standard deviation: sqrt( (Σx² − n·mean²) / (n − 1) )   (SQLite has no STDEV)
-- =====================================================================

-- @@ Q01_holding_returns_risk
-- Per security: total return, CAGR, annualised volatility, Sharpe (rf from portfolio_meta)
WITH r AS (SELECT ticker, ret FROM v_daily_returns WHERE ret IS NOT NULL),
     stats AS (SELECT ticker, COUNT(*) AS n, AVG(ret) AS mean_ret,
                      SQRT((SUM(ret*ret) - COUNT(*)*AVG(ret)*AVG(ret)) / (COUNT(*) - 1)) AS sd
               FROM r GROUP BY ticker),
     ends AS (SELECT ticker,
                     MAX(CASE WHEN trade_date = (SELECT v FROM portfolio_meta WHERE k='start_date') THEN close END) AS p0,
                     MAX(CASE WHEN trade_date = (SELECT MAX(trade_date) FROM prices) THEN close END) AS p1
              FROM prices GROUP BY ticker),
     yrs AS (SELECT (JULIANDAY((SELECT MAX(trade_date) FROM prices)) - JULIANDAY((SELECT v FROM portfolio_meta WHERE k='start_date'))) / 365.25 AS y),
     rf AS (SELECT CAST(v AS REAL) AS rf FROM portfolio_meta WHERE k='risk_free')
SELECT s.ticker, sec.asset_class, stats.n AS days,
       ROUND(100 * (e.p1 / e.p0 - 1), 2)                                   AS total_return_pct,
       ROUND(100 * (POWER(e.p1 / e.p0, 1.0 / yrs.y) - 1), 2)               AS cagr_pct,
       ROUND(100 * stats.sd * SQRT(252), 2)                                AS ann_vol_pct,
       ROUND(((POWER(e.p1 / e.p0, 1.0 / yrs.y) - 1) - rf.rf) / (stats.sd * SQRT(252)), 3) AS sharpe
FROM stats JOIN ends e USING (ticker) JOIN securities sec USING (ticker)
     CROSS JOIN yrs CROSS JOIN rf
     JOIN (SELECT ticker FROM securities) s USING (ticker)
ORDER BY sharpe DESC;

-- @@ Q02_portfolio_summary
WITH r AS (SELECT ret FROM v_portfolio_daily WHERE ret IS NOT NULL),
     st AS (SELECT COUNT(*) n, AVG(ret) m, SQRT((SUM(ret*ret) - COUNT(*)*AVG(ret)*AVG(ret)) / (COUNT(*) - 1)) sd FROM r),
     e AS (SELECT (SELECT CAST(v AS REAL) FROM portfolio_meta WHERE k='capital') AS nav0,
                  (SELECT nav FROM v_portfolio_daily ORDER BY trade_date DESC LIMIT 1) AS nav1),
     yrs AS (SELECT (JULIANDAY((SELECT MAX(trade_date) FROM v_portfolio_daily)) - JULIANDAY((SELECT MIN(trade_date) FROM v_portfolio_daily))) / 365.25 AS y),
     rf AS (SELECT CAST(v AS REAL) AS rf FROM portfolio_meta WHERE k='risk_free')
SELECT ROUND(e.nav0) AS start_value, ROUND(e.nav1) AS end_value,
       ROUND(100 * (e.nav1 / e.nav0 - 1), 2) AS total_return_pct,
       ROUND(100 * (POWER(e.nav1 / e.nav0, 1 / yrs.y) - 1), 2) AS cagr_pct,
       ROUND(100 * st.sd * SQRT(252), 2) AS ann_vol_pct,
       ROUND(((POWER(e.nav1 / e.nav0, 1 / yrs.y) - 1) - rf.rf) / (st.sd * SQRT(252)), 3) AS sharpe,
       (SELECT ROUND(100 * MIN(drawdown), 2) FROM v_portfolio_drawdown) AS max_drawdown_pct,
       (SELECT trade_date FROM v_portfolio_drawdown ORDER BY drawdown LIMIT 1) AS max_dd_date
FROM st CROSS JOIN e CROSS JOIN yrs CROSS JOIN rf;

-- @@ Q03_max_drawdown_by_security
-- Running peak with a window MAX, then the deepest fall below it
WITH dd AS (
  SELECT ticker, trade_date, close,
         close / MAX(close) OVER (PARTITION BY ticker ORDER BY trade_date ROWS UNBOUNDED PRECEDING) - 1 AS drawdown
  FROM prices WHERE trade_date >= (SELECT v FROM portfolio_meta WHERE k='start_date')
), worst AS (
  SELECT ticker, trade_date, drawdown, ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY drawdown) AS rn FROM dd
)
SELECT ticker, ROUND(100 * drawdown, 2) AS max_drawdown_pct, trade_date AS trough_date
FROM worst WHERE rn = 1 ORDER BY max_drawdown_pct;

-- @@ Q04_beta_vs_nifty
-- beta = cov(r_i, r_m) / var(r_m); correlation with the benchmark, aligned on date
WITH r AS (SELECT a.ticker, a.ret AS ri, b.ret AS rm
           FROM v_daily_returns a JOIN v_daily_returns b ON a.trade_date = b.trade_date AND b.ticker = 'NIFTY50'
           WHERE a.ret IS NOT NULL AND b.ret IS NOT NULL AND a.ticker <> 'NIFTY50'
           UNION ALL
           SELECT 'PORTFOLIO', p.ret, b.ret FROM v_portfolio_daily p
           JOIN v_daily_returns b ON p.trade_date = b.trade_date AND b.ticker = 'NIFTY50' WHERE p.ret IS NOT NULL AND b.ret IS NOT NULL),
     s AS (SELECT ticker, COUNT(*) n, AVG(ri) mi, AVG(rm) mm, AVG(ri*rm) mim, AVG(ri*ri) mii, AVG(rm*rm) mmm FROM r GROUP BY ticker)
SELECT ticker,
       ROUND((mim - mi*mm) / (mmm - mm*mm), 3) AS beta,
       ROUND((mim - mi*mm) / SQRT((mii - mi*mi) * (mmm - mm*mm)), 3) AS corr_with_nifty
FROM s ORDER BY beta DESC;

-- @@ Q05_correlation_pairs
-- Full pairwise correlation matrix with a self-join (long format)
WITH r AS (SELECT ticker, trade_date, ret FROM v_daily_returns WHERE ret IS NOT NULL AND ticker <> 'NIFTY50'),
     p AS (SELECT a.ticker AS t1, b.ticker AS t2, a.ret AS x, b.ret AS y
           FROM r a JOIN r b ON a.trade_date = b.trade_date)
SELECT t1, t2, ROUND((AVG(x*y) - AVG(x)*AVG(y)) / SQRT((AVG(x*x) - AVG(x)*AVG(x)) * (AVG(y*y) - AVG(y)*AVG(y))), 3) AS corr
FROM p GROUP BY t1, t2 ORDER BY t1, t2;

-- @@ Q06_calendar_year_returns
-- Year return = last close of the year / last close of the previous year (first year from buy date)
WITH yl AS (
  SELECT ticker, strftime('%Y', trade_date) AS yr, close,
         ROW_NUMBER() OVER (PARTITION BY ticker, strftime('%Y', trade_date) ORDER BY trade_date DESC) AS rn
  FROM prices WHERE trade_date >= (SELECT v FROM portfolio_meta WHERE k='start_date')
  UNION ALL
  SELECT 'PORTFOLIO', strftime('%Y', trade_date), nav,
         ROW_NUMBER() OVER (PARTITION BY strftime('%Y', trade_date) ORDER BY trade_date DESC)
  FROM v_portfolio_daily
), ye AS (SELECT ticker, yr, close FROM yl WHERE rn = 1),
   base AS (SELECT p.ticker, p.close FROM prices p WHERE p.trade_date = (SELECT v FROM portfolio_meta WHERE k='start_date')
            UNION ALL SELECT 'PORTFOLIO', CAST((SELECT v FROM portfolio_meta WHERE k='capital') AS REAL))
SELECT ye.ticker, ye.yr,
       ROUND(100 * (ye.close / COALESCE(LAG(ye.close) OVER (PARTITION BY ye.ticker ORDER BY ye.yr), b.close) - 1), 2) AS return_pct
FROM ye JOIN base b USING (ticker) ORDER BY ye.ticker, ye.yr;

-- @@ Q07_allocation_drift
-- Target weight vs current weight (buy-and-hold lets winners grow)
WITH last AS (SELECT * FROM v_position_value WHERE trade_date = (SELECT MAX(trade_date) FROM v_position_value)),
     tot AS (SELECT SUM(market_value) + (SELECT CAST(v AS REAL) FROM portfolio_meta WHERE k='cash') AS nav FROM last)
SELECT l.ticker, l.asset_class, l.sector, ROUND(l.market_value) AS market_value,
       ROUND(100 * s.target_weight, 1) AS target_pct, ROUND(100 * l.market_value / tot.nav, 1) AS current_pct,
       ROUND(100 * (l.market_value / tot.nav - s.target_weight), 1) AS drift_pp,
       ROUND(l.market_value - q.cost) AS unrealised_pnl
FROM last l JOIN securities s USING (ticker) JOIN positions q USING (ticker) CROSS JOIN tot
ORDER BY drift_pp DESC;

-- @@ Q08_exposure_by_asset_class
WITH last AS (SELECT * FROM v_position_value WHERE trade_date = (SELECT MAX(trade_date) FROM v_position_value))
SELECT asset_class, ROUND(SUM(market_value)) AS market_value,
       ROUND(100.0 * SUM(market_value) / SUM(SUM(market_value)) OVER (), 1) AS pct
FROM last GROUP BY asset_class ORDER BY market_value DESC;

-- @@ Q09_monthly_portfolio_returns
WITH m AS (SELECT strftime('%Y-%m', trade_date) AS ym, nav,
                  ROW_NUMBER() OVER (PARTITION BY strftime('%Y-%m', trade_date) ORDER BY trade_date DESC) rn
           FROM v_portfolio_daily)
SELECT ym, ROUND(nav) AS month_end_nav,
       ROUND(100 * (nav / LAG(nav) OVER (ORDER BY ym) - 1), 2) AS month_return_pct
FROM m WHERE rn = 1 ORDER BY ym;

-- @@ Q10_worst_days
SELECT trade_date, ROUND(100 * ret, 2) AS portfolio_ret_pct,
       (SELECT ROUND(100 * ret, 2) FROM v_daily_returns WHERE ticker='NIFTY50' AND trade_date = p.trade_date) AS nifty_ret_pct
FROM v_portfolio_daily p WHERE ret IS NOT NULL ORDER BY ret LIMIT 10;
