import pandas as pd
from typing import Dict, Optional, Tuple
import config.constants

from ..providers import get_providers
from ..storage.database import save_jobs, load_jobs, jobs_exist
from ..utils.rate_limiter import check_last_run, update_timestamp
from .filters import filter_jobs_by_banned_words


def scrape_jobs() -> Tuple[Dict[str, pd.DataFrame], Optional[pd.DataFrame]]:
    """Main job scraping function.

    Returns a dict of standardised DataFrames keyed by provider name, plus a
    DataFrame of jobs with a direct external application URL (or None).
    """
    print("[INFO] Starting job scraping process...")

    try:
        providers = get_providers(config.constants.remote)
        frames = {}

        for provider in providers:
            print(f"\n=== FETCHING {provider.name.upper()} DATA ===")
            raw_jobs = provider.fetch_jobs()
            df = provider.to_standard_frame(raw_jobs)
            print(f"[INFO] Standardised {len(df)} {provider.name} entries")

            initial_count = len(df)
            df = filter_jobs_by_banned_words(df)
            print(f"[INFO] {provider.name}: {initial_count} -> {len(df)} jobs (filtered {initial_count - len(df)})")

            frames[provider.name] = df

        # Create external jobs DataFrame from jobs with a direct application URL
        print("\n=== PREPARING EXTERNAL JOBS ===")
        external_frames = [
            df[df['ownApplyUrl'].notna() & (df['ownApplyUrl'] != '')]
            for df in frames.values() if len(df) > 0
        ]
        external_frames = [df for df in external_frames if len(df) > 0]

        if external_frames:
            external_jobs = pd.concat(external_frames, ignore_index=True)
            print(f"[INFO] Created external jobs DataFrame with {len(external_jobs)} entries")
        else:
            external_jobs = None
            print("[INFO] No external job URLs found")

        print("\n[SUCCESS] Job scraping completed successfully!")
        summary = ", ".join(f"{name}: {len(df)}" for name, df in frames.items())
        print(f"[SUMMARY] Final counts - {summary}")

        return frames, external_jobs

    except Exception as e:
        print(f"[ERROR] Fatal error in scrape_jobs: {e}")
        raise


def run_scraper_or_load_cache():
    """Main orchestration function that handles rate limiting and caching."""
    if check_last_run():
        print("24+ hours have passed. Running scraper...")
        try:
            frames, _ = scrape_jobs()
            save_jobs(frames)
            update_timestamp()
            print("Scraping completed successfully.")
            # Reload so returned frames carry the preserved timestamps from the DB
            return load_jobs()
        except Exception as e:
            print(f"Scraping failed with error: {e}")
            print("Timestamp not updated due to failure.")
            return None, None
    else:
        if jobs_exist():
            frames, external_jobs = load_jobs()
            print("Job database found. Loading cached data.")
            return frames, external_jobs
        else:
            print("No job database found. Please run the scraper after 24 hours or manually.")
            return None, None