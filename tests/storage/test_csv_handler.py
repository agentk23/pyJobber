"""Tests for CSV storage functionality."""
import os
import pandas as pd
from src.pyjobber.storage.csv_handler import (
    save_jobs_to_csv,
    load_jobs_from_csv,
    csv_files_exist
)


def make_frame(titles):
    """Build a minimal standard-shaped frame for tests."""
    return pd.DataFrame([
        {"title": title, "companyName": "Corp", "ownApplyUrl": "", "link": "url"}
        for title in titles
    ])


class TestSaveJobsToCSV:
    """Tests for save_jobs_to_csv function."""

    def test_save_jobs_creates_cache_directory(self, tmp_path):
        """Test that save_jobs_to_csv creates cache directory if it doesn't exist."""
        cache_dir = tmp_path / "new_cache"
        frames = {"bestjobs": make_frame(["Dev"]), "ejobs": make_frame(["Dev"])}

        save_jobs_to_csv(frames, cache_dir=str(cache_dir))

        assert cache_dir.exists()
        assert cache_dir.is_dir()

    def test_save_jobs_creates_csv_per_provider(self, temp_cache_dir):
        """Test that save_jobs_to_csv creates one CSV per provider."""
        frames = {
            "bestjobs": make_frame(["Dev"]),
            "ejobs": make_frame(["Dev"]),
            "undelucram": make_frame(["Dev"]),
        }

        save_jobs_to_csv(frames, cache_dir=temp_cache_dir)

        for name in frames:
            assert os.path.exists(os.path.join(temp_cache_dir, f'{name}.csv'))

    def test_save_jobs_with_external_jobs(self, temp_cache_dir):
        """Test saving with external jobs DataFrame."""
        frames = {"bestjobs": make_frame(["Dev"])}
        df_external = pd.DataFrame([{"title": "Ext Job", "ownApplyUrl": "https://external.com"}])

        save_jobs_to_csv(frames, df_external, cache_dir=temp_cache_dir)

        assert os.path.exists(os.path.join(temp_cache_dir, 'bestjobs.csv'))
        assert os.path.exists(os.path.join(temp_cache_dir, 'externalJobs.csv'))

    def test_save_jobs_without_external_jobs(self, temp_cache_dir):
        """Test saving without external jobs (None)."""
        frames = {"bestjobs": make_frame(["Dev"])}

        save_jobs_to_csv(frames, external_jobs=None, cache_dir=temp_cache_dir)

        assert os.path.exists(os.path.join(temp_cache_dir, 'bestjobs.csv'))
        assert not os.path.exists(os.path.join(temp_cache_dir, 'externalJobs.csv'))

    def test_save_jobs_empty_dataframes(self, temp_cache_dir):
        """Test saving empty DataFrames."""
        columns = ["title", "companyName", "ownApplyUrl", "link"]
        frames = {"bestjobs": pd.DataFrame(columns=columns)}

        save_jobs_to_csv(frames, cache_dir=temp_cache_dir)

        loaded = pd.read_csv(os.path.join(temp_cache_dir, 'bestjobs.csv'))
        assert len(loaded) == 0
        assert list(loaded.columns) == columns

    def test_save_jobs_removes_stale_provider_files(self, temp_cache_dir):
        """Test that files from renamed or removed providers are cleared on save."""
        make_frame(["Old"]).to_csv(os.path.join(temp_cache_dir, 'oldprovider.csv'), index=False)

        save_jobs_to_csv({"bestjobs": make_frame(["New"])}, cache_dir=temp_cache_dir)

        assert not os.path.exists(os.path.join(temp_cache_dir, 'oldprovider.csv'))
        assert os.path.exists(os.path.join(temp_cache_dir, 'bestjobs.csv'))

    def test_save_jobs_overwrites_existing(self, temp_cache_dir):
        """Test that save_jobs_to_csv overwrites existing files."""
        save_jobs_to_csv({"bestjobs": make_frame(["Job1"])}, cache_dir=temp_cache_dir)
        save_jobs_to_csv({"bestjobs": make_frame(["Job2"])}, cache_dir=temp_cache_dir)

        loaded = pd.read_csv(os.path.join(temp_cache_dir, 'bestjobs.csv'))
        assert len(loaded) == 1
        assert loaded.iloc[0]['title'] == "Job2"


