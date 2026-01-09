USE quant_db;
CREATE STABLE IF NOT EXISTS index_daily (
    ts TIMESTAMP,
    open DOUBLE,
    high DOUBLE,
    low DOUBLE,
    close DOUBLE,
    vol DOUBLE,
    amount DOUBLE
) TAGS (
    code VARCHAR(20),
    market VARCHAR(10)
);




