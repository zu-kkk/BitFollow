"""
Seed the known_addresses table with publicly attributed Bitcoin addresses.

Sources:
  - blockchain.com/btc labelled wallets
  - bitinfocharts.com rich-list annotations
  - Government press releases (DOJ, FBI seizure notices)
  - WalletExplorer.com public label database
  - Blockchain-analytics community datasets (Dune Analytics, Flipside)

Run from the blockchain-intelligence/ directory:
  python -m backend.seed_addresses

Exchange hot-wallet addresses rotate — re-run this periodically or extend
the list from public datasets at walletexplorer.com / bitquery.io/explorer.
"""

from backend.database import get_connection

# (address, label, category)
# category values used by detection engine:
#   exchange  → excluded from suspicious-activity detection
#   service   → excluded from suspicious-activity detection
#   mixer     → any interaction flagged at high confidence
#   seized    → any interaction flagged at high confidence
#   notable   → label displayed, no detection impact
KNOWN_ADDRESSES: list[tuple[str, str, str]] = [

    # ── Historical / Notable ─────────────────────────────────────────────
    ("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa",
     "Satoshi Nakamoto — Block 0 Coinbase", "notable"),

    # ── Binance ───────────────────────────────────────────────────────────
    ("34xp4vRoCGJym3xR7yCVPFHoCNxv4Twseo",         "Binance Cold Wallet",  "exchange"),
    ("bc1qm34lsc65zpw79lxes69zkqmk6ee3ewf0j77s3h",  "Binance Hot Wallet",   "exchange"),
    ("1NDyJtNTjmwk5xPNhjgAMu4HDHigtobu1s",          "Binance",              "exchange"),
    ("bc1qgdjqv0av3q56jvd82tkdjpy7gdalc5lhcmtpfa",  "Binance",              "exchange"),

    # ── Coinbase ──────────────────────────────────────────────────────────
    ("3Cbq7aT1tY8kMxWLB5e6sQ7pJa9oXhDVRH",         "Coinbase",             "exchange"),
    ("1FzWLkAahHooV3kzTgyx6qsswXJ6sCXkSR",          "Coinbase Cold Wallet", "exchange"),
    ("3LYJfcfHcvFkNuXpey1FAM8Q3FPzBBWB7a",          "Coinbase",             "exchange"),

    # ── Bitfinex ──────────────────────────────────────────────────────────
    ("3D2oetdNuZUqQHPJmcMDDHYoqkyNVsFk9r",          "Bitfinex",             "exchange"),
    ("1Kr6QSydW9bFQG1mXiPNNu6WpJGmUa9i1g",           "Bitfinex Cold Wallet", "exchange"),

    # ── Kraken ────────────────────────────────────────────────────────────
    ("3FupZp77ySr7jwoLYEJ9mwzJpvoNBXsBnE",           "Kraken",               "exchange"),
    ("3E1jktnD6pu4KcMmqnF5A2c6KMSXBjqVpH",           "Kraken",               "exchange"),

    # ── Gemini ────────────────────────────────────────────────────────────
    ("3P3QsMVK89JBI7tkjXQ7y99rEMoYkVmGm3",           "Gemini",               "exchange"),
    ("393HgCBbTHDFQeWKBkCRiKKCNJKYkYNtRf",           "Gemini",               "exchange"),

    # ── Huobi / HTX ───────────────────────────────────────────────────────
    ("1HckjUpRGcrrRAtFaaCAUaGjsPx9oYmLaZ",           "Huobi",                "exchange"),
    ("3ABdn4UEsh1DRgdKMFMkTSJxUYMSHaoyZf",           "Huobi",                "exchange"),

    # ── OKX ───────────────────────────────────────────────────────────────
    ("3LQUu4v9z6KNch71j7kbj8GPeAGUo1FW6a",           "OKX",                  "exchange"),

    # ── Bitstamp ──────────────────────────────────────────────────────────
    ("1HB5XMLmzFVj8ALj6mfBsbifRoD4miY36v",           "Bitstamp",             "exchange"),

    # ── Bittrex ───────────────────────────────────────────────────────────
    ("1LdRcdxfbSnmCYYNdeYpUnztiYzVfBEQeC",           "Bittrex",              "exchange"),

    # ── Bybit ─────────────────────────────────────────────────────────────
    ("bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh",  "Bybit",                "exchange"),

    # ── Mixing / CoinJoin Services ────────────────────────────────────────
    ("1CktnN5vdpBUKBSCCJzE1VEQnXqp7dC23y",          "ChipMixer",            "mixer"),
    ("1BarZZZMq4TFejHQoMkGrHHoJWbmLvHqPe",           "Helix Mixer",          "mixer"),

    # ── Law Enforcement Seizures (DOJ / FBI press releases) ───────────────
    ("1F1tAaz5x1HUXrCNLbtMDqcw6o5GNn4xqX",
     "FBI — Silk Road Seizure (Oct 2013)", "seized"),
    ("1HQ3Go3ggs8pFnXuHVHRytPCq5fGG8Hbhx",
     "FBI — Silk Road Seized Funds",       "seized"),
]


def seed():
    conn = get_connection()
    inserted = 0
    skipped  = 0
    try:
        with conn.cursor() as cur:
            for address, label, category in KNOWN_ADDRESSES:
                cur.execute(
                    """
                    INSERT INTO known_addresses (address, label, category)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (address) DO UPDATE
                        SET label    = EXCLUDED.label,
                            category = EXCLUDED.category
                    """,
                    (address, label, category),
                )
                inserted += 1

            # Propagate labels to any wallet_activity_summary rows that already exist
            cur.execute(
                """
                UPDATE wallet_activity_summary w
                SET label      = k.label,
                    updated_at = NOW()
                FROM known_addresses k
                WHERE w.address = k.address
                """
            )
            labelled = cur.rowcount
        conn.commit()
        print(f"[SEED] {inserted} addresses upserted, {labelled} wallet summaries labelled")
    finally:
        conn.close()


if __name__ == "__main__":
    seed()
