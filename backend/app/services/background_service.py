import glob
import logging
import os
import threading
from contextlib import contextmanager
from typing import Iterator, NamedTuple, Optional, Tuple

from app.core.config import BACKGROUND_SUMMARIES
from app.services.cache import Cache
from app.services.llm_service import LLMService
from app.services.summary_service import SummaryService

logger = logging.getLogger(__name__)

# How far to go for a reader whose place is not known yet
CHAPTERS_WITHOUT_BOOKMARK = 20
# How far to go past the bookmark, for the next visit
CHAPTERS_AHEAD = 3
BATTERY_CHECK_SECONDS = 30


class Interrupted(Exception):
    """The background work has to make way"""


class _Job(NamedTuple):
    book: dict
    last_chapter: int
    cache: Cache


class BackgroundSummaries:
    """Summarizes chapters of the book that was opened last, so that its recap is quick.

    It makes way for recaps, and waits while the computer runs on battery. The summaries go to
    the same cache that recaps use. Recaps only ask for chapters up to the bookmark, so
    summaries of later chapters are never shown.
    """

    def __init__(self) -> None:
        self._changed = threading.Condition()
        self._job: Optional[_Job] = None
        # Book id, and chapters done and wanted, of the current or else the last job
        self._progress: Optional[Tuple[int, int, int]] = None
        self._recaps = 0
        self._thread: Optional[threading.Thread] = None

    def prepare(self, book: dict, bookmark: Optional[int], cache: Cache) -> None:
        """Start on a book, in place of the one before. The bookmark is a chapter number."""
        if not BACKGROUND_SUMMARIES:
            return
        last = bookmark + CHAPTERS_AHEAD if bookmark else CHAPTERS_WITHOUT_BOOKMARK
        with self._changed:
            self._job = _Job(book, last, cache)
            self._progress = (book["id"], 0, min(last, len(book["chapters"])))
            self._changed.notify_all()
            if not self._thread:
                self._thread = threading.Thread(target=self._run, name="background-summaries", daemon=True)
                self._thread.start()

    def status(self, book_id: int) -> dict:
        """How far a book is: working, paused (for a recap), battery (waiting for power), ready or idle"""
        with self._changed:
            progress, busy, recaps = self._progress, self._job is not None, self._recaps
        if not progress or progress[0] != book_id:
            return {"state": "idle", "done": 0, "total": 0}
        _, done, total = progress
        if not busy:
            state = "ready" if done == total else "idle"
        elif recaps:
            state = "paused"
        else:
            state = "battery" if on_battery() else "working"
        return {"state": state, "done": done, "total": total}

    @contextmanager
    def paused(self) -> Iterator[None]:
        """Make way for a recap"""
        with self._changed:
            self._recaps += 1
        try:
            yield
        finally:
            with self._changed:
                self._recaps -= 1
                self._changed.notify_all()

    def _run(self) -> None:
        while True:
            with self._changed:
                self._changed.wait_for(lambda: self._job and not self._recaps)
                job = self._job
                if on_battery():
                    self._changed.wait(BATTERY_CHECK_SECONDS)
                    continue
            try:
                llm = LLMService(job.cache, before_request=lambda: self._check(job))
                for done in SummaryService(llm).summarize_chapters(job.book, job.last_chapter):
                    self._advance(job, done)
            except Interrupted:
                continue  # Starts again from the first chapter, but everything finished is cached.
            except Exception as e:
                # Not tried again until the book is opened again. A recap would report the problem.
                logger.warning("Background summaries stopped for book %s: %s", job.book["id"], e)
            with self._changed:
                if self._job is job:
                    self._job = None

    def _advance(self, job: _Job, done: int) -> None:
        with self._changed:
            if self._job is job:
                book_id, before, total = self._progress
                # Not back to the start after an interruption, when finished chapters are passed again
                self._progress = (book_id, max(before, done), total)

    def _check(self, job: _Job) -> None:
        if self._recaps or self._job is not job or on_battery():
            raise Interrupted


def on_battery(folder: str = "/sys/class/power_supply") -> bool:
    """Whether the computer runs on battery. Only known on Linux, and assumed not to elsewhere."""
    def read(path: str) -> str:
        try:
            with open(path, encoding="utf-8") as file:
                return file.read().strip()
        except OSError:
            return ""

    supplies = glob.glob(os.path.join(folder, "*"))
    mains = [read(os.path.join(supply, "online")) for supply in supplies if read(os.path.join(supply, "type")) == "Mains"]
    return bool(mains) and "1" not in mains


background = BackgroundSummaries()
