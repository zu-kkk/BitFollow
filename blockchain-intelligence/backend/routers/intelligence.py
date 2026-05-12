from typing import Literal
from fastapi import APIRouter, Query
from backend.database import get_connection
from backend.models import FlaggedWallet, FlagOut, HotspotWallet, to_btc

router = APIRouter(tags=["intelligence"])

_ORDER_COLS: dict[str, str] = {
    "volume":    "total_inflow_sat + total_outflow_sat",
    "frequency": "tx_count",
}


@router.get("/hotspots", response_model=list[HotspotWallet])
def get_hotspots(
    limit: int = Query(default=20, le=100),
    sort_by: Literal["volume", "frequency"] = "volume",
):
    order_col = _ORDER_COLS[sort_by]
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # order_col is from a controlled dict, not user input — safe to interpolate
            cur.execute(
                f"""
                SELECT address, total_inflow_sat, total_outflow_sat,
                       tx_count, risk_score, label
                FROM wallet_activity_summary
                ORDER BY {order_col} DESC
                LIMIT %s
                """,
                (limit,),
            )
            return [
                HotspotWallet(
                    address=r[0],
                    total_inflow_sat=r[1] or 0,
                    total_outflow_sat=r[2] or 0,
                    total_volume_sat=(r[1] or 0) + (r[2] or 0),
                    total_volume_btc=to_btc((r[1] or 0) + (r[2] or 0)),
                    tx_count=r[3] or 0,
                    risk_score=r[4] or 0.0,
                    label=r[5],
                )
                for r in cur.fetchall()
            ]
    finally:
        conn.close()


@router.get("/flagged", response_model=list[FlaggedWallet])
def get_flagged(
    min_score: float = Query(default=0.0, ge=0, le=100),
    limit: int = Query(default=100, le=500),
):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT w.address, w.risk_score, w.tx_count,
                       w.total_inflow_sat, w.total_outflow_sat, w.label,
                       COUNT(f.id) AS flag_count
                FROM wallet_activity_summary w
                LEFT JOIN flags f ON f.address = w.address
                WHERE w.risk_score > %s
                GROUP BY w.address, w.risk_score, w.tx_count,
                         w.total_inflow_sat, w.total_outflow_sat, w.label
                ORDER BY w.risk_score DESC
                LIMIT %s
                """,
                (min_score, limit),
            )
            wallets = cur.fetchall()

            if not wallets:
                return []

            addresses = [w[0] for w in wallets]

            # Top 3 flags per address — single query using window function
            cur.execute(
                """
                SELECT address, flag_type, confidence, detail, created_at
                FROM (
                    SELECT *,
                           ROW_NUMBER() OVER (
                               PARTITION BY address ORDER BY confidence DESC
                           ) AS rn
                    FROM flags
                    WHERE address = ANY(%s)
                ) ranked
                WHERE rn <= 3
                ORDER BY address, confidence DESC
                """,
                (addresses,),
            )
            flags_by_address: dict[str, list[FlagOut]] = {}
            for r in cur.fetchall():
                flags_by_address.setdefault(r[0], []).append(
                    FlagOut(flag_type=r[1], confidence=r[2], detail=r[3], created_at=r[4])
                )

            return [
                FlaggedWallet(
                    address=w[0],
                    risk_score=w[1] or 0.0,
                    tx_count=w[2] or 0,
                    total_inflow_sat=w[3] or 0,
                    total_outflow_sat=w[4] or 0,
                    label=w[5],
                    flag_count=w[6] or 0,
                    top_flags=flags_by_address.get(w[0], []),
                )
                for w in wallets
            ]
    finally:
        conn.close()
