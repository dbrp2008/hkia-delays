import threading
import unittest
from unittest.mock import patch

from app.saved_copy import SavedCopy


class Loader:
    """Gives 1, then 2, and so on. Later loads wait until the test says go."""

    def __init__(self):
        self.calls, self.fail = 0, False
        self.go, self.done = threading.Event(), threading.Event()

    def __call__(self):
        self.calls += 1
        if self.calls > 1:
            self.go.wait(5)
        self.done.set()
        if self.fail:
            raise OSError("no database")
        return self.calls


def finish(copy):
    """Wait for a background load to be over."""
    with copy.loading:
        pass


class SavedCopyTest(unittest.TestCase):
    def test_the_old_copy_is_given_while_a_new_one_is_fetched(self):
        load = Loader()
        copy = SavedCopy(load)
        self.assertEqual(copy.get(), 1)         # nothing saved yet, so this one waits
        self.assertEqual(copy.get(), 1)         # answered while the second load is held up
        self.assertEqual(copy.get(), 1)         # and no third load is started meanwhile
        load.go.set()
        finish(copy)
        self.assertEqual(load.calls, 2)
        self.assertEqual(copy.value, 2)

    def test_a_young_copy_is_not_renewed(self):
        load = Loader()
        load.go.set()
        copy = SavedCopy(load, max_age=3600)
        with patch("app.saved_copy.monotonic", return_value=1000.0):
            self.assertEqual((copy.get(), copy.get()), (1, 1))
        with patch("app.saved_copy.monotonic", return_value=4601.0):
            self.assertEqual(copy.get(), 1)     # old now: still given, but renewed
            finish(copy)
        self.assertEqual((load.calls, copy.value), (2, 2))

    def test_a_failed_refresh_keeps_the_old_copy(self):
        load = Loader()
        load.go.set()
        copy = SavedCopy(load)
        copy.get()
        load.fail = True
        with self.assertLogs("app.saved_copy", "ERROR"):
            copy.get()
            finish(copy)
        self.assertEqual(copy.value, 1)

    def test_filling_happens_once(self):
        load = Loader()
        copy = SavedCopy(load)
        copy.fill_soon()
        finish(copy)
        copy.fill_soon()
        finish(copy)
        self.assertEqual((load.calls, copy.value), (1, 1))


if __name__ == "__main__":
    unittest.main()
