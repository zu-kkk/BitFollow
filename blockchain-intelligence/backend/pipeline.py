from datetime import datetime, timedelta, timezone
from collections import defaultdict

from backend.bq_client import run_query
from backend.database import (
    get_cursor_timestamp,
    set_cursor_timestamp,
    upsert_block_summaries,
    upsert_wallet_block_activity,
    upsert_wallet_activity_summary,
    upsert_tx_edges,
    propagate_known_labels,
    prune_old_data,
)

BATCH_HOURS = 1
INITIAL_LOOKBACK_DAYS = 7   # one week of history on first run
PRUNE_KEEP_BLOCKS = 50      # keep raw per-block rows for last N blocks (fits Neon 0.5 GB free tier)


def _fetch_query(start_dt: datetime, end_dt: datetime) -> str:
    # The transactions table is partitioned by block_timestamp_month (DATE).
    # Filtering on block_timestamp alone never prunes partitions — the planner
    # only prunes when the partition column itself appears in the WHERE clause.
    # We add block_timestamp_month bounds so BigQuery reads at most 2 monthly
    # partitions, then the precise block_timestamp filter trims to the exact window.
    start       = start_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    end         = end_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
    start_month = start_dt.date().replace(day=1).isoformat()   # e.g. 2026-05-01
    end_month   = end_dt.date().replace(day=1).isoformat()
    return f"""
SELECT
  `hash`,
  block_number,
  block_timestamp,
  inputs,
  outputs,
  output_value,
  fee
FROM `bigquery-public-data.crypto_bitcoin.transactions`
WHERE block_timestamp_month >= '{start_month}'
  AND block_timestamp_month <= '{end_month}'
  AND block_timestamp >= TIMESTAMP('{start}')
  AND block_timestamp <  TIMESTAMP('{end}')
ORDER BY block_number, block_timestamp
"""


def _first_address(entry: dict) -> str | None:
    addrs = entry.get("addresses") or []
    return addrs[0] if addrs else None


