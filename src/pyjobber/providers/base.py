from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any

from pandas import DataFrame

STANDARD_COLUMNS = ['provider', 'title', 'companyName', 'creationDate', 'expirationDate', 'ownApplyUrl', 'link',
                    'scrapedAt', 'ttlExpiresAt']

JOB_TTL_DAYS = 30


class JobProvider(ABC):
    """Base class for job providers."""

    name: str = "unknown"

    @abstractmethod
    def fetch_jobs(self) -> List[Dict[str, Any]]:
        pass

    @abstractmethod
    def get_required_columns(self) -> List[str]:
        pass

    @abstractmethod
    def create_job_link(self, job_data: Dict[str, Any]) -> str:
        pass

    @abstractmethod
    def to_standard_frame(self, jobs: List[Dict[str, Any]]) -> DataFrame:
        """Convert raw jobs from fetch_jobs() into a DataFrame with STANDARD_COLUMNS."""
        pass

    def empty_standard_frame(self) -> DataFrame:
        return DataFrame(columns=STANDARD_COLUMNS)

    def finalize_standard_frame(self, df: DataFrame) -> DataFrame:
        """Stamp scrape time and TTL expiry on every job, then align to STANDARD_COLUMNS."""
        scraped_at = datetime.now(timezone.utc)
        df['scrapedAt'] = scraped_at.isoformat()
        df['ttlExpiresAt'] = (scraped_at + timedelta(days=JOB_TTL_DAYS)).isoformat()
        return df.reindex(columns=STANDARD_COLUMNS)

    def select_required_columns(self, df: DataFrame) -> DataFrame:
        """Keep only the provider's required columns, warning about any missing ones."""
        required = self.get_required_columns()
        missing = [col for col in required if col not in df.columns]
        if missing:
            print(f"[WARNING] Missing columns in {self.name} data: {missing}")
            print(f"[INFO] Available columns: {list(df.columns)}")
        return df[[col for col in required if col in df.columns]]
