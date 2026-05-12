import os
import pathlib
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

_SEED_SQL = pathlib.Path(__file__).with_name("seed.sql")


def get_connection():
    return psycopg2.connect(os.getenv("DATABASE_URL"))


_CREATE_SCHEMA = """
CREATE TABLE IF NOT EXISTS pipeline_state (
    key   TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS block_summaries (
    block_number     BIGINT      PRIMARY KEY,
    block_timestamp  TIMESTAMPTZ NOT NULL,
    tx_count         INTEGER     NOT NULL DEFAULT 0,
    total_volume_sat BIGINT      NOT NULL DEFAULT 0,
    unique_wallets   INTEGER     NOT NULL DEFAULT 0,
    whale_dominance  FLOAT       NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS wallet_activity_summary (
    address               TEXT        PRIMARY KEY,
    total_inflow_sat      BIGINT      NOT NULL DEFAULT 0,
    total_outflow_sat     BIGINT      NOT NULL DEFAULT 0,
    tx_count              INTEGER     NOT NULL DEFAULT 0,
    unique_counterparties INTEGER     NOT NULL DEFAULT 0,
    risk_score            FLOAT       NOT NULL DEFAULT 0,
    label                 TEXT,
    first_seen_block      BIGINT,
    last_seen_block       BIGINT,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS wallet_block_activity (
    address         TEXT        NOT NULL,
    block_number    BIGINT      NOT NULL,
    block_timestamp TIMESTAMPTZ NOT NULL,
    inflow_sat      BIGINT      NOT NULL DEFAULT 0,
    outflow_sat     BIGINT      NOT NULL DEFAULT 0,
    PRIMARY KEY (address, block_number)
);

CREATE TABLE IF NOT EXISTS flags (
    id         SERIAL      PRIMARY KEY,
    address    TEXT        NOT NULL,
    flag_type  TEXT        NOT NULL,
    confidence FLOAT       NOT NULL,
    detail     TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_flags_address ON flags(address);
CREATE INDEX IF NOT EXISTS idx_flags_type    ON flags(flag_type);

CREATE TABLE IF NOT EXISTS risk_scores (
    id         SERIAL      PRIMARY KEY,
    address    TEXT        NOT NULL,
    score      FLOAT       NOT NULL,
    reasons    JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_risk_scores_address ON risk_scores(address);

CREATE TABLE IF NOT EXISTS known_addresses (
    address  TEXT PRIMARY KEY,
    label    TEXT NOT NULL,
    category TEXT NOT NULL
);

-- Directional edges between wallets, one row per input→output pair per tx.
-- Enables fan-out, dusting, and circular flow detection.
CREATE TABLE IF NOT EXISTS tx_edges (
    tx_hash      TEXT        NOT NULL,
    block_number BIGINT      NOT NULL,
    from_address TEXT        NOT NULL,
    to_address   TEXT        NOT NULL,
    value_sat    BIGINT      NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_tx_edges_unique ON tx_edges(tx_hash, from_address, to_address);
CREATE INDEX IF NOT EXISTS idx_tx_edges_from  ON tx_edges(from_address, block_number);
CREATE INDEX IF NOT EXISTS idx_tx_edges_to    ON tx_edges(to_address,   block_number);
CREATE INDEX IF NOT EXISTS idx_tx_edges_block ON tx_edges(block_number);

-- Detection queries filter wallet_block_activity by block_number without knowing address first.
CREATE INDEX IF NOT EXISTS idx_wba_block ON wallet_block_activity(block_number);
"""


def create_schema():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(_CREATE_SCHEMA)
        conn.commit()
        print("[DB] Schema ready")
    finally:
        conn.close()


def run_seed_sql():
    """Execute seed.sql on startup — idempotent via ON CONFLICT clauses.

    psycopg2 executes only the first statement in a multi-statement string,
    so we split on ';' and run each non-empty chunk individually.
    PostgreSQL handles inline -- comments fine; we only skip chunks that are
    entirely blank/comment (nothing to execute).
    """
    raw = _SEED_SQL.read_text(encoding="utf-8")
    chunks = raw.split(";")
    statements = []
    for chunk in chunks:
        # Keep only non-empty chunks that contain at least one non-comment line
        sql_lines = [
            ln for ln in chunk.splitlines()
            if ln.strip() and not ln.strip().startswith("--")
        ]
        if sql_lines:
            statements.append(chunk.strip())

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            for stmt in statements:
                cur.execute(stmt)
        conn.commit()
        print("[DB] Seed SQL applied")
    except Exception as exc:
        conn.rollback()
        print(f"[DB] Seed SQL error: {exc}")
    finally:
        conn.close()


def prune_old_data(keep_blocks: int = 100):
    """
    Delete wallet_block_activity and tx_edges older than the most recent
    keep_blocks blocks. Block summaries and wallet activity summaries are
    never pruned — they are small aggregate tables.
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT MAX(block_number) FROM block_summaries")
            row = cur.fetchone()
            if not row or row[0] is None:
                return
            cutoff = row[0] - keep_blocks

            cur.execute(
                "DELETE FROM wallet_block_activity WHERE block_number < %s",
                (cutoff,),
            )
            wba_deleted = cur.rowcount

            cur.execute(
                "DELETE FROM tx_edges WHERE block_number < %s",
                (cutoff,),
            )
            edges_deleted = cur.rowcount

        conn.commit()
        if wba_deleted or edges_deleted:
            print(
                f"[DB] Pruned {wba_deleted} wallet-block rows and "
                f"{edges_deleted} edge rows (kept last {keep_blocks} blocks)"
            )
    finally:
        conn.close()


def clear_flags_for_addresses(addresses: list[str]):
    """Remove all existing flags for the given addresses before re-scoring."""
    if not addresses:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "DELETE FROM flags WHERE address = ANY(%s)",
                (addresses,),
            )
        conn.commit()
    finally:
        conn.close()


def get_cursor_timestamp() -> str | None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT value FROM pipeline_state WHERE key = 'last_processed_ts'"
            )
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def set_cursor_timestamp(ts: str):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO pipeline_state (key, value)
                VALUES ('last_processed_ts', %s)
                ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value
                """,
                (ts,),
            )
        conn.commit()
    finally:
        conn.close()


