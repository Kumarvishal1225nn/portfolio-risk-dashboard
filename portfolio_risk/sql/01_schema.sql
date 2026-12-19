-- =====================================================================
-- 01_schema.sql  -  Portfolio risk database (SQLite; standard SQL + window functions)
-- =====================================================================
DROP VIEW IF EXISTS v_portfolio_drawdown;
DROP VIEW IF EXISTS v_portfolio_daily;
DROP VIEW IF EXISTS v_position_value;
DROP VIEW IF EXISTS v_daily_returns;
DROP TABLE IF EXISTS positions;
DROP TABLE IF EXISTS prices;
DROP TABLE IF EXISTS securities;
DROP TABLE IF EXISTS portfolio_meta;

CREATE TABLE securities (
    ticker        TEXT PRIMARY KEY,
    name          TEXT NOT NULL,
    asset_class   TEXT NOT NULL,          -- Indian Equity / India Equity ETF / International Equity ETF / Gold ETF / Benchmark
    sector        TEXT NOT NULL,
    target_weight REAL NOT NULL CHECK (target_weight BETWEEN 0 AND 1),
    is_benchmark  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE prices (                      -- NSE end-of-day, split/bonus adjusted (not dividend adjusted)
    ticker      TEXT NOT NULL REFERENCES securities(ticker),
    trade_date  TEXT NOT NULL,             -- ISO yyyy-mm-dd
    open REAL, high REAL, low REAL,
    close       REAL NOT NULL CHECK (close > 0),
    volume      INTEGER,
    PRIMARY KEY (ticker, trade_date)
);
CREATE INDEX ix_prices_date ON prices(trade_date);

CREATE TABLE positions (                   -- buy-and-hold: whole units bought on START_DATE
    ticker     TEXT PRIMARY KEY REFERENCES securities(ticker),
    buy_date   TEXT NOT NULL,
    buy_price  REAL NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0),
    cost       REAL NOT NULL
);

CREATE TABLE portfolio_meta (k TEXT PRIMARY KEY, v TEXT);   -- capital, cash left over, risk-free rate, dates
