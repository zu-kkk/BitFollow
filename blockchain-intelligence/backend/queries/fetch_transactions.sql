-- Fetch raw Bitcoin transactions for a time window.
-- Uses @start_ts / @end_ts query parameters (TIMESTAMP type).
-- block_timestamp filters enable partition pruning — never wrap in DATE().
-- All monetary values are in satoshis (divide by 1e8 for BTC).

SELECT
  `hash`,
  block_number,
  block_timestamp,
  inputs,          -- ARRAY<STRUCT<addresses ARRAY<STRING>, value INT64, ...>>
  outputs,         -- ARRAY<STRUCT<addresses ARRAY<STRING>, value INT64, ...>>
  output_value,    -- total outputs in satoshis
  fee              -- in satoshis
FROM `bigquery-public-data.crypto_bitcoin.transactions`
WHERE block_timestamp >= @start_ts
  AND block_timestamp <  @end_ts
ORDER BY block_number, block_timestamp
