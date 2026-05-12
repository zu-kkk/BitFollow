"""
Detection engine — rule-based heuristics for suspicious Bitcoin wallet behaviour.

Each detector is a pure function: takes pre-fetched data, returns a list of Flag objects.
The run_detection() orchestrator queries PostgreSQL, calls all detectors, and persists results.

Bitcoin timing reference: ~144 blocks/day, ~10 minutes/block.
All monetary values are in satoshis unless stated otherwise.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any


# ─── Core types ──────────────────────────────────────────────────────────────

@dataclass
class Flag:
    address: str
    flag_type: str
    confidence: float   # 0.0 – 1.0
    detail: str


BLOCKS_PER_DAY = 144
DUST_THRESHOLD = 546    # satoshis — standard Bitcoin relay dust limit
FAN_OUT_MIN    = 20     # minimum recipient count to trigger fan-out scrutiny

# Maximum contribution of each flag type to the 0-100 risk score at confidence=1.0.
# Tuned so a single serious flag → ~35 pts, two serious flags → ~60, three → ~85.
FLAG_MAX_SCORE: dict[str, float] = {
    "circular_flow": 40.0,
    "fan_out":       35.0,
    "burst":         25.0,
    "bot_pattern":   20.0,
    "dormant_spike": 20.0,
    "dusting":       15.0,
}


# ─── 1. High-frequency burst ─────────────────────────────────────────────────

def detect_burst(
    activity_by_address: dict[str, list[int]],
    window: int = 100,
    threshold_ratio: float = 0.15,
) -> list[Flag]:
    """
    Flag wallets active in an unusually high fraction of recent blocks.

    activity_by_address: {address: [block_number, ...]}
        Should contain only blocks within the evaluation window.
    threshold_ratio: minimum active-block fraction to trigger (default 15%).
    """
    flags = []
    for address, blocks in activity_by_address.items():
        if not blocks:
            continue
        active_count = len(set(blocks))
        ratio = active_count / window
        if ratio < threshold_ratio:
            continue
        # Linear ramp: 0.3 at threshold, 1.0 at 3× threshold
        confidence = min(1.0, 0.3 + 0.7 * (ratio - threshold_ratio) / (threshold_ratio * 2))
        flags.append(Flag(
            address=address,
            flag_type="burst",
            confidence=round(confidence, 3),
            detail=(
                f"Active in {active_count}/{window} recent blocks "
                f"({ratio:.0%} fill rate)"
            ),
        ))
    return flags


# ─── 2. Fan-out ───────────────────────────────────────────────────────────────

def detect_fan_out(
    sender_stats: list[dict[str, Any]],
    threshold: int = FAN_OUT_MIN,
) -> list[Flag]:
    """
    Flag wallets sending to an abnormally large number of distinct recipients
    in a single block — characteristic of peel chains and mixing services.

    sender_stats: list of dicts with keys:
        address, block_number, recipient_count, total_output_sat
    """
    flags = []
    for row in sender_stats:
        count = row["recipient_count"]
        if count < threshold:
            continue
        # 0.4 at threshold, 1.0 at threshold * 4
        confidence = min(1.0, 0.4 + 0.6 * (count - threshold) / (threshold * 3))
        flags.append(Flag(
            address=row["address"],
            flag_type="fan_out",
            confidence=round(confidence, 3),
            detail=(
                f"Sent to {count} distinct addresses in block {row['block_number']} "
                f"({row['total_output_sat'] / 1e8:.4f} BTC total)"
            ),
        ))
    return flags


# ─── 3. Circular flow ────────────────────────────────────────────────────────

def detect_circular_flow(
    tx_graph: dict[str, list[str]],
    origin: str,
    max_hops: int = 3,
) -> list[Flag]:
    """
    BFS from origin looking for a path back to origin within max_hops.
    A short cycle strongly indicates layering or self-dealing.

    tx_graph: {from_address: [to_address, ...]}
        Built from the tx_edges table (from_addr, to_addr, block_number, value_sat).

    Shorter cycles score higher: a 1-hop return = confidence 1.0,
    each additional hop reduces confidence by 0.2.
    """
    visited: set[str] = set()
    # BFS queue: (current_address, hop_count)
    queue: list[tuple[str, int]] = [(origin, 0)]

    while queue:
        current, depth = queue.pop(0)
        if depth >= max_hops:
            continue
        for neighbor in tx_graph.get(current, []):
            if neighbor == origin and depth > 0:
                hops = depth + 1
                return [Flag(
                    address=origin,
                    flag_type="circular_flow",
                    confidence=round(max(0.4, 1.0 - (hops - 1) * 0.2), 3),
                    detail=f"Funds returned to origin within {hops} hop(s)",
                )]
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append((neighbor, depth + 1))
    return []


# ─── 4. Dormant spike ────────────────────────────────────────────────────────

def detect_dormant_spike(
    wallet_summaries: list[dict[str, Any]],
    gap_days: int = 30,
) -> list[Flag]:
    """
    Flag wallets dormant for gap_days that have recently become active.

    wallet_summaries: list of dicts with keys:
        address, first_seen_block, last_seen_block, tx_count
    current_block: latest block number in the DB.

    Strategy: a wallet spans a long block range (implies old age) but has very
    few transactions relative to that span (implies long inactive periods).
    """
    gap_blocks = gap_days * BLOCKS_PER_DAY
    flags = []

    for ws in wallet_summaries:
        first = ws.get("first_seen_block")
        last  = ws.get("last_seen_block")
        if first is None or last is None:
            continue

        span     = last - first
        tx_count = max(ws.get("tx_count") or 1, 1)

        # Must span at least gap_days to qualify
        if span < gap_blocks:
            continue

        # blocks_per_tx >> blocks_per_day × 7 means most of the span is silence
        blocks_per_tx = span / tx_count
        if blocks_per_tx < BLOCKS_PER_DAY * 7:
            continue

        dormancy_days = span / BLOCKS_PER_DAY
        # 0.3 at gap_days, 1.0 at gap_days × 4
        confidence = min(1.0, 0.3 + 0.7 * (dormancy_days - gap_days) / (gap_days * 3))
        flags.append(Flag(
            address=ws["address"],
            flag_type="dormant_spike",
            confidence=round(confidence, 3),
            detail=(
                f"Dormant ~{dormancy_days:.0f} days "
                f"(block {first}–{last}, only {tx_count} txs across that span)"
            ),
        ))
    return flags


# ─── 5. Bot-like patterns ────────────────────────────────────────────────────

def detect_bot_patterns(
    activity_by_address: dict[str, list[int]],
    min_samples: int = 10,
    max_cv: float = 0.25,
) -> list[Flag]:
    """
    Flag wallets whose inter-block activity intervals are suspiciously uniform.
    Human trading is irregular; bots fire at fixed intervals.

    Uses coefficient of variation (CV = std_dev / mean) of the gaps between
    consecutive active block numbers. Low CV = robot-like regularity.

    min_samples: minimum active blocks needed to evaluate.
    max_cv: CV at or below this triggers the flag.
    """
    flags = []
    for address, blocks in activity_by_address.items():
        unique_blocks = sorted(set(blocks))
        if len(unique_blocks) < min_samples:
            continue

        intervals = [b - a for a, b in zip(unique_blocks, unique_blocks[1:])]
        if not intervals:
            continue

        mean = statistics.mean(intervals)
        if mean == 0:
            continue

        cv = statistics.stdev(intervals) / mean if len(intervals) > 1 else 0.0
        if cv > max_cv:
            continue

        # Lower CV → stronger signal
        confidence = min(1.0, max(0.3, 1.0 - cv / max_cv * 0.7))
        flags.append(Flag(
            address=address,
            flag_type="bot_pattern",
            confidence=round(confidence, 3),
            detail=(
                f"Activity every ~{mean:.1f} blocks on average "
                f"(CV={cv:.3f}, {len(unique_blocks)} active blocks)"
            ),
        ))
    return flags


# ─── 6. Dusting ──────────────────────────────────────────────────────────────

def detect_dusting(
    dust_stats: list[dict[str, Any]],
    dust_sat: int = DUST_THRESHOLD,
    min_count: int = 5,
) -> list[Flag]:
    """
    Flag wallets that received many sub-dust outputs.
    Dusting is used to de-anonymise wallets by linking UTXOs when the
    victim later spends, revealing their broader address cluster.

    dust_stats: list of dicts with keys:
        address, dust_count, min_value_sat
    """
    flags = []
    for row in dust_stats:
        count = row["dust_count"]
        if count < min_count:
            continue
        # 0.3 at min_count, 1.0 at 50+
        confidence = min(1.0, 0.3 + 0.7 * (count - min_count) / (50 - min_count))
        flags.append(Flag(
            address=row["address"],
            flag_type="dusting",
            confidence=round(confidence, 3),
            detail=(
                f"Received {count} dust outputs "
                f"(min value {row['min_value_sat']} sat, dust limit {dust_sat} sat)"
            ),
        ))
    return flags


# ─── Risk scorer ─────────────────────────────────────────────────────────────

def compute_risk_score(flags: list[Flag]) -> tuple[float, list[str]]:
    """
    Aggregate a wallet's flags into a 0-100 risk score with reasons.

    Only the highest-confidence instance of each flag type contributes
    (prevents stacking the same pattern repeatedly across time windows).
    Returns (score, [human-readable reason strings]).
    """
    best_per_type: dict[str, Flag] = {}
    for flag in flags:
        existing = best_per_type.get(flag.flag_type)
        if existing is None or flag.confidence > existing.confidence:
            best_per_type[flag.flag_type] = flag

    score = 0.0
    reasons: list[str] = []
    for flag in best_per_type.values():
        score += FLAG_MAX_SCORE.get(flag.flag_type, 10.0) * flag.confidence
        if flag.confidence >= 0.3:
            reasons.append(f"[{flag.flag_type}] {flag.detail}")

    return round(min(100.0, score), 1), reasons


# ─── Orchestrator ─────────────────────────────────────────────────────────────

def run_detection(window_blocks: int = 200):
    """
    Query PostgreSQL for recent activity, run all applicable detectors,
    and persist flags + risk scores.

    Detectors requiring tx_edges data (fan_out, dusting, circular_flow)
    are skipped until the pipeline populates that table.
    """
    from backend.database import (
        get_connection,
        insert_flag,
        insert_risk_score,
        update_wallet_risk_score,
    )

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT MAX(block_number) FROM block_summaries")
            row = cur.fetchone()
            if not row or row[0] is None:
                print("[DETECTION] No block data yet — skipping.")
                return
            current_block: int = row[0]

            # Addresses to skip — exchanges and services generate
            # high-volume patterns that are not suspicious.
            cur.execute(
                "SELECT address FROM known_addresses WHERE category IN ('exchange', 'service')"
            )
            excluded: set[str] = {r[0] for r in cur.fetchall()}

            # Active block lists per address (last window_blocks blocks)
            cur.execute(
                """
                SELECT address,
                       array_agg(block_number ORDER BY block_number) AS blocks
                FROM wallet_block_activity
                WHERE block_number > %s
                GROUP BY address
                """,
                (current_block - window_blocks,),
            )
            activity_by_address: dict[str, list[int]] = {
                r[0]: list(r[1]) for r in cur.fetchall()
                if r[0] not in excluded
            }

            # Wallet summaries for dormant spike
            cur.execute(
                """
                SELECT address, first_seen_block, last_seen_block,
                       tx_count, total_inflow_sat, total_outflow_sat
                FROM wallet_activity_summary
                WHERE last_seen_block > %s
                """,
                (current_block - window_blocks,),
            )
            wallet_summaries: list[dict] = [
                {
                    "address":           r[0],
                    "first_seen_block":  r[1],
                    "last_seen_block":   r[2],
                    "tx_count":          r[3],
                    "total_inflow_sat":  r[4],
                    "total_outflow_sat": r[5],
                }
                for r in cur.fetchall()
                if r[0] not in excluded
            ]

            # Fan-out, dust, and circular-flow stats from tx_edges
            fan_out_stats: list[dict] = []
            dust_stats:    list[dict] = []
            tx_graph:      dict[str, list[str]] = {}
            try:
                cur.execute(
                    """
                    SELECT from_address,
                           block_number,
                           COUNT(DISTINCT to_address) AS recipient_count,
                           SUM(value_sat)             AS total_output_sat
                    FROM tx_edges
                    WHERE block_number > %s
                    GROUP BY from_address, block_number
                    HAVING COUNT(DISTINCT to_address) >= %s
                    """,
                    (current_block - window_blocks, FAN_OUT_MIN),
                )
                fan_out_stats = [
                    {
                        "address":          r[0],
                        "block_number":     r[1],
                        "recipient_count":  int(r[2] or 0),
                        "total_output_sat": int(r[3] or 0),
                    }
                    for r in cur.fetchall()
                    if r[0] not in excluded
                ]

                cur.execute(
                    """
                    SELECT to_address AS address,
                           COUNT(*)       AS dust_count,
                           MIN(value_sat) AS min_value_sat
                    FROM tx_edges
                    WHERE block_number > %s
                      AND value_sat < %s
                    GROUP BY to_address
                    HAVING COUNT(*) >= 5
                    """,
                    (current_block - window_blocks, DUST_THRESHOLD),
                )
                dust_stats = [
                    {
                        "address":       r[0],
                        "dust_count":    int(r[1] or 0),
                        "min_value_sat": int(r[2] or 0),
                    }
                    for r in cur.fetchall()
                    if r[0] not in excluded
                ]

                # Adjacency list for circular-flow BFS
                cur.execute(
                    """
                    SELECT from_address, to_address
                    FROM tx_edges
                    WHERE block_number > %s
                    """,
                    (current_block - window_blocks,),
                )
                for r in cur.fetchall():
                    if r[0] not in excluded and r[1] not in excluded:
                        tx_graph.setdefault(r[0], []).append(r[1])

            except Exception as exc:
                # Catches "table does not exist" on first run before tx_edges is populated.
                # Any other error is logged so it doesn't disappear silently.
                if "tx_edges" not in str(exc).lower():
                    print(f"[DETECTION] tx_edges query error: {exc}")
    finally:
        conn.close()

    # ── Run detectors ─────────────────────────────────────────────────────────
    all_flags: list[Flag] = []
    all_flags += detect_burst(activity_by_address)
    all_flags += detect_bot_patterns(activity_by_address)
    all_flags += detect_dormant_spike(wallet_summaries)
    all_flags += detect_fan_out(fan_out_stats)
    all_flags += detect_dusting(dust_stats)

    # Circular flow: only BFS from addresses that already have another flag,
    # keeping the total BFS calls small even on large graphs.
    if tx_graph:
        already_flagged = {f.address for f in all_flags}
        for addr in already_flagged:
            all_flags += detect_circular_flow(tx_graph, addr)

    if not all_flags:
        print("[DETECTION] No flags generated.")
        return

    # ── Persist flags and risk scores ─────────────────────────────────────────
    flags_by_address: dict[str, list[Flag]] = {}
    for flag in all_flags:
        flags_by_address.setdefault(flag.address, []).append(flag)

    # Clear previous flags before rewriting so detection runs don't stack duplicates.
    from backend.database import clear_flags_for_addresses
    clear_flags_for_addresses(list(flags_by_address.keys()))

    for address, flags in flags_by_address.items():
        for flag in flags:
            insert_flag(address, flag.flag_type, flag.confidence, flag.detail)
        score, reasons = compute_risk_score(flags)
        insert_risk_score(address, score, reasons)
        update_wallet_risk_score(address, score)

    print(
        f"[DETECTION] Flagged {len(flags_by_address)} addresses, "
        f"{len(all_flags)} total flags"
    )
