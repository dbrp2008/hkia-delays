import unittest

from app.airport_names import city, label, load, route


class AirportNamesTest(unittest.TestCase):
    def test_district_is_dropped(self):
        self.assertEqual(city("PVG", "Shanghai (Pudong)"), "Shanghai")

    def test_well_known_city_replaces_the_town(self):
        self.assertEqual(city("TPE", "Taoyuan"), "Taipei")

    def test_label(self):
        self.assertEqual(label("TPE", {"TPE": "Taipei"}), "Taipei (TPE)")
        self.assertEqual(label("QDE", {}), "QDE")

    def test_route_names_the_far_end_first(self):
        self.assertEqual(route(["ANC", "MIA"], "departure", {}), "MIA via ANC")
        self.assertEqual(route(["DXB", "BKK"], "arrival", {}), "DXB via BKK")
        self.assertEqual(route(["TPE"], "departure", {}), "TPE")

    def test_saved_table_has_busy_routes(self):
        table = load()
        self.assertEqual((table["TPE"], table["NRT"], table["BKK"]), ("Taipei", "Tokyo", "Bangkok"))


if __name__ == "__main__":
    unittest.main()
