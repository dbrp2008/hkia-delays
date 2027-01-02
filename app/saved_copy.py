"""An answer that is the same for every visitor, kept in memory.

A visitor gets the saved copy at once. A fresh one is then fetched in the
background, for the next visitor. Nothing runs on a timer: with no visitors the
database is left alone, so it can sleep and not use up its free hours.
"""
import logging
import threading
from time import monotonic

log = logging.getLogger(__name__)       # shows up in Render's Logs tab


class SavedCopy:
    def __init__(self, load, max_age=0):
        """load() fetches the answer. A copy younger than max_age seconds isn't renewed."""
        self.load, self.max_age = load, max_age
        self.value, self.loaded = None, None        # loaded: when, or None if never
        self.loading = threading.Lock()             # one load at a time

    def get(self):
        """The saved copy. Only the very first caller has to wait for it."""
        if self.loaded is None:
            with self.loading:
                if self.loaded is None:             # another may have just fetched it
                    self._renew()
            return self.value
        saved = self.value          # taken first, so a quick refresh can't swap it
        self.refresh_soon()
        return saved

    def refresh_soon(self):
        """Fetch a new copy in the background, if one is due and none is on its way."""
        if self.loaded is not None and monotonic() - self.loaded < self.max_age:
            return
        if self.loading.acquire(blocking=False):
            threading.Thread(target=self._refresh, daemon=True).start()

    def fill_soon(self):
        """Fetch the first copy ahead of the first visitor who needs it."""
        if self.loaded is None:
            self.refresh_soon()

    def _renew(self):
        self.value = self.load()
        self.loaded = monotonic()

    def _refresh(self):
        try:
            self._renew()
        except Exception:           # the old copy stays, and the next visit tries again
            log.exception("could not refresh a saved copy")
        finally:
            self.loading.release()
