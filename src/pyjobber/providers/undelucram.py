import re
from datetime import datetime
from typing import Any, Dict, List
from urllib.parse import urljoin, urlparse, parse_qsl, urlencode, urlunparse

from pandas import DataFrame

import config.constants

from .base import JobProvider, STANDARD_COLUMNS


class UndelucramProvider(JobProvider):
    """Provider for undelucram.ro, scraped with a headless Playwright browser."""

    name = "undelucram"

    MAX_PAGES = 50  # safety cap

    def __init__(self, remote: bool = False) -> None:
        super().__init__()
        self.remote = remote
        self.url = (
            config.constants.unde_lucram_url_remote
            if remote
            else config.constants.unde_lucram_url_no_remote
        )

    @staticmethod
    def _with_page_param(url: str, page_number: int) -> str:
        """Return the URL with ?page=n set (preserves any existing query params)."""
        parts = urlparse(url)
        query = dict(parse_qsl(parts.query))
        query["page"] = str(page_number)
        return urlunparse(parts._replace(query=urlencode(query)))

    @staticmethod
    def _scrape_current_page(page, base_url: str) -> List[Dict[str, Any]]:
        """Extract the inner <a> from every .jobs-item on the current page."""
        from playwright.sync_api import TimeoutError as PlaywrightTimeout

        rows = []
        items = page.locator(".jobs-item")

        for i in range(items.count()):
            link = items.nth(i).locator("a").first
            try:
                text = link.inner_text()
                href = link.get_attribute("href") or ""
            except PlaywrightTimeout:
                continue  # item without a link — skip it

            # The link text is the title, optionally followed by a
            # dd.mm.yyyy posting date on its own line.
            parts = [p.strip() for p in text.splitlines() if p.strip()]
            title = parts[0] if parts else ""
            creation_date = None
            if len(parts) > 1 and re.fullmatch(r"\d{2}\.\d{2}\.\d{4}", parts[-1]):
                creation_date = datetime.strptime(parts[-1], "%d.%m.%Y").strftime("%Y-%m-%d")

            rows.append({
                "title": title,
                "url": urljoin(base_url, href),
                "creationDate": creation_date,
            })

        return rows

    def fetch_jobs(self) -> List[Dict[str, Any]]:
        """Scrape job listings from undelucram.ro page by page."""
        from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeout

        print("[INFO] Starting Undelucram browser scrape...")
        all_jobs: List[Dict[str, Any]] = []
        seen_urls = set()

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()

                for page_number in range(1, self.MAX_PAGES + 1):
                    url = self._with_page_param(self.url, page_number)
                    print(f"[INFO] Scraping Undelucram page {page_number}: {url}")
                    page.goto(url, wait_until="networkidle")

                    try:
                        page.wait_for_selector(".jobs-item", timeout=8000)
                    except PlaywrightTimeout:
                        print("[INFO] No job items found, stopping pagination")
                        break

                    rows = self._scrape_current_page(page, page.url)

                    # Some sites serve page 1 again for out-of-range pages;
                    # stop if we're only seeing jobs we've already collected.
                    new_rows = [r for r in rows if r["url"] not in seen_urls]
                    if not new_rows:
                        print("[INFO] No new jobs, stopping pagination")
                        break

                    seen_urls.update(r["url"] for r in new_rows)
                    all_jobs.extend(new_rows)
                    print(f"[INFO] Added {len(new_rows)} jobs from page {page_number}, total so far: {len(all_jobs)}")

                browser.close()

            print(f"[SUCCESS] Retrieved {len(all_jobs)} total jobs from Undelucram")
            return all_jobs

        except Exception as e:
            print(f"[ERROR] Unexpected error in Undelucram scrape: {e}")
            raise

    def create_job_link(self, job_data: Dict[str, Any]) -> str:
        """The scraped URL already points at the Undelucram listing."""
        return job_data["url"]

    def get_required_columns(self) -> List[str]:
        """Get required columns for Undelucram data."""
        return ['title', 'url', 'creationDate']

    def to_standard_frame(self, jobs: List[Dict[str, Any]]) -> DataFrame:
        """Convert raw Undelucram data into the standard job frame."""
        df = DataFrame(jobs)
        if df.empty:
            print("[WARNING] No Undelucram data retrieved, returning empty frame")
            return self.empty_standard_frame()

        df = self.select_required_columns(df)
        df['provider'] = self.name
        df['link'] = df.apply(self.create_job_link, axis=1)
        return df.reindex(columns=STANDARD_COLUMNS)