def _process_rows(rows) -> tuple[list, list, list, list]:
    block_data: dict[int, dict] = {}
    # (address, block_number) → {inflow, outflow, block_ts}
    wallet_block: dict[tuple, dict] = {}
    # address → set of tx hashes (for accurate tx_count)
    wallet_txs: dict[str, set] = defaultdict(set)
    # address → set of counterparty addresses seen in the same tx
    wallet_peers: dict[str, set] = defaultdict(set)
    # directional edges between wallets for detection engine
    tx_edge_records: list[dict] = []

    for row in rows:
        bn   = row.block_number
        bt   = row.block_timestamp
        ov   = row.output_value or 0
        txid = row["hash"]

        # ── Block accumulation ───────────────────────────────────────────────
        if bn not in block_data:
            block_data[bn] = {
                "block_timestamp": bt,
                "tx_count": 0,
                "total_volume_sat": 0,
                "max_tx_sat": 0,
            }
        bd = block_data[bn]
        bd["tx_count"] += 1
        bd["total_volume_sat"] += ov
        if ov > bd["max_tx_sat"]:
            bd["max_tx_sat"] = ov

        # ── Inputs → sender outflow ──────────────────────────────────────────
        sender_addrs: list[str] = []
        for inp in (row.inputs or []):
            addr = _first_address(inp)
            val  = inp.get("value") or 0
            if not addr:
                continue
            key = (addr, bn)
            if key not in wallet_block:
                wallet_block[key] = {"inflow": 0, "outflow": 0, "block_ts": bt}
            wallet_block[key]["outflow"] += val
            wallet_txs[addr].add(txid)
            sender_addrs.append(addr)

        # ── Outputs → receiver inflow ────────────────────────────────────────
        receiver_addrs: list[tuple[str, int]] = []
        for out in (row.outputs or []):
            addr = _first_address(out)
            val  = out.get("value") or 0
            if not addr:
                continue
            key = (addr, bn)
            if key not in wallet_block:
                wallet_block[key] = {"inflow": 0, "outflow": 0, "block_ts": bt}
            wallet_block[key]["inflow"] += val
            wallet_txs[addr].add(txid)
            receiver_addrs.append((addr, val))

        # ── tx_edges: primary sender → each receiver ─────────────────────────
        # Using the first sender only avoids O(inputs×outputs) explosion on
        # large exchange consolidation transactions.
        if sender_addrs:
            primary = sender_addrs[0]
            for r_addr, r_val in receiver_addrs:
                if primary != r_addr:
                    tx_edge_records.append({
                        "tx_hash":      txid,
                        "block_number": bn,
                        "from_address": primary,
                        "to_address":   r_addr,
                        "value_sat":    r_val,
                    })

        # ── Counterparties: all addresses that appeared in the same tx ────────
        all_tx_addrs = set(sender_addrs) | {a for a, _ in receiver_addrs}
        for addr in all_tx_addrs:
            wallet_peers[addr] |= (all_tx_addrs - {addr})

    # ── Derived block fields ─────────────────────────────────────────────────
    wallets_per_block: dict[int, set] = defaultdict(set)
    for addr, bn in wallet_block:
        wallets_per_block[bn].add(addr)

    block_records = [
        {
            "block_number":     bn,
            "block_timestamp":  bd["block_timestamp"],
            "tx_count":         bd["tx_count"],
            "total_volume_sat": bd["total_volume_sat"],
            "unique_wallets":   len(wallets_per_block[bn]),
            "whale_dominance":  (
                bd["max_tx_sat"] / bd["total_volume_sat"]
                if bd["total_volume_sat"] > 0 else 0.0
            ),
        }
        for bn, bd in block_data.items()
    ]

    # ── Wallet-block activity rows ───────────────────────────────────────────
    wallet_block_records = [
        {
            "address":         addr,
            "block_number":    bn,
            "block_timestamp": data["block_ts"],
            "inflow_sat":      data["inflow"],
            "outflow_sat":     data["outflow"],
        }
        for (addr, bn), data in wallet_block.items()
    ]

    # ── Wallet summary (per-batch aggregation) ────────────────────────────────
    wallet_agg: dict[str, dict] = {}
    for (addr, bn), data in wallet_block.items():
        if addr not in wallet_agg:
            wallet_agg[addr] = {
                "total_inflow_sat":  0,
                "total_outflow_sat": 0,
                "first_seen_block":  bn,
                "last_seen_block":   bn,
            }
        wa = wallet_agg[addr]
        wa["total_inflow_sat"]  += data["inflow"]
        wa["total_outflow_sat"] += data["outflow"]
        wa["first_seen_block"]   = min(wa["first_seen_block"], bn)
        wa["last_seen_block"]    = max(wa["last_seen_block"],  bn)

    wallet_summary_records = [
        {
            "address":               addr,
            "total_inflow_sat":      wa["total_inflow_sat"],
            "total_outflow_sat":     wa["total_outflow_sat"],
            "tx_count":              len(wallet_txs[addr]),
            "unique_counterparties": len(wallet_peers[addr]),
            "first_seen_block":      wa["first_seen_block"],
            "last_seen_block":       wa["last_seen_block"],
        }
        for addr, wa in wallet_agg.items()
    ]

    return block_records, wallet_block_records, wallet_summary_records, tx_edge_records


def run_pipeline():
    now = datetime.now(timezone.utc)

    cursor = get_cursor_timestamp()
    if cursor:
        start_dt = datetime.fromisoformat(cursor)
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)
    else:
        start_dt = now - timedelta(days=INITIAL_LOOKBACK_DAYS)

    # Stay 5 minutes behind chain tip to avoid partial blocks
    end_dt = min(start_dt + timedelta(hours=BATCH_HOURS), now - timedelta(minutes=5))

    if start_dt >= end_dt:
        print("[PIPELINE] Already up to date.")
        return

    print(f"[PIPELINE] Fetching {start_dt.isoformat()} → {end_dt.isoformat()}")

    rows = list(
        run_query(
            _fetch_query(start_dt, end_dt),
            dry_run_first=True,
            limit_gb=10.0,
        )
    )

    if not rows:
        print("[PIPELINE] No rows in window — advancing cursor.")
        set_cursor_timestamp(end_dt.isoformat())
        return

    block_records, wallet_block_records, wallet_summary_records, tx_edge_records = _process_rows(rows)

    upsert_block_summaries(block_records)
    upsert_wallet_block_activity(wallet_block_records)
    upsert_wallet_activity_summary(wallet_summary_records)
    upsert_tx_edges(tx_edge_records)
    propagate_known_labels()
    set_cursor_timestamp(end_dt.isoformat())

    print(
        f"[PIPELINE] Done — "
        f"{len(block_records)} blocks, "
        f"{len(wallet_block_records)} wallet-block rows, "
        f"{len(wallet_summary_records)} unique wallets, "
        f"{len(tx_edge_records)} edges"
    )

    # Detection reads wallet_block_activity/tx_edges — run it before pruning those tables.
    from backend.detection import run_detection
    run_detection()

    prune_old_data(keep_blocks=PRUNE_KEEP_BLOCKS)
