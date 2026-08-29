# PyJobber 💼

> ⚠️ **Work in progress.** This is a personal project I'm still actively building.
> Expect rough edges, missing features, and breaking changes.

Scrapes job listings from Romanian job sites, filters out unwanted roles by keywords, caches everything in a local SQLite database, and shows the results in a Streamlit dashboard where you can search, select jobs, export them to CSV, and extract full job descriptions from external URLs.

## Quick start

Requires Python 3.9+ and the Playwright Chromium browser.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e .            # or: uv sync
playwright install chromium

streamlit run main.py       # dashboard + background scraping
python main.py --scrape     # scraper only, no UI
python main.py --force      # reset the 24h rate limit
```

Scraping runs at most once every 24 hours; in between, the cached database is used.
Configuration lives in `config/constants.py` (provider URLs, remote-only flag) and
`data/banned_words.txt` (title keywords to filter out, one per line).

## What works

- Scraping from all three providers into a standard schema, with a 30-day TTL per job
- Background scraping in a daemon thread while the UI starts immediately from cache
- Banned-words filtering, per-provider dashboard tabs, search, CSV export of selections
- Job-details extraction from external apply URLs (HTML first, PDF fallback)
- Tests for filtering, storage, and rate limiting (55 passing)

## Known issues

- **Must be run from the repo root** — imports rely on the working directory
  (`sys.path` hack in `main.py`), so the app breaks if launched from anywhere else.
- **No provider tests** — if a job site changes its API or markup, scraping breaks
  silently; the provider mapping code is untested.
- **Stale UI after scraping** — the dashboard doesn't pick up new data on its own;
  you have to click Refresh or enable the 5-second auto-refresh.
- **Pinned to `urllib3<2.0`** — a workaround for old OpenSSL on macOS; may cause
  dependency conflicts on other systems.
- **Python 3.9 baseline** — 3.9 is past end-of-life; the project needs to move to a
  supported version.
- Leftover cruft: unused `bjobs_url` constant, duplicate `gdprBlockerExtension.py`
  at the repo root, and the undocumented `gdpr-extension/` browser-extension folder.

## Planned / not implemented yet

- **Translation of listings** — `googletrans` is a dependency but nothing uses it yet.
- **Local-LLM features** (summarizing/matching job descriptions) — `ollama` is a
  dependency but nothing is wired up.
- Provider tests (mocked HTTP via `responses`) and tests for the scraper orchestration
  and details extractor.
- Proper packaging so it can run from anywhere, not just the repo root.
- Real logging instead of `[INFO]`/`[ERROR]` prints.
- Config via file/env vars instead of editing `config/constants.py`.
- CI, a license, and general release cleanup — see `RELEASE_CHECKLIST.md`.

## Note on scraping

For personal use. The scraper is deliberately polite (24-hour rate limit, sequential
fetching) — keep it that way, and check the source sites' terms before reusing this.

## License

None yet — all rights reserved until I pick one.
