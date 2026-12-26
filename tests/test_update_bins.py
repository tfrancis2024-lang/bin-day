"""Run with: python3 -m unittest discover tests"""
import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import update_bins as ub

TODAY = dt.date(2026, 12, 26)
# Invented sample in the layout the council platform is documented to use.
HTML = """<div class="waste-services-results">
<div class="waste-services-result regular-service"><article><h3>Landfill Waste</h3><div class="note">Fortnightly</div><div class="next-service">Tue 5/1/2027</div></article></div>
<div class="waste-services-result"><article><h3>Recycling</h3><div class="next-service"> Tue 29/12/2026 </div></article></div>
<div class="waste-services-result"><article><h3>Food and Garden Waste</h3><br><div class="next-service">Tue 29/12/2026</div></article></div>
<div class="waste-services-result"><article><h3>Hard Waste</h3><div class="next-service">Mon 1/3/2027</div></article></div></div>"""


class Tests(unittest.TestCase):
    def test_schedule(self):
        dates = ub.read_services(HTML, TODAY)
        plan = ub.build_schedule(dates, ub.INTERVAL, TODAY)
        self.assertEqual(plan[0], {"date": "2026-12-29", "bins": ["green", "yellow"]})
        self.assertEqual(plan[1], {"date": "2027-01-05", "bins": ["green", "red"]})
        self.assertEqual(plan[2], {"date": "2027-01-12", "bins": ["green", "yellow"]})

    def test_date_formats(self):
        for text in ("Tue 29/12/2026", "Tuesday 29 December 2026", "every Tuesday"):
            self.assertEqual(ub.parse_date(text, TODAY), dt.date(2026, 12, 29), text)
        self.assertIsNone(ub.parse_date("Not available", TODAY))

    def test_address_never_guessed(self):
        items = [{"Id": "a", "AddressSingleLine": "1/4 Test Street, Mulgrave 3170"},
                 {"Id": "b", "AddressSingleLine": "4 Test Street, Mulgrave 3170"}]
        self.assertEqual(ub.pick_address(items, "4 test street Mulgrave, 3170"), "b")
        self.assertEqual(ub.pick_address(items, "4 Test St Mulgrave VIC 3170"), "b")
        self.assertEqual(ub.pick_address(items, "4 Test Street, Mulgrave"), "b")
        for unit in ("Unit 1, 4 Test Street, Mulgrave 3170", "Unit 1/4 Test St Mulgrave", "1 / 4 Test Street Mulgrave"):
            self.assertEqual(ub.pick_address(items, unit), "a", unit)
        with self.assertRaises(ub.LookupFailed):
            ub.pick_address(items, "14 Test Street, Mulgrave 3170")
        with self.assertRaises(ub.LookupFailed):
            ub.pick_address(items, "Test Street")
        with self.assertRaises(ub.LookupFailed):
            ub.pick_address([], "4 Test Street")

    def test_homes(self):
        homes = ub.parse_homes("koala | 4 Test St\n\nwombat | 5 Test St | red=7\n")
        self.assertEqual(homes["wombat"]["interval"]["red"], 7)
        self.assertEqual(homes["koala"]["interval"]["red"], 14)
        with self.assertRaises(SystemExit):
            ub.parse_homes("")

    def test_empty_page_is_an_error(self):
        with self.assertRaises(ub.LookupFailed):
            ub.read_services("<p>Nothing</p>", TODAY)


if __name__ == "__main__":
    unittest.main()
