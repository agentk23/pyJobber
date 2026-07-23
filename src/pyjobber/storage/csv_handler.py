import glob
import os
from typing import Dict, Optional, Tuple

import pandas as pd

EXTERNAL_JOBS_NAME = 'externalJobs'


def save_jobs_to_csv(frames: Dict[str, pd.DataFrame], external_jobs=None, cache_dir="data/cache"):
    """Save per-provider job DataFrames to CSV files named after each provider."""
    os.makedirs(cache_dir, exist_ok=True)

    # Clear old CSVs so renamed or removed providers don't leave stale data
    for path in glob.glob(os.path.join(cache_dir, '*.csv')):
        os.remove(path)

    for provider_name, df in frames.items():
        df.to_csv(os.path.join(cache_dir, f'{provider_name}.csv'), index=False)

    if external_jobs is not None:
        external_jobs.to_csv(os.path.join(cache_dir, f'{EXTERNAL_JOBS_NAME}.csv'), index=False)


def load_jobs_from_csv(cache_dir="data/cache") -> Tuple[Optional[Dict[str, pd.DataFrame]], Optional[pd.DataFrame]]:
    """Load per-provider job DataFrames from CSV files, keyed by provider name."""
    frames = {}
    external_jobs = None

    for path in sorted(glob.glob(os.path.join(cache_dir, '*.csv'))):
        name = os.path.splitext(os.path.basename(path))[0]
        if name == EXTERNAL_JOBS_NAME:
            external_jobs = pd.read_csv(path)
        else:
            frames[name] = pd.read_csv(path)

    if not frames:
        return None, None

    return frames, external_jobs


def csv_files_exist(cache_dir="data/cache"):
    """Check if any provider CSV files exist."""
    return any(
        os.path.splitext(os.path.basename(path))[0] != EXTERNAL_JOBS_NAME
        for path in glob.glob(os.path.join(cache_dir, '*.csv'))
    )
