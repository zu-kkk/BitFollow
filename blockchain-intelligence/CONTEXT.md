# Blockchain Intelligence Platform

## Stack
- Backend: FastAPI + APScheduler
- Database: PostgreSQL (TBD)
- Data: Google BigQuery (bigquery-public-data.crypto_bitcoin)
- Frontend: Next.js + Tailwind + Recharts + D3

## Architecture
- Incremental batch jobs pull new Bitcoin blocks every hour
- Results stored in PostgreSQL, served via FastAPI
- No live BigQuery queries from frontend — always pre-computed

## Current State
- [ ] GCP project created
- [ ] BigQuery access verified
- [ ] Project structure initialized
- [ ] BQ client with dry-run guard
- [ ] First real query (inputs/outputs with addresses)

## Key Decisions
- Satoshis → divide by 100,000,000 for BTC display
- Partition filter always on block_timestamp as raw range
- Never wrap timestamp in DATE() function
- Start from last 1,000 blocks, grow forward
- Risk scores versioned (timestamped, not overwritten)

## Bitcoin Schema
transactions table:
  - hash, block_number, block_timestamp
  - inputs: array[{address, value}]
  - outputs: array[{address, value}]
  - input_value, output_value, fee (in satoshis)