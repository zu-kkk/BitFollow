import sys
sys.path.append(".")
from backend.bq_client import dry_run, run_query

query = """
SELECT
    `hash`,
    block_number,
    block_timestamp,
    inputs,
    outputs,
    fee
FROM `bigquery-public-data.crypto_bitcoin.transactions`
WHERE block_timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 2 HOUR)
AND block_timestamp < CURRENT_TIMESTAMP()
LIMIT 5
"""

# Check cost first
dry_run(query)

# Uncomment only after seeing GB estimate
# results = run_query(query, dry_run_first=True, limit_gb=0.5)
# for row in results:
#     print(dict(row))