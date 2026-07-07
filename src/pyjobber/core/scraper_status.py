import threading
from datetime import datetime


class ScraperStatus:
    """Thread-safe scraper status tracking."""
    
    def __init__(self):
        self._lock = threading.Lock()
        self._status = "idle"  # idle, running, completed, failed
        self._progress = ""
        self._error = None
        self._start_time = None
        self._end_time = None

    def set_status(self, status: str, progress: str = ""):
        """Set scraper status and progress message."""
        with self._lock:
            self._status = status
            self._progress = progress
            if status == "running" and self._start_time is None:
                self._start_time = datetime.now()
            elif status in ["completed", "failed"]:
                self._end_time = datetime.now()

    def set_error(self, error: Exception):
        """Set error information."""
        with self._lock:
            self._error = error
            self._status = "failed"

    def get_status(self) -> dict:
        """Get current status information."""
        with self._lock:
            return {
                "status": self._status,
                "progress": self._progress,
                "error": str(self._error) if self._error else None,
                "start_time": self._start_time,
                "end_time": self._end_time,
                "duration": (self._end_time - self._start_time).total_seconds()
                           if self._start_time and self._end_time else None
            }

    def is_running(self) -> bool:
        """Check if scraper is currently running."""
        with self._lock:
            return self._status == "running"

    def is_completed(self) -> bool:
        """Check if scraper completed successfully."""
        with self._lock:
            return self._status == "completed"