class TestLoadJobsFromCSV:
    """Tests for load_jobs_from_csv function."""

    def test_load_jobs_success(self, temp_cache_dir):
        """Test successful loading of job CSVs."""
        make_frame(["Python Dev", "Java Dev"]).to_csv(
            os.path.join(temp_cache_dir, 'bestjobs.csv'), index=False)
        make_frame(["Backend Dev"]).to_csv(
            os.path.join(temp_cache_dir, 'ejobs.csv'), index=False)

        frames, external_jobs = load_jobs_from_csv(temp_cache_dir)

        assert set(frames.keys()) == {"bestjobs", "ejobs"}
        assert len(frames["bestjobs"]) == 2
        assert len(frames["ejobs"]) == 1
        assert external_jobs is None
        assert frames["bestjobs"].iloc[0]['title'] == "Python Dev"
        assert frames["ejobs"].iloc[0]['title'] == "Backend Dev"

    def test_load_jobs_with_external(self, temp_cache_dir):
        """Test loading jobs with external jobs file."""
        make_frame(["Dev"]).to_csv(os.path.join(temp_cache_dir, 'bestjobs.csv'), index=False)
        df_external = pd.DataFrame([{"title": "External Job", "ownApplyUrl": "https://external.com"}])
        df_external.to_csv(os.path.join(temp_cache_dir, 'externalJobs.csv'), index=False)

        frames, external_jobs = load_jobs_from_csv(temp_cache_dir)

        assert external_jobs is not None
        assert len(external_jobs) == 1
        assert external_jobs.iloc[0]['title'] == "External Job"
        assert "externalJobs" not in frames

    def test_load_jobs_missing_files(self, temp_cache_dir):
        """Test loading when no CSV files exist."""
        frames, external_jobs = load_jobs_from_csv(temp_cache_dir)

        assert frames is None
        assert external_jobs is None

    def test_load_jobs_only_external_exists(self, temp_cache_dir):
        """Test loading when only the external jobs file exists."""
        df_external = pd.DataFrame([{"title": "Ext", "ownApplyUrl": "https://external.com"}])
        df_external.to_csv(os.path.join(temp_cache_dir, 'externalJobs.csv'), index=False)

        frames, external_jobs = load_jobs_from_csv(temp_cache_dir)

        assert frames is None
        assert external_jobs is None

    def test_load_jobs_empty_csv_files(self, temp_cache_dir):
        """Test loading empty CSV files."""
        columns = ["title", "companyName", "ownApplyUrl", "link"]
        pd.DataFrame(columns=columns).to_csv(
            os.path.join(temp_cache_dir, 'bestjobs.csv'), index=False)

        frames, external_jobs = load_jobs_from_csv(temp_cache_dir)

        assert len(frames["bestjobs"]) == 0
        assert external_jobs is None


class TestCSVFilesExist:
    """Tests for csv_files_exist function."""

    def test_csv_files_exist_providers_present(self, temp_cache_dir):
        """Test when provider CSV files exist."""
        make_frame(["Dev"]).to_csv(os.path.join(temp_cache_dir, 'bestjobs.csv'), index=False)

        assert csv_files_exist(temp_cache_dir) is True

    def test_csv_files_exist_none_present(self, temp_cache_dir):
        """Test when no CSV files exist."""
        assert csv_files_exist(temp_cache_dir) is False

    def test_csv_files_exist_only_external(self, temp_cache_dir):
        """Test that the external jobs file alone doesn't count."""
        df_external = pd.DataFrame([{"title": "Ext"}])
        df_external.to_csv(os.path.join(temp_cache_dir, 'externalJobs.csv'), index=False)

        assert csv_files_exist(temp_cache_dir) is False

    def test_csv_files_exist_nonexistent_directory(self):
        """Test with a directory that doesn't exist."""
        assert csv_files_exist("/nonexistent/cache/dir") is False


class TestCSVHandlerIntegration:
    """Integration tests for CSV handler functionality."""

    def test_save_and_load_roundtrip(self, temp_cache_dir):
        """Test complete save and load cycle."""
        frames = {
            "bestjobs": make_frame(["Python Developer", "Java Developer"]),
            "ejobs": make_frame(["Backend Developer"]),
            "undelucram": make_frame(["Intern"]),
        }
        df_external = pd.DataFrame([{"title": "External Job", "ownApplyUrl": "https://external.com"}])

        save_jobs_to_csv(frames, df_external, cache_dir=temp_cache_dir)

        assert csv_files_exist(temp_cache_dir) is True

        loaded_frames, loaded_external = load_jobs_from_csv(temp_cache_dir)

        assert set(loaded_frames.keys()) == set(frames.keys())
        assert len(loaded_frames["bestjobs"]) == 2
        assert len(loaded_frames["ejobs"]) == 1
        assert len(loaded_frames["undelucram"]) == 1
        assert len(loaded_external) == 1

        assert loaded_frames["bestjobs"].iloc[0]['title'] == "Python Developer"
        assert loaded_external.iloc[0]['title'] == "External Job"

    def test_multiple_save_operations(self, temp_cache_dir):
        """Test multiple save operations overwrite correctly."""
        save_jobs_to_csv({"bestjobs": make_frame(["Job1"])}, cache_dir=temp_cache_dir)
        save_jobs_to_csv(
            {"bestjobs": make_frame(["Job2", "Job3"])}, cache_dir=temp_cache_dir)

        loaded_frames, _ = load_jobs_from_csv(temp_cache_dir)

        assert len(loaded_frames["bestjobs"]) == 2
        assert "Job2" in loaded_frames["bestjobs"]['title'].values
        assert "Job3" in loaded_frames["bestjobs"]['title'].values
