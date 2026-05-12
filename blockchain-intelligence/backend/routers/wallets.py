import json
import urllib.request
from fastapi import APIRouter, HTTPException, Query
from backend.database import get_connection
from backend.models import FlagOut, TimelinePoint, TraceHop, TraceResult, WalletProfile, to_btc

router = APIRouter(prefix="/wallet", tags=["wallets"])


def _blockstream_lookup(address: str) -> dict | None:
    """Fetch wallet stats from Blockstream Esplora — no API key required."""
    try:
        url = f"https://blockstream.info/api/address/{address}"
        req = urllib.request.Request(url, headers={"User-Agent": "BitFollow/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read())
        stats = data.get("chain_stats", {})
        return {
            "funded_txo_sum": stats.get("funded_txo_sum") or 0,
            "spent_txo_sum":  stats.get("spent_txo_sum")  or 0,
            "tx_count":       stats.get("tx_count")        or 0,
        }
    except Exception:
        return None


@router.get("/{address}", response_model=WalletProfile)
def get_wallet(address: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT w.address, w.total_inflow_sat, w.total_outflow_sat, w.tx_count,
                       w.unique_counterparties, w.risk_score, w.label,
                       w.first_seen_block, w.last_seen_block,
                       k.category
                FROM wallet_activity_summary w
                LEFT JOIN known_addresses k ON k.address = w.address
                WHERE w.address = %s
                """,
                (address,),
            )
            row = cur.fetchone()

            if not row:
                live = _blockstream_lookup(address)
                if not live:
                    raise HTTPException(status_code=404, detail="Wallet not found")
                cur.execute(
                    "SELECT label, category FROM known_addresses WHERE address = %s",
                    (address,),
                )
                known = cur.fetchone()
                inflow  = live["funded_txo_sum"]
                outflow = live["spent_txo_sum"]
                return WalletProfile(
                    address=address,
                    total_inflow_sat=inflow,
                    total_inflow_btc=to_btc(inflow),
                    total_outflow_sat=outflow,
                    total_outflow_btc=to_btc(outflow),
                    net_flow_sat=inflow - outflow,
                    net_flow_btc=to_btc(inflow - outflow),
                    tx_count=live["tx_count"],
                    unique_counterparties=0,
                    risk_score=0.0,
                    label=known[0] if known else None,
                    category=known[1] if known else None,
                    first_seen_block=None,
                    last_seen_block=None,
                    flags=[],
                )

            cur.execute(
                """
                SELECT flag_type, confidence, detail, created_at
                FROM flags
                WHERE address = %s
                ORDER BY confidence DESC, created_at DESC
                LIMIT 10
                """,
                (address,),
            )
            flags = [
                FlagOut(flag_type=r[0], confidence=r[1], detail=r[2], created_at=r[3])
                for r in cur.fetchall()
            ]

            inflow  = row[1] or 0
            outflow = row[2] or 0
            return WalletProfile(
                address=row[0],
                total_inflow_sat=inflow,
                total_inflow_btc=to_btc(inflow),
                total_outflow_sat=outflow,
                total_outflow_btc=to_btc(outflow),
                net_flow_sat=inflow - outflow,
                net_flow_btc=to_btc(inflow - outflow),
                tx_count=row[3] or 0,
                unique_counterparties=row[4] or 0,
                risk_score=row[5] or 0.0,
                label=row[6],
                first_seen_block=row[7],
                last_seen_block=row[8],
                category=row[9],
                flags=flags,
            )
    finally:
        conn.close()


@router.get("/{address}/timeline", response_model=list[TimelinePoint])
def get_wallet_timeline(
    address: str,
    limit: int = Query(default=200, le=500),
):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT block_number, block_timestamp, inflow_sat, outflow_sat
                FROM wallet_block_activity
                WHERE address = %s
                ORDER BY block_number DESC
                LIMIT %s
                """,
                (address, limit),
            )
            return [
                TimelinePoint(
                    block_number=r[0],
                    block_timestamp=r[1],
                    inflow_sat=r[2] or 0,
                    inflow_btc=to_btc(r[2]),
                    outflow_sat=r[3] or 0,
                    outflow_btc=to_btc(r[3]),
                )
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


@router.get("/{address}/flags", response_model=list[FlagOut])
def get_wallet_flags(address: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT flag_type, confidence, detail, created_at
                FROM flags
                WHERE address = %s
                ORDER BY confidence DESC, created_at DESC
                """,
                (address,),
            )
            return [
                FlagOut(flag_type=r[0], confidence=r[1], detail=r[2], created_at=r[3])
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


@router.get("/{address}/trace", response_model=TraceResult)
def get_wallet_trace(
    address: str,
    hops: int = Query(default=2, le=3),
):
    """
    Follow the highest-value outgoing flows from address for up to `hops` steps.
    Returns an empty hops list if the tx_edges table is not yet populated.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            visited: set[str] = {address}
            current_layer: list[str] = [address]
            all_hops: list[TraceHop] = []

            for _ in range(hops):
                if not current_layer:
                    break
                try:
                    # DISTINCT ON keeps the highest-value edge per (sender, receiver) pair
                    cur.execute(
                        """
                        SELECT DISTINCT ON (from_address, to_address)
                            from_address, to_address, value_sat, block_number, tx_hash
                        FROM tx_edges
                        WHERE from_address = ANY(%s)
                        ORDER BY from_address, to_address, value_sat DESC
                        LIMIT 100
                        """,
                        (current_layer,),
                    )
                except Exception:
                    break  # tx_edges not yet populated

                next_layer: list[str] = []
                for r in cur.fetchall():
                    all_hops.append(
                        TraceHop(
                            from_address=r[0],
                            to_address=r[1],
                            value_sat=r[2] or 0,
                            value_btc=to_btc(r[2]),
                            block_number=r[3],
                            tx_hash=r[4],
                        )
                    )
                    if r[1] not in visited:
                        visited.add(r[1])
                        next_layer.append(r[1])

                current_layer = next_layer

            return TraceResult(origin=address, hops=all_hops)
    finally:
        conn.close()
