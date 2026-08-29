# Release Checklist

Steps needed before sharing PyJobber with friends or releasing it publicly.
Based on an analysis of the repo on 2026-08-20 (branch `master`, 55/55 tests passing).

---

## 1. Must do before sharing with anyone (friends included)

### 1.1 Commit the in-progress work
The working tree has ~20 uncommitted changes: the CSV→SQLite storage migration
(`storage/database.py` + tests are untracked, `csv_handler.py` deleted), the
rewritten README, and the removal of the old `docs/` folder. Anyone cloning the
repo today gets the *old* state. Review the diff, then commit it as the
"SQLite storage" milestone.

### 1.2 Add a LICENSE
- There is no `LICENSE` file, and the README ends with
  `[Add your license information here]`.
- Without a license, "public on GitHub" legally means *all rights reserved* —
  nobody may reuse it. Pick one (MIT is the usual default for a project like
  this), add the file, and update the README section and `pyproject.toml`.

### 1.3 Clean junk files out of git
- `.DS_Store`, `data/.DS_Store`, and `tests/.DS_Store` are **tracked** in git.
  Remove them (`git rm --cached`) and add `.DS_Store` to `.gitignore`
  (`src/pyjobber/.DS_Store` is already sitting untracked too).
- Duplicate file: `gdprBlockerExtension.py` exists at the repo root **and** at
  `src/pyjobber/utils/gdprBlockerExtension.py`, and the two differ. Keep the
  one in `src/`, delete the root copy.
- Decide what `gdpr-extension/` (the browser-extension folder) is for — it is
  not mentioned in the README. Document it or remove it.

### 1.4 Fix `pyproject.toml` metadata
- `description = "Add your description here"` — still the template placeholder.
- `version = "0.1.0"` while `CHANGES.md` already describes a 0.2.0 — pick one
  version and keep them in sync.
- Missing: `authors`, `license`, `[project.urls]` (repo link), and a
  `[build-system]` table.

### 1.5 Trim unused dependencies
Every dependency is install time and disk space for your friends:
- `googletrans` — not imported anywhere.
- `ollama` — not imported anywhere.
Remove both (or wire them up if they were planned features). Also delete the
unused `bjobs_url = ""` constant in `config/constants.py`.

### 1.6 Verify a clean-machine install
Test the README instructions on a fresh clone in a new venv (ideally on a
machine that isn't yours):
```bash
git clone … && cd pyjobber
python -m venv .venv && source .venv/bin/activate
pip install -e .
playwright install chromium
python main.py --scrape
streamlit run main.py
```
Watch for two known soft spots:
- `main.py` relies on `sys.path.insert(...'src')` and `import config.constants`
  relative to the repo root — the app only works when run **from the repo
  root**. Fine for now, but the README should say so explicitly.
- `urllib3<2.0` is pinned (an old-macOS OpenSSL workaround). On other systems
  this pin may be unnecessary or cause resolver conflicts — confirm it still
  installs cleanly elsewhere.

### 1.7 Fill in the README repo URL
`git clone <repository-url>` — replace the placeholder once the repo is pushed
to GitHub (and make the repo itself public/shared at that point).

---

## 2. Should do before a *public* release

### 2.1 Scraping ethics & legal note
The project scrapes third-party sites (BestJobs, eJobs APIs; undelucram.ro via
a headless browser with a GDPR-banner blocker). Before publishing:
- Skim each site's Terms of Service / `robots.txt` and decide if you're
  comfortable publishing a scraper for them.
- Add a short README disclaimer: personal/educational use, built-in 24h rate
  limit, users are responsible for how they use it.
- Keep the polite defaults (rate limit, sequential fetching) prominent.

### 2.2 Scrub git history for anything personal
No secrets were found in the current code, but check the history too
(searches, exported CSVs, personal URLs committed in earlier revisions):
```bash
git log --all --diff-filter=A --name-only | sort -u | grep -iE "csv|db|cv"
git grep -iE "api.?key|token|password" $(git rev-list --all) | head
```
If anything sensitive ever landed in history, rewrite it before the repo goes
public (e.g. `git filter-repo`) — making it public publishes the *entire*
history, not just HEAD.

### 2.3 Bump the supported Python version
`.python-version` pins 3.9 and `requires-python = ">=3.9"`. Python 3.9 reached
end-of-life in October 2025. Move to `>=3.10` (or 3.11+), update
`.python-version`, and run the tests on the new version.

### 2.4 Commit a lockfile
`uv.lock` is currently gitignored. For an *application* (as opposed to a
library), committing the lockfile is standard — it gives everyone a known-good,
reproducible set of dependency versions. Un-ignore and commit it.

### 2.5 Add CI
A minimal GitHub Actions workflow that runs `pytest` on push/PR (matrix over
the supported Python versions). This is the single biggest trust signal for a
public repo, and it catches "works on my machine" issues early.

### 2.6 Close the test gaps
Current suite (55 tests) covers filters, storage, and the rate limiter only.
Missing entirely:
- `tests/providers/` — empty except `__init__.py`; no tests for BestJobs,
  eJobs, or Undelucram `to_standard_frame()` mapping (the `responses` library
  is already in the test extras for mocking the HTTP APIs).
- No tests for `core/scraper.py` orchestration or the job-details extractor.
Provider mapping tests matter most — that's where site changes will break
things first.

### 2.7 Decide the fate of `CHANGES.md`
It's currently half changelog, half learning notes ("suggests areas for
further learning"). For a public repo either turn it into a real
`CHANGELOG.md` (Keep-a-Changelog format) or fold the notes into the README/
docs and delete it.

---

## 3. Nice to have

- **Package the app properly** — add `[project.scripts]` entry points and move
  `config/` + `main.py` into the package so `pip install pyjobber` works from
  anywhere, not just the repo root.
- **Logging** — replace the `[INFO]`/`[ERROR]` print statements with the
  `logging` module (levels, quiet mode for the UI).
- **Config file** — move `remote`, URLs, TTL days, and the rate-limit window
  out of code constants into a small `config.toml`/env-var layer so users
  don't edit source to configure it.
- **Screenshots/GIF in the README** — a dashboard screenshot sells the project
  far better than the feature list.
- **Ruff/format check** — `.ruff_cache/` is in `.gitignore`, so ruff has been
  used; pin it in the test extras and add it to CI.
- **GitHub extras** — repo description + topics, `CONTRIBUTING.md` if you want
  PRs, issue templates.

---

## Suggested order

1. Commit the SQLite migration work (1.1)
2. Repo hygiene: .DS_Store, duplicate file, unused deps, pyproject metadata (1.3–1.5)
3. LICENSE (1.2)
4. Fresh-machine install test (1.6) → fix whatever breaks
5. Push to GitHub, fill README URL (1.7) → **share with friends**
6. Sections 2.1–2.7 → **public release**
