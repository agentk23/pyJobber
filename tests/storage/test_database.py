"""Tests for SQLite storage functionality."""
import sqlite3
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from src.pyjobber.storage.database import save_jobs, load_jobs, jobs_exist


@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "cache" / "jobs.db")


def make_frame(titles, scraped_at=None, ttl_expires_at=None, own_apply_url=""):
    """Build a minimal standard-shaped frame for tests, links derived from titles."""
    scraped_at = scraped_at or datetime.now(timezone.utc).isoformat()
    ttl_expires_at = ttl_expires_at or (
        datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    return pd.DataFrame([
        {
            "title": title,
            "companyName": "Corp",
            "creationDate": "2026-01-01",
            "expirationDate": "2026-12-31",
            "ownApplyUrl": own_apply_url,
            "link": f"https://jobs.example/{title.replace(' ', '-').lower()}",
            "scrapedAt": scraped_at,
            "ttlExpiresAt": ttl_expires_at,
        }
        for title in titles
    ])


class TestSaveJobs:
    """Tests for save_jobs function."""

    def test_save_creates_database_and_parent_dir(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        assert jobs_exist(db_path) is True

    def test_save_inserts_new_jobs_with_their_timestamps(self, db_path):
        scraped = "2026-08-20T10:00:00+00:00"
        ttl = "2026-09-19T10:00:00+00:00"
        save_jobs({"bestjobs": make_frame(["Dev"], scraped, ttl)}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert frames["bestjobs"].iloc[0]["scrapedAt"] == scraped
        assert frames["bestjobs"].iloc[0]["ttlExpiresAt"] == ttl

    def test_rescrape_preserves_original_timestamps(self, db_path):
        old_scraped = "2026-08-01T10:00:00+00:00"
        old_ttl = "2026-08-31T10:00:00+00:00"
        save_jobs({"bestjobs": make_frame(["Dev"], old_scraped, old_ttl)}, db_path=db_path)

        # Same job scraped again with fresh timestamps
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert len(frames["bestjobs"]) == 1
        assert frames["bestjobs"].iloc[0]["scrapedAt"] == old_scraped
        assert frames["bestjobs"].iloc[0]["ttlExpiresAt"] == old_ttl

    def test_rescrape_updates_volatile_fields(self, db_path):
        df = make_frame(["Dev"])
        save_jobs({"bestjobs": df}, db_path=db_path)

        updated = df.copy()
        updated["companyName"] = "New Corp"
        save_jobs({"bestjobs": updated}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert frames["bestjobs"].iloc[0]["companyName"] == "New Corp"

    def test_vanished_jobs_are_removed_even_within_ttl(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev", "Tester"])}, db_path=db_path)

        # Next scrape no longer contains "Tester", though its TTL is far away
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert list(frames["bestjobs"]["title"]) == ["Dev"]

    def test_expired_jobs_are_removed_even_if_still_listed(self, db_path):
        expired_ttl = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        save_jobs({"bestjobs": make_frame(["Old Dev"], ttl_expires_at=expired_ttl)},
                  db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert frames is None

    def test_empty_frame_clears_provider_jobs(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)
        save_jobs({"bestjobs": make_frame([])}, db_path=db_path)

        assert jobs_exist(db_path) is False

    def test_stale_providers_are_removed(self, db_path):
        save_jobs({"oldprovider": make_frame(["Dev"])}, db_path=db_path)
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert set(frames.keys()) == {"bestjobs"}

    def test_same_link_in_different_providers_kept_separate(self, db_path):
        save_jobs({
            "bestjobs": make_frame(["Dev"]),
            "ejobs": make_frame(["Dev"]),
        }, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert len(frames["bestjobs"]) == 1
        assert len(frames["ejobs"]) == 1

    def test_rows_without_link_are_skipped(self, db_path):
        df = make_frame(["Dev"])
        df.loc[len(df)] = df.iloc[0]
        df.loc[1, "link"] = None
        df.loc[1, "title"] = "No Link"

        save_jobs({"bestjobs": df}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        assert list(frames["bestjobs"]["title"]) == ["Dev"]


class TestLoadJobs:
    """Tests for load_jobs function."""

    def test_load_missing_database(self, db_path):
        frames, external_jobs = load_jobs(db_path)

        assert frames is None
        assert external_jobs is None

    def test_load_empty_database(self, db_path):
        save_jobs({"bestjobs": make_frame([])}, db_path=db_path)

        frames, external_jobs = load_jobs(db_path)

        assert frames is None
        assert external_jobs is None

    def test_external_jobs_derived_from_apply_url(self, db_path):
        with_url = make_frame(["Dev"], own_apply_url="https://external.com/apply")
        without_url = make_frame(["Tester"])
        save_jobs({"bestjobs": pd.concat([with_url, without_url], ignore_index=True)},
                  db_path=db_path)

        _, external_jobs = load_jobs(db_path)

        assert len(external_jobs) == 1
        assert external_jobs.iloc[0]["title"] == "Dev"

    def test_no_external_jobs_returns_none(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        _, external_jobs = load_jobs(db_path)

        assert external_jobs is None


class TestJobsExist:
    """Tests for jobs_exist function."""

    def test_missing_database(self, db_path):
        assert jobs_exist(db_path) is False

    def test_populated_database(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        assert jobs_exist(db_path) is True


class TestSaveAndLoadIntegration:
    """Integration tests simulating consecutive scraper runs."""

    def test_roundtrip_multiple_providers(self, db_path):
        frames = {
            "bestjobs": make_frame(["Python Developer", "Java Developer"]),
            "ejobs": make_frame(["Backend Developer"]),
            "undelucram": make_frame(["Intern"]),
        }

        save_jobs(frames, db_path=db_path)
        loaded_frames, _ = load_jobs(db_path)

        assert set(loaded_frames.keys()) == set(frames.keys())
        assert len(loaded_frames["bestjobs"]) == 2
        assert len(loaded_frames["ejobs"]) == 1
        assert len(loaded_frames["undelucram"]) == 1

    def test_consecutive_runs_mix_of_kept_new_and_vanished(self, db_path):
        first_scraped = "2026-08-01T10:00:00+00:00"
        save_jobs({"bestjobs": make_frame(["Dev", "Tester"], first_scraped)},
                  db_path=db_path)

        # Second run: "Dev" persists, "Tester" vanished, "Analyst" is new
        save_jobs({"bestjobs": make_frame(["Dev", "Analyst"])}, db_path=db_path)

        frames, _ = load_jobs(db_path)
        by_title = frames["bestjobs"].set_index("title")

        assert set(by_title.index) == {"Dev", "Analyst"}
        assert by_title.loc["Dev", "scrapedAt"] == first_scraped
        assert by_title.loc["Analyst", "scrapedAt"] != first_scraped

    def test_database_has_expected_schema(self, db_path):
        save_jobs({"bestjobs": make_frame(["Dev"])}, db_path=db_path)

        conn = sqlite3.connect(db_path)
        try:
            columns = [row[1] for row in conn.execute("PRAGMA table_info(jobs)")]
        finally:
            conn.close()

        assert columns == ['provider', 'link', 'title', 'companyName', 'creationDate',
                           'expirationDate', 'ownApplyUrl', 'scrapedAt', 'ttlExpiresAt']
