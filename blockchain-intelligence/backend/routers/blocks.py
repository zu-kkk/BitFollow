from fastapi import APIRouter, HTTPException, Query
from backend.database import get_connection
from backend.models import BlockSummary, BlockWalletRow, to_btc

router = APIRouter(prefix="/blocks", tags=["blocks"])


def _row_to_block(r) -> BlockSummary:
    return BlockSummary(
        block_number=r[0],
        block_timestamp=r[1],
        tx_count=r[2] or 0,
        total_volume_sat=r[3] or 0,
        total_volume_btc=to_btc(r[3]),
        unique_wallets=r[4] or 0,
        whale_dominance=r[5] or 0.0,
    )


@router.get("/recent", response_model=list[BlockSummary])
def get_recent_blocks(limit: int = Query(default=50, le=200)):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT block_number, block_timestamp, tx_count,
                       total_volume_sat, unique_wallets, whale_dominance
                FROM block_summaries
                ORDER BY block_number DESC
                LIMIT %s
                """,
                (limit,),
            )
            return [_row_to_block(r) for r in cur.fetchall()]
    finally:
        conn.close()


@router.get("/{block_number}", response_model=BlockSummary)
def get_block(block_number: int):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT block_number, block_timestamp, tx_count,
                       total_volume_sat, unique_wallets, whale_dominance
                FROM block_summaries
                WHERE block_number = %s
                """,
                (block_number,),
            )
            row = cur.fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Block not found")
            return _row_to_block(row)
    finally:
        conn.close()


@router.get("/{block_number}/wallets", response_model=list[BlockWalletRow])
def get_block_wallets(
    block_number: int,
    limit: int = Query(default=50, le=200),
):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT wba.address,
                       wba.inflow_sat,
                       wba.outflow_sat,
                       COALESCE(was.risk_score, 0.0) AS risk_score,
                       was.label
                FROM wallet_block_activity wba
                LEFT JOIN wallet_activity_summary was ON was.address = wba.address
                WHERE wba.block_number = %s
                ORDER BY (wba.inflow_sat + wba.outflow_sat) DESC
                LIMIT %s
                """,
                (block_number, limit),
            )
            return [
                BlockWalletRow(
                    address=r[0],
                    inflow_sat=r[1] or 0,
                    inflow_btc=to_btc(r[1]),
                    outflow_sat=r[2] or 0,
                    outflow_btc=to_btc(r[2]),
                    risk_score=r[3],
                    label=r[4],
                )
                for r in cur.fetchall()
            ]
    finally:
        conn.close()
