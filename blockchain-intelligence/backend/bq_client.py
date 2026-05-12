import json
import os

from dotenv import load_dotenv
from google.cloud import bigquery
from google.oauth2 import service_account

load_dotenv()

PROJECT_ID = os.getenv("PROJECT_ID")

# Cloud hosting: pass the entire credentials.json content as GOOGLE_CREDENTIALS_JSON env var.
# Local dev: keep using GOOGLE_APPLICATION_CREDENTIALS pointing to the file.
_creds_json_str = os.getenv("GOOGLE_CREDENTIALS_JSON")
if _creds_json_str:
    _info = json.loads(_creds_json_str)
    _credentials = service_account.Credentials.from_service_account_info(
        _info,
        scopes=["https://www.googleapis.com/auth/bigquery.readonly"],
    )
    client = bigquery.Client(project=PROJECT_ID, credentials=_credentials)
else:
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials.json")
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = creds_path
    client = bigquery.Client(project=PROJECT_ID)


def dry_run(query: str, job_config=None) -> float:
    """Estimate cost before running. Returns GB that would be scanned."""
    dry_config = bigquery.QueryJobConfig(dry_run=True, use_query_cache=False)
    if job_config is not None and getattr(job_config, "query_parameters", None):
        dry_config.query_parameters = job_config.query_parameters
    job = client.query(query, job_config=dry_config)
    gb = job.total_bytes_processed / 1e9
    print(f"[DRY RUN] Query would scan {gb:.4f} GB")
    return gb


def run_query(query: str, dry_run_first: bool = True, limit_gb: float = 1.0, job_config=None):
    """Run a query, with optional dry run cost guard."""
    if dry_run_first:
        gb = dry_run(query, job_config=job_config)
        if gb > limit_gb:
            raise Exception(f"Query too expensive: {gb:.2f} GB exceeds {limit_gb} GB limit. Aborting.")
    return client.query(query, job_config=job_config).result()
