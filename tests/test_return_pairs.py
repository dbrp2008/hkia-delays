import unittest
from collections import Counter

from app.return_pairs import add_by_hand, decide, sightings


def legs(*callsigns):
    """One plane's flights, an hour long with an hour between."""
    return [[callsign, i * 7200, i * 7200 + 3600] for i, callsign in enumerate(callsigns)]


class SightingsTest(unittest.TestCase):
    departures = {"HX 234": "XIY", "CX 368": "XIY"}
    arrivals = {"HX 235": "XIY"}

    def test_a_plane_does_not_change_airline(self):
        # A wrong number sent for a few minutes in mid-flight must not count.
        planes = {"B-LPD": legs("CRK234", "CRK235", "CPA368", "CRK235")}
        seen = sightings(planes, self.departures, self.arrivals)
        self.assertEqual(seen["HX 235"], Counter({"HX 234": 1}))

    def test_twice_is_a_pair_and_once_is_only_once(self):
        found = decide({"HX 235": Counter({"HX 234": 2}), "UO 111": Counter({"UO 110": 1}),
                        "CX 365": Counter({"CX 362": 1, "CX 364": 1})})
        self.assertEqual(found, {"pairs": {"HX 235": "HX 234"}, "once": {"UO 111": "UO 110"},
                                 "varies": ["CX 365"]})

    def test_a_hand_checked_pair_is_only_likely(self):
        found = add_by_hand({"pairs": {}, "once": {}, "varies": ["CX 365"]})
        self.assertEqual(found, {"pairs": {}, "once": {"CX 365": "CX 364"}, "varies": []})


if __name__ == "__main__":
    unittest.main()
