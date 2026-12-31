"""Run with: python3 -m unittest discover tests"""
import datetime as dt
import sys
import tempfile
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
            ub.all_homes({"BIN_HOMES": "", "HOME_1": ""})
        both = ub.all_homes({"BIN_HOMES": "koala | 4 Test St\nemu | 6 Test St", "HOME_1": "koala | 9 Test St", "HOME_10": "glen | boroondara | red=2027-01-06"})
        self.assertEqual((sorted(both), both["koala"]["address"]), (["emu", "glen", "koala"], "9 Test St"))

    def test_hard_rubbish(self):
        self.assertEqual(ub.read_hard(HTML, TODAY), (True, dt.date(2027, 3, 1)))
        self.assertEqual(ub.read_hard(HTML.replace("Mon 1/3/2027", "No date"), TODAY), (True, None))
        self.assertEqual(ub.read_hard("<h3>Recycling</h3>", TODAY), (False, None))

    def test_councils(self):
        homes = ub.parse_homes("a1 | 4 Test St | council=stonnington\nb1 | Boroondara | red=6/1/2027 | hard=2027-03-10\nc1 | 5 Test St")
        self.assertEqual(homes["a1"]["council"], "https://www.stonnington.vic.gov.au")
        self.assertEqual((homes["a1"]["interval"]["red"], homes["a1"]["interval"]["green"]), (7, 14))
        self.assertEqual((homes["b1"]["red"], homes["b1"]["hard"]), (dt.date(2027, 1, 6), dt.date(2027, 3, 10)))
        self.assertEqual((homes["c1"]["council"], homes["c1"]["interval"]["red"]), (ub.MONASH, 14))
        with self.assertRaises(SystemExit):
            ub.parse_homes("b1 | boroondara")

    def test_boroondara(self):
        today, wed = dt.date(2026, 12, 28), dt.date(2027, 1, 6)
        plan = ub.boroondara_schedule(wed, ub.COUNCILS["boroondara"]["interval"], today)
        self.assertEqual(plan[0], {"date": "2026-12-30", "bins": ["green", "yellow"]})
        self.assertEqual(plan[1], {"date": "2027-01-06", "bins": ["green", "yellow", "red"]})
        # The same answer months later, from the same starting date.
        later = ub.boroondara_schedule(wed, ub.COUNCILS["boroondara"]["interval"], dt.date(2027, 6, 1))
        self.assertEqual(later[0], {"date": "2027-06-02", "bins": ["green", "yellow"]})
        self.assertIn("red", later[1]["bins"])
        # Fridays: New Year's Day and Good Friday move to Saturday, whichever date they gave.
        for red in (dt.date(2027, 1, 1), dt.date(2027, 1, 2)):
            friday = ub.boroondara_schedule(red, ub.COUNCILS["boroondara"]["interval"], today)
            self.assertEqual(friday[0], {"date": "2027-01-02", "bins": ["green", "yellow", "red"]})
            self.assertEqual(friday[1]["date"], "2027-01-08")
        self.assertEqual(ub.boroondara_day(dt.date(2027, 3, 26)), dt.date(2027, 3, 27))
        # On a moved day itself, the bins still show.
        self.assertEqual(ub.boroondara_schedule(dt.date(2027, 1, 1), ub.COUNCILS["boroondara"]["interval"], dt.date(2027, 1, 2))[0]["date"], "2027-01-02")

    def test_boroondara_zones(self):
        script = ('const polygonData={type:"FeatureCollection",features:['
                  '{type:"Feature",geometry:{type:"Polygon",coordinates:[[[0,0],[2,0],[2,2],[0,2],[0,0]]]},properties:{objectid:"1",day:"Wednesday",week:"A"}},'
                  '{type:"Feature",geometry:{type:"Polygon",coordinates:[[[2,0],[4,0],[4,2],[2,2],[2,0]]]},properties:{objectid:"2",day:"Friday",week:"B"}}]},other=1;')
        self.assertEqual([z[:2] for z in ub.read_zones(script)], [(2, "A"), (4, "B")])
        with self.assertRaises(ub.LookupFailed):
            ub.read_zones("something else")
        text, points, zones = ub.get_text, ub.find_points, ub.ZONES
        def down(*a, **k):
            raise ub.LookupFailed("zone map: could not reach the site")
        try:
            ub.ZONES = Path(tempfile.mkdtemp()) / "maps" / "zones.json"
            ub.get_text = down
            with self.assertRaises(ub.LookupFailed):  # no map and no saved copy
                ub.current_zones(TODAY)
            ub.get_text = lambda *a, **k: script
            fresh = ub.current_zones(TODAY)
            ub.get_text = down  # from here on, only the saved copy is available
            self.assertEqual(ub.current_zones(TODAY), fresh)
            ub.find_points = lambda a: [(1, 1), (1.5, 1)]
            self.assertEqual(ub.boroondara_zone("x", TODAY), dt.date(2023, 4, 5))
            ub.find_points = lambda a: [(3, 1)]
            self.assertEqual(ub.boroondara_zone("x", TODAY), dt.date(2023, 4, 14))
            for bad in ([(1, 1), (3, 1)], [(9, 9)], [(1, 1), (9, 9)]):
                ub.find_points = lambda a: bad
                with self.assertRaises(ub.LookupFailed):
                    ub.boroondara_zone("x", TODAY)
        finally:
            ub.get_text, ub.find_points, ub.ZONES = text, points, zones
        home = ub.parse_homes("g1 | 12 Test St, Glen Iris 3146 | council=boroondara")["g1"]
        self.assertIs(home["info"], ub.COUNCILS["boroondara"])
        self.assertIsNone(home["red"])

    def test_dandenong(self):
        home = ub.parse_homes("w1 | Dandenong | yellow=5/1/2027 | green=2027-01-12")["w1"]
        plan = lambda day, h=home: [(c["date"], c["bins"]) for c in ub.dates_schedule(h["starts"], h["interval"], day)[:3]]
        want = [("2027-01-05", ["yellow", "red"]), ("2027-01-12", ["green", "red"]), ("2027-01-19", ["yellow", "red"])]
        self.assertEqual(plan(dt.date(2027, 1, 1)), want)
        self.assertEqual(plan(dt.date(2027, 1, 5)), want)  # collection day itself
        self.assertEqual(plan(dt.date(2027, 6, 2))[0], ("2027-06-08", ["yellow", "red"]))  # 22 weeks on
        none = ub.parse_homes("w1 | dandenong | yellow=2027-01-05 | green=none")["w1"]
        self.assertEqual(plan(dt.date(2027, 1, 6), none)[:2], [("2027-01-12", ["red"]), ("2027-01-19", ["yellow", "red"])])
        for bad in ("w1 | dandenong", "w1 | dandenong | yellow=2027-01-05", "w1 | 4 Test St | council=dandenong",
                    "w1 | dandenong | yellow=2027-01-05 | green=2027-01-13"):
            with self.assertRaises(SystemExit):
                ub.parse_homes(bad)

    def test_one_bad_home_does_not_stop_others(self):
        problems = []
        homes = ub.all_homes({"HOME_1": "koala | 4 Test St", "HOME_2": "oops"}, problems)
        self.assertEqual((list(homes), len(problems)), (["koala"], 1))
        self.assertIn("HOME_2", problems[0])

    def test_empty_page_is_an_error(self):
        with self.assertRaises(ub.LookupFailed):
            ub.read_services("<p>Nothing</p>", TODAY)


if __name__ == "__main__":
    unittest.main()