def upsert_block_summaries(records: list[dict]):
    if not records:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO block_summaries
                    (block_number, block_timestamp, tx_count,
                     total_volume_sat, unique_wallets, whale_dominance)
                VALUES %s
                ON CONFLICT (block_number) DO UPDATE SET
                    tx_count         = EXCLUDED.tx_count,
                    total_volume_sat = EXCLUDED.total_volume_sat,
                    unique_wallets   = EXCLUDED.unique_wallets,
                    whale_dominance  = EXCLUDED.whale_dominance
                """,
                [
                    (
                        r["block_number"],
                        r["block_timestamp"],
                        r["tx_count"],
                        r["total_volume_sat"],
                        r["unique_wallets"],
                        r["whale_dominance"],
                    )
                    for r in records
                ],
            )
        conn.commit()
    finally:
        conn.close()


def upsert_wallet_block_activity(records: list[dict]):
    if not records:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO wallet_block_activity
                    (address, block_number, block_timestamp, inflow_sat, outflow_sat)
                VALUES %s
                ON CONFLICT (address, block_number) DO UPDATE SET
                    inflow_sat  = wallet_block_activity.inflow_sat  + EXCLUDED.inflow_sat,
                    outflow_sat = wallet_block_activity.outflow_sat + EXCLUDED.outflow_sat
                """,
                [
                    (
                        r["address"],
                        r["block_number"],
                        r["block_timestamp"],
                        r["inflow_sat"],
                        r["outflow_sat"],
                    )
                    for r in records
                ],
            )
        conn.commit()
    finally:
        conn.close()


def upsert_wallet_activity_summary(records: list[dict]):
    if not records:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO wallet_activity_summary
                    (address, total_inflow_sat, total_outflow_sat, tx_count,
                     unique_counterparties, first_seen_block, last_seen_block)
                VALUES %s
                ON CONFLICT (address) DO UPDATE SET
                    total_inflow_sat      = wallet_activity_summary.total_inflow_sat  + EXCLUDED.total_inflow_sat,
                    total_outflow_sat     = wallet_activity_summary.total_outflow_sat + EXCLUDED.total_outflow_sat,
                    tx_count              = wallet_activity_summary.tx_count          + EXCLUDED.tx_count,
                    unique_counterparties = GREATEST(wallet_activity_summary.unique_counterparties,
                                                     EXCLUDED.unique_counterparties),
                    first_seen_block  = LEAST(wallet_activity_summary.first_seen_block, EXCLUDED.first_seen_block),
                    last_seen_block   = GREATEST(wallet_activity_summary.last_seen_block, EXCLUDED.last_seen_block),
                    updated_at        = NOW()
                """,
                [
                    (
                        r["address"],
                        r["total_inflow_sat"],
                        r["total_outflow_sat"],
                        r["tx_count"],
                        r["unique_counterparties"],
                        r["first_seen_block"],
                        r["last_seen_block"],
                    )
                    for r in records
                ],
            )
        conn.commit()
    finally:
        conn.close()


def upsert_tx_edges(records: list[dict]):
    if not records:
        return
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            execute_values(
                cur,
                """
                INSERT INTO tx_edges
                    (tx_hash, block_number, from_address, to_address, value_sat)
                VALUES %s
                ON CONFLICT (tx_hash, from_address, to_address) DO NOTHING
                """,
                [
                    (
                        r["tx_hash"],
                        r["block_number"],
                        r["from_address"],
                        r["to_address"],
                        r["value_sat"],
                    )
                    for r in records
                ],
            )
        conn.commit()
    finally:
        conn.close()


def insert_flag(address: str, flag_type: str, confidence: float, detail: str | None = None):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO flags (address, flag_type, confidence, detail)
                VALUES (%s, %s, %s, %s)
                """,
                (address, flag_type, confidence, detail),
            )
        conn.commit()
    finally:
        conn.close()


def insert_risk_score(address: str, score: float, reasons: list[str]):
    import json
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO risk_scores (address, score, reasons)
                VALUES (%s, %s, %s)
                """,
                (address, score, json.dumps(reasons)),
            )
        conn.commit()
    finally:
        conn.close()


def update_wallet_risk_score(address: str, score: float):
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE wallet_activity_summary
                SET risk_score = %s, updated_at = NOW()
                WHERE address = %s
                """,
                (score, address),
            )
        conn.commit()
    finally:
        conn.close()


def propagate_known_labels():
    """Copy labels from known_addresses into wallet_activity_summary for any matching rows."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE wallet_activity_summary w
                SET label      = k.label,
                    updated_at = NOW()
                FROM known_addresses k
                WHERE w.address = k.address
                  AND (w.label IS DISTINCT FROM k.label)
                """
            )
            updated = cur.rowcount
        conn.commit()
        if updated:
            print(f"[DB] propagate_known_labels: labelled {updated} wallet(s)")
    finally:
        conn.close()
