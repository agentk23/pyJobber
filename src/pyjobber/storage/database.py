import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, Optional, Tuple

import pandas as pd

DEFAULT_DB_PATH = "data/cache/jobs.db"

# Mirrors providers.base.STANDARD_COLUMNS (kept local: importing the providers
# package would break tests that import this module as src.pyjobber.*)
JOB_COLUMNS = ['provider', 'title', 'companyName', 'creationDate', 'expirationDate',
               'ownApplyUrl', 'link', 'scrapedAt', 'ttlExpiresAt']

_CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS jobs (
    provider TEXT NOT NULL,
    link TEXT NOT NULL,
    title TEXT,
    companyName TEXT,
    creationDate TEXT,
    expirationDate TEXT,
    ownApplyUrl TEXT,
    scrapedAt TEXT NOT NULL,
    ttlExpiresAt TEXT NOT NULL,
    PRIMARY KEY (provider, link)
)
"""

# scrapedAt/ttlExpiresAt are deliberately left out of the UPDATE clause so a
# job re-scraped on a later run keeps its original timestamps and TTL.
_UPSERT = """
INSERT INTO jobs (provider, link, title, companyName, creationDate,
                  expirationDate, ownApplyUrl, scrapedAt, ttlExpiresAt)
VALUES (:provider, :link, :title, :companyName, :creationDate,
        :expirationDate, :ownApplyUrl, :scrapedAt, :ttlExpiresAt)
ON CONFLICT(provider, link) DO UPDATE SET
    title = excluded.title,
    companyName = excluded.companyName,
    creationDate = excluded.creationDate,
    expirationDate = excluded.expirationDate,
    ownApplyUrl = excluded.ownApplyUrl
"""


def _connect(db_path: str) -> sqlite3.Connection:
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(_CREATE_TABLE)
    return conn


def _frame_to_records(provider_name: str, df: pd.DataFrame) -> list:
    """Convert a standard frame to upsert-ready dicts, dropping rows without a link."""
    df = df.reindex(columns=JOB_COLUMNS)
    df = df.astype(object).where(pd.notna(df), None)

    records = []
    dropped = 0
    for row in df.to_dict('records'):
        if not row.get('link'):
            dropped += 1
            continue
        row['provider'] = provider_name
        records.append(row)

    if dropped:
        print(f"[WARNING] Skipped {dropped} {provider_name} jobs without a link")
    return records


def save_jobs(frames: Dict[str, pd.DataFrame], db_path: str = DEFAULT_DB_PATH):
    """Sync the jobs table with the latest scrape.

    New jobs are inserted with their scrape timestamps; jobs seen on a previous
    run keep their original scrapedAt/ttlExpiresAt. Jobs that no longer appear
    in a provider's listing are deleted, as are jobs past their TTL and jobs
    from providers that no longer exist.
    """
    conn = _connect(db_path)
    try:
        with conn:
            provider_names = list(frames.keys())
            placeholders = ", ".join("?" for _ in provider_names)
            conn.execute(
                f"DELETE FROM jobs WHERE provider NOT IN ({placeholders})",
                provider_names,
            )

            for provider_name, df in frames.items():
                records = _frame_to_records(provider_name, df)
                conn.executemany(_UPSERT, records)

                # Remove this provider's jobs that vanished from the site,
                # regardless of remaining TTL.
                conn.execute("CREATE TEMP TABLE IF NOT EXISTS current_links (link TEXT PRIMARY KEY)")
                conn.execute("DELETE FROM current_links")
                conn.executemany(
                    "INSERT OR IGNORE INTO current_links (link) VALUES (?)",
                    [(r['link'],) for r in records],
                )
                conn.execute(
                    "DELETE FROM jobs WHERE provider = ? "
                    "AND link NOT IN (SELECT link FROM current_links)",
                    (provider_name,),
                )

            now = datetime.now(timezone.utc).isoformat()
            expired = conn.execute(
                "DELETE FROM jobs WHERE ttlExpiresAt <= ?", (now,)
            ).rowcount
            if expired:
                print(f"[INFO] Removed {expired} jobs past their TTL")
    finally:
        conn.close()


def load_jobs(db_path: str = DEFAULT_DB_PATH) -> Tuple[Optional[Dict[str, pd.DataFrame]], Optional[pd.DataFrame]]:
    """Load per-provider job DataFrames from the database, keyed by provider name.

    External jobs (those with a direct application URL) are derived from the
    stored data rather than persisted separately.
    """
    if not os.path.exists(db_path):
        return None, None

    conn = _connect(db_path)
    try:
        df = pd.read_sql_query(
            "SELECT * FROM jobs ORDER BY provider, scrapedAt", conn
        )
    finally:
        conn.close()

    if df.empty:
        return None, None

    frames = {
        str(name): group.reset_index(drop=True).reindex(columns=JOB_COLUMNS)
        for name, group in df.groupby('provider', sort=False)
    }

    external_mask = df['ownApplyUrl'].notna() & (df['ownApplyUrl'] != '')
    external_df = df.loc[external_mask].reset_index(drop=True)
    external_jobs = external_df if not external_df.empty else None

    return frames, external_jobs


def jobs_exist(db_path: str = DEFAULT_DB_PATH) -> bool:
    """Check if the database contains any jobs."""
    if not os.path.exists(db_path):
        return False

    conn = _connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    finally:
        conn.close()
    return count > 0
