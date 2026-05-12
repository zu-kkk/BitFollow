# BitFollow — Bitcoin Intelligence Platform

A Bitcoin transaction intelligence platform that ingests on-chain data from Google BigQuery, detects suspicious wallet behaviour using rule-based heuristics, and visualises it through a web interface.

**Any Bitcoin address can be searched** — tracked wallets get full analytics (risk score, flags, timeline, transaction trace); any other address falls back to a live [Blockstream](https://blockstream.info) lookup.

---

## What it does

- Pulls Bitcoin transaction data from Google BigQuery's public blockchain dataset
- Stores aggregated block and wallet data in PostgreSQL (Neon)
- Runs 6 detection algorithms to flag suspicious wallets and assign 0–100 risk scores
- Exposes a REST API serving wallet profiles, block explorer data, and transaction traces
- Dashboard shows flagged wallets, top-volume addresses, and block-by-block analytics

## Tech Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, Tailwind CSS v4, Recharts, D3 |
| Backend | FastAPI, APScheduler |
| Database | PostgreSQL — [Neon](https://neon.tech) free tier |
| Blockchain data | Google BigQuery — `bigquery-public-data.crypto_bitcoin` |
| Live wallet fallback | Blockstream Esplora API (no key required) |

---

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- A free [Neon](https://neon.tech) PostgreSQL database — create one at neon.tech, copy the connection string
- *(For live data)* A Google Cloud project with BigQuery API enabled and a service account key

**You can run without BigQuery.** On first startup the database is seeded with 20 real Bitcoin blocks (from the April 2024 halving) and 80+ labelled known addresses (exchanges, mixers, seized wallets). The full pipeline requires BigQuery credentials.

---

### 1. Clone and install

```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd blockchain-intelligence

# Backend
python -m venv venv
source venv/bin/activate        # Windows: .\venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Frontend
cd frontend
npm install
cd ..
```

### 2. Configure environment

**Backend** — copy the example and fill in your values:

```bash
cp .env.example .env
```

Edit `.env`:

```env
PROJECT_ID=your-gcp-project-id
GOOGLE_APPLICATION_CREDENTIALS=credentials.json
DATABASE_URL=postgresql://user:password@host/dbname?sslmode=require
```

Place your GCP service account JSON file at `blockchain-intelligence/credentials.json`.

> **Getting BigQuery credentials:**
> 1. Go to [console.cloud.google.com](https://console.cloud.google.com) → Create a project
> 2. Enable the BigQuery API
> 3. IAM & Admin → Service Accounts → Create → grant **BigQuery Data Viewer** + **BigQuery Job User** roles
> 4. Create a key → JSON → download and save as `credentials.json`

**Frontend** — copy the example:

```bash
cp frontend/.env.local.example frontend/.env.local
```

The default (`http://localhost:8000`) works for local development.

### 3. Run

Open two terminals from the `blockchain-intelligence/` directory:

**Terminal 1 — Backend:**
```bash
.\venv\Scripts\Activate.ps1   # or: source venv/bin/activate
uvicorn backend.main:app --reload
```

On startup the backend will:
- Create the database schema
- Seed 80+ known addresses and 20 sample blocks automatically
- Start the hourly pipeline scheduler (fetches BigQuery → Neon)

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### 4. Load data

On the dashboard, an **"Initialise Pipeline"** banner appears if no live data exists. Click it to fetch up to 7 days of real Bitcoin blocks from BigQuery into your database. Each click processes one hour; it loops automatically until caught up.

> The pipeline scans ~6–7 GB of BigQuery data per hour-window. Google's free tier covers 1 TB/month (~150 hourly runs). Monitor usage at [console.cloud.google.com/bigquery](https://console.cloud.google.com/bigquery).

---

## Deployment (free hosting)

You can serve the app publicly for free without needing a persistent server:

**Architecture:**
- Push data to Neon from your local machine whenever you want to refresh
- Host the API (read-only from Neon) on Render or Fly.io
- Host the frontend on Vercel

### Frontend → Vercel (free, recommended)

1. Go to [vercel.com](https://vercel.com) → New Project → import your GitHub repo
2. Set **Root Directory** to `blockchain-intelligence/frontend`
3. Add environment variable: `NEXT_PUBLIC_API_URL` = your backend URL
4. Deploy — Vercel handles everything automatically

### Backend → Render (free tier)

1. Go to [render.com](https://render.com) → New Web Service → connect your repo
2. Set **Root Directory**: `blockchain-intelligence`
3. **Build command**: `pip install -r requirements.txt`
4. **Start command**: `uvicorn backend.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables:

| Variable | Value |
|---|---|
| `DATABASE_URL` | your Neon connection string |
| `PROJECT_ID` | your GCP project ID |
| `DISABLE_SCHEDULER` | `true` |
| `GOOGLE_CREDENTIALS_JSON` | contents of `credentials.json` as a single string |

To get the credentials as a single line (PowerShell):
```powershell
(Get-Content credentials.json -Raw) -replace "`r`n","" -replace "`n",""
```

> **Free tier note:** Render's free tier sleeps after 15 minutes of inactivity — the first request after idle takes ~30 seconds to wake up. This is fine for a portfolio project. Use [Fly.io](https://fly.io) for always-on free hosting.

### Keeping data fresh

With `DISABLE_SCHEDULER=true` on the hosted server, run the pipeline locally to push new data:

```bash
# From blockchain-intelligence/ with venv activated:
uvicorn backend.main:app --reload
# Then click "Catch Up" on the dashboard, or let the scheduler run
# Shut down when done — data stays in Neon
```

---

## Detection Engine

Six rule-based detectors flag suspicious wallet behaviour:

| Flag | What it detects | Max risk contribution |
|---|---|---|
| `circular_flow` | Funds returning to origin within 3 hops | 40 pts |
| `fan_out` | Sending to 20+ distinct recipients in one block | 35 pts |
| `burst` | Active in 15%+ of recent blocks | 25 pts |
| `bot_pattern` | Suspiciously uniform transaction timing | 20 pts |
| `dormant_spike` | Long-dormant wallet suddenly reactivates | 20 pts |
| `dusting` | Receiving many sub-546 sat outputs | 15 pts |

Risk scores are 0–100. Exchange and service wallets are excluded. Detection runs automatically after each pipeline batch.

---

## API Reference

| Method | Path | Description |
|---|---|---|
| `GET` | `/wallet/{address}` | Full wallet profile — BTC flows, risk score, flags |
| `GET` | `/wallet/{address}/timeline` | Block-by-block inflow/outflow history |
| `GET` | `/wallet/{address}/trace` | 2-hop transaction path trace |
| `GET` | `/wallet/{address}/flags` | All flags for a wallet |
| `GET` | `/blocks/recent` | Recently ingested blocks |
| `GET` | `/blocks/{number}` | Single block summary |
| `GET` | `/blocks/{number}/wallets` | Top wallets active in a block |
| `GET` | `/flagged` | Wallets with non-zero risk score |
| `GET` | `/hotspots` | Highest-volume wallets |
| `POST` | `/pipeline/run` | Manually trigger one pipeline batch |
| `POST` | `/detection/run` | Manually run detection against current data |
| `GET` | `/pipeline/status` | Scheduler status and pipeline cursor |
| `GET` | `/health` | Backend health check |

Interactive docs at [http://localhost:8000/docs](http://localhost:8000/docs).

---

## Project Structure

```
blockchain-intelligence/
├── backend/
│   ├── main.py           # FastAPI app + scheduler
│   ├── pipeline.py       # BigQuery ingestion (1h window per run)
│   ├── detection.py      # 6 detectors + risk scorer
│   ├── database.py       # Schema, queries, seed runner, pruner
│   ├── bq_client.py      # BigQuery client with dry-run cost guard
│   ├── models.py         # Pydantic response models
│   ├── seed.sql          # 80+ known addresses + 20 sample blocks
│   ├── seed_addresses.py # (reference) known address list
│   └── routers/
│       ├── wallets.py    # /wallet endpoints
│       ├── blocks.py     # /blocks endpoints
│       └── intelligence.py  # /flagged, /hotspots
├── frontend/
│   └── src/
│       ├── app/          # Next.js pages
│       │   ├── page.tsx              # Dashboard
│       │   ├── blocks/page.tsx       # Block explorer
│       │   ├── blocks/[block_number] # Block detail
│       │   ├── wallet/[address]      # Wallet profile
│       │   ├── flagged/page.tsx      # Flagged wallets
│       │   └── graph/page.tsx        # Network graph
│       ├── components/   # UI components
│       ├── lib/          # API client, formatters
│       └── types/        # TypeScript types
├── .env                  # Backend secrets — never commit
├── .env.example          # Template — safe to commit
├── credentials.json      # GCP service account key — never commit
└── requirements.txt
```

---

## Notes

**Data freshness:** The pipeline processes one hour of Bitcoin history per run. The cursor is stored in the database, so restarts pick up exactly where they left off.

**Storage:** Raw per-block data (`wallet_block_activity`, `tx_edges`) is pruned to the last 50 blocks after each run to stay within Neon's 0.5 GB free tier. Wallet summaries and block headers accumulate indefinitely.

**Wallet search scope:** Addresses not yet ingested fall back to a live Blockstream API lookup — these show balance and tx count but no risk score or timeline.
