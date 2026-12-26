import unittest

from app.chance import band, band_chances, base_chance


class ChanceTest(unittest.TestCase):
    def test_bands(self):
        self.assertEqual([band(m) for m in (-5, 0, 29, 30, 45, 60, 90)], [0, 1, 1, 2, 3, 4, 5])

    def test_short_record_leans_on_the_airline(self):
        short = base_chance((2, 2), (10, 100), (100, 1000))
        long = base_chance((80, 80), (10, 100), (100, 1000))
        self.assertLess(short, 0.3)
        self.assertGreater(long, 0.85)

    def test_band_with_no_history_uses_all_flights(self):
        self.assertAlmostEqual(band_chances([(0, 0)], 0.1, [(900, 1000)])[0], 0.9, delta=0.01)


if __name__ == "__main__":
    unittest.main()
