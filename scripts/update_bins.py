#!/usr/bin/env python3
"""Look up bin days for each home and build the website.

Homes come from the secrets HOME_1 to HOME_10, one home in each
(or BIN_HOMES, with one home per line):

    nickname | address
    nickname | address | red=7
    nickname | address | council=stonnington
    nickname | address | council=boroondara
    nickname | boroondara | red=2027-01-06      (next red bin date, if you'd rather not give an address)
    nickname | dandenong | yellow=2027-01-05 | green=2027-01-12   (next dates; green=none if no garden bin)

Add "| hard=2027-03-10" to any line to show a hard rubbish collection you have booked.

Addresses are never printed or saved. No packages needed beyond Python itself.
"""
import datetime as dt
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA, APP, SITE = ROOT / "data", ROOT / "app", ROOT / "_site"
ZONES = ROOT / "maps" / "boroondara.json"
MONASH = "https://www.monash.vic.gov.au"
# Bin page, hard rubbish page and note for each council. "interval" is days between collections.
COUNCILS = {
    "monash": {
        "url": MONASH,
        "bins": "/Waste-Sustainability/Bin-Collection/When-we-collect-your-bins",
        "hard": "/Waste-Sustainability/Hard-Waste/When-we-collect-your-hard-waste",
        "note": "No date yet. Monash moves to bookings in 2027.",
    },
    "stonnington": {
        "url": "https://www.stonnington.vic.gov.au",
        "bins": "/Services/Waste-and-recycling/Find-your-dates/Find-your-bin-days",
        "hard": "/Services/Waste-and-recycling/Find-your-hard-waste-dates",
        "note": "No date yet. Stonnington sets dates closer to the time.",
        "interval": {"red": 7, "green": 14, "yellow": 14},
    },
    # Boroondara publishes a map of zones instead of dates: see boroondara_zone below.
    # Green and yellow go out every week, red every second week.
    "boroondara": {
        "url": "https://www.boroondara.vic.gov.au",
        "bins": "/services/waste-and-recycling/bins/find-your-bin-day",
        "hard": "/services/waste-and-recycling/hard-waste-collection",
        "note": "You book this. 2 free a year.",
        "interval": {"red": 14, "green": 7, "yellow": 7},
    },
    # Greater Dandenong's address search is not open to others, so these homes give two dates.
    # Red goes out every week, yellow and green every second week.
    "dandenong": {
        "url": "https://www.greaterdandenong.vic.gov.au",
        "bins": "/find-my-bin-day",
        "hard": "/hardwaste",
        "note": "You book this. 1 free a year.",
        "interval": {"red": 7, "green": 14, "yellow": 14},
    },
}
WEEKS_AHEAD = 8
# Usual days between collections. Override per home, e.g. red=7 for shared bins.
INTERVAL = {"green": 7, "yellow": 14, "red": 14, "purple": 28}
ORDER = list(INTERVAL)
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


class LookupFailed(Exception):
    """Message is safe to print: it must never contain an address."""


def read_day(text):
    """Read 2027-01-06 or 6/1/2027. Returns None if it is not a date."""
    for pattern in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(text, pattern).date()
        except ValueError:
            pass
    return None


def parse_homes(text, source="BIN_HOMES"):
    homes = {}
    for number, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) < 2 or not parts[1]:
            raise SystemExit(f"{source} line {number}: expected 'nickname | address'")
        name = parts[0].lower()
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,40}", name):
            raise SystemExit(f"{source} line {number}: nickname can only use letters, numbers and dashes")
        if name in homes:
            raise SystemExit(f"{source} line {number}: nickname is used twice")
        own = parts[1].lower() == "boroondara"
        dates = parts[1].lower() in ("dandenong", "greater dandenong")
        home = {"address": parts[1], "council": MONASH, "interval": dict(INTERVAL),
                "info": COUNCILS["boroondara" if own else "dandenong" if dates else "monash"],
                "red": None, "hard": None, "starts": {}}
        for option in parts[2:]:  # council first, so its usual pattern can be adjusted
            key, _, value = (x.strip() for x in option.partition("="))
            if key == "council" and value.lower() in COUNCILS:
                home["info"] = COUNCILS[value.lower()]
        home["council"] = home["info"]["url"]
        home["interval"].update(home["info"].get("interval", {}))
        for option in filter(None, parts[2:]):
            key, _, value = (x.strip() for x in option.partition("="))
            if key == "council" and value.lower() in COUNCILS:
                pass
            elif key == "council" and value.startswith("https://"):
                home["council"] = value.rstrip("/")
                home["info"] = next((c for c in COUNCILS.values() if c["url"] == home["council"]), {})
                home["interval"].update(home["info"].get("interval", {}))
            elif key == "hard" and read_day(value):
                home["hard"] = read_day(value)
            elif dates and key in ("yellow", "green") and read_day(value):
                home["starts"][key] = read_day(value)
            elif dates and key == "green" and value.lower() == "none":
                home["starts"][key] = None
            elif own and key == "red" and read_day(value):
                home["red"] = read_day(value)
            elif key in INTERVAL and value.isdigit() and int(value) > 0:
                home["interval"][key] = int(value)
            else:
                raise SystemExit(f"{source} line {number}: option not understood")
        if own and not home["red"]:
            raise SystemExit(f"{source} line {number}: add an address, or use 'nickname | boroondara | red=2027-01-06'")
        if home["info"] is COUNCILS["dandenong"]:
            starts = home["starts"]
            if not starts.get("yellow") or "green" not in starts:
                raise SystemExit(f"{source} line {number}: Greater Dandenong homes look like "
                                 "'nickname | dandenong | yellow=2027-01-05 | green=2027-01-12'")
            if starts["green"] and starts["green"].weekday() != starts["yellow"].weekday():
                raise SystemExit(f"{source} line {number}: the yellow and green dates should be the same day of the week")
        homes[name] = home
    return homes


def all_homes(env, problems=None):
    """BIN_HOMES, then HOME_1 to HOME_10. A later one replaces the same nickname.

    With a problems list, a mistake in one secret is noted there and the other homes carry on.
    """
    homes = {}
    for source in ["BIN_HOMES"] + [f"HOME_{n}" for n in range(1, 11)]:
        try:
            homes.update(parse_homes(env.get(source) or "", source))
        except SystemExit as error:
            if problems is None:
                raise
            problems.append(str(error))
    if not homes:
        if problems:
            raise SystemExit(problems[0])
        raise SystemExit("No homes yet. Add a secret called HOME_1. See README, step 3.")
    return homes


def get_json(url, params, what):
    try:
        return json.loads(get_text(url, params, what))
    except ValueError:
        raise LookupFailed(f"{what}: the site did not return data (it may block automated checks)") from None


def get_text(url, params, what, tries=3):
    request = urllib.request.Request(
        url + ("?" + urllib.parse.urlencode(params) if params else ""),
        headers={"Accept": "application/json, */*", "User-Agent": "family-bin-day/1.0 (one check a day)"},
    )
    reason = "unknown error"
    for attempt in range(tries):
        if attempt:
            time.sleep(5 * attempt)
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as error:
            reason = f"the site answered HTTP {error.code}"
            if error.code in (401, 403, 404):
                break
        except OSError as error:
            reason = f"could not reach the site ({type(error).__name__})"
    raise LookupFailed(f"{what}: {reason}")


SHORT = {"st": "street", "rd": "road", "ave": "avenue", "av": "avenue", "ct": "court", "crt": "court",
         "cres": "crescent", "cr": "crescent", "dr": "drive", "drv": "drive", "pl": "place", "gr": "grove",
         "gve": "grove", "pde": "parade", "cl": "close", "tce": "terrace", "blvd": "boulevard",
         "hwy": "highway", "ln": "lane", "mt": "mount"}


def words(address):
    """Compare addresses word by word. The slash is kept, so 1/4 never matches 14."""
    text = re.sub(r"\s*/\s*", "/", address.lower().replace("'", "").replace("\u2019", ""))
    text = re.sub(r"^\s*(?:unit|flat|apartment|apt|u)\.?\s*(\w+)\s*[,/ ]\s*(\d)", r"\1/\2", text)
    found = re.findall(r"[a-z0-9/-]+", text)
    return [SHORT.get(w, w) for w in found if w not in ("vic", "victoria", "australia")]


def pick_address(items, address):
    """Use a clear match, or the only result. Never guess between neighbours."""
    items = [i for i in items if i.get("Id")]
    wanted = words(address)
    listed = [(i["Id"], words(i.get("AddressSingleLine") or "")) for i in items]
    exact = [i for i, have in listed if have == wanted]
    if exact:
        return exact[0]
    # Same address with an ending missing, such as the postcode, if only one fits.
    close = [i for i, have in listed
             if min(len(have), len(wanted)) >= 3 and all(x == y for x, y in zip(have, wanted))]
    if len(set(close)) == 1:
        return close[0]
    if len(items) == 1:
        return items[0]["Id"]
    if not items:
        raise LookupFailed("address search: no match. Copy the address exactly as the council site suggests it")
    raise LookupFailed(f"address search: {len(items)} possible matches, none clear. " + describe(wanted, listed))


def describe(wanted, listed):
    """Say which part does not fit, using counts only: the log is public."""
    street = [w for w in wanted if w.isalpha()][:1]
    code = [w for w in wanted if re.fullmatch(r"\d{4}", w)][-1:]
    number = re.split(r"[/-]", wanted[0])[-1] if wanted else ""
    count = lambda test: sum(bool(test(have)) for _, have in listed)
    return (f"Address starts with a number: {'yes' if wanted and wanted[0][0].isdigit() else 'no'}. "
            f"Unit number given: {'yes' if wanted and '/' in wanted[0] else 'no'}. "
            f"Results on the same street: {count(lambda h: street and street[0] in h)}. "
            f"Same postcode: {count(lambda h: code and code[0] in h)}. "
            f"Same street number: {count(lambda h: h and number in re.split('[/-]', h[0]))}. "
            f"With a unit number: {count(lambda h: h and '/' in h[0])}.")


def find_place(home):
    """Try the address as written, then shorter forms, asking for a longer list."""
    wanted = words(home["address"])
    tries = [home["address"], " ".join(wanted), " ".join(wanted[:3])]
    problem = None
    for query in dict.fromkeys(tries):
        found = get_json(home["council"] + "/api/v1/myarea/search",
                         {"keywords": query, "maxresults": 50}, "address search")
        items = (found.get("Items") if isinstance(found, dict) else None) or []
        # A shortened search must match the full address, not just be the only result.
        if query != home["address"] and len(items) == 1:
            items = items * 2
        try:
            return pick_address(items, home["address"])
        except LookupFailed as error:
            if problem is None or items:
                problem = error
    raise problem


class ServiceParser(HTMLParser):
    """Collects the h3 title, .next-service and .note text of each service."""

    VOID = {"br", "img", "hr", "input", "meta", "link", "wbr"}

    def __init__(self):
        super().__init__()
        self.services, self.stack = [], []

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            return
        classes = (dict(attrs).get("class") or "").split()
        field = None
        if tag == "h3":
            field = "type"
            self.services.append({"type": "", "next": "", "note": ""})
        elif "next-service" in classes:
            field = "next"
        elif "note" in classes:
            field = "note"
        self.stack.append((tag, field))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, -1, -1):
            if self.stack[index][0] == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        field = next((f for _, f in reversed(self.stack) if f), None)
        if field and self.services:
            self.services[-1][field] += data + " "


def bin_colour(service):
    text = service.lower()
    if "hard" in text or "bundled" in text:
        return None
    for colour, words in {
        "purple": ["glass"],
        "green": ["garden", "food", "organic", "green"],
        "yellow": ["recycl"],
        "red": ["landfill", "rubbish", "general", "garbage", "household waste"],
    }.items():
        if any(word in text for word in words):
            return colour
    return None


def parse_date(text, today):
    found = re.search(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", text)
    try:
        if found:
            day, month, year = map(int, found.groups())
            return dt.date(year, month, day)
        found = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3})[a-z]*,?\s+(\d{4})\b", text)
        if found and found[2].lower() in MONTHS:
            return dt.date(int(found[3]), MONTHS.index(found[2].lower()) + 1, int(found[1]))
    except ValueError:
        return None
    found = re.search(r"every\s+(" + "|".join(WEEKDAYS) + r")", text.lower())
    if found:
        return today + dt.timedelta((WEEKDAYS.index(found[1]) - today.weekday()) % 7)
    return None


def read_services(html, today):
    """Return {colour: next collection date}."""
    parser = ServiceParser()
    parser.feed(html)
    result = {}
    for service in parser.services:
        name = " ".join(service["type"].split())
        colour = bin_colour(name)
        date = parse_date(service["next"], today)
        if colour is None or date is None:
            print(f"  skipped: {name or 'untitled'} ({'no date' if colour else 'not a weekly bin'})")
            continue
        if not today <= date <= today + dt.timedelta(70):
            print(f"  skipped: {name} (date out of range)")
            continue
        result[colour] = min(date, result.get(colour, date))
    if not result:
        raise LookupFailed("bin dates: none found. The council page layout may have changed")
    return result


def read_hard(html, today):
    """Return (is hard rubbish listed, its next date or None)."""
    parser = ServiceParser()
    parser.feed(html)
    listed = False
    for service in parser.services:
        if "hard" in service["type"].lower():
            listed = True
            # Only a real date counts, never "every Tuesday".
            date = parse_date(re.sub("every", "", service["next"], flags=re.I), today)
            if date and today <= date <= today + dt.timedelta(400):
                return True, date
    return listed, None


def easter(year):
    a, b, c = year % 19, year // 100, year % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    month, day = divmod(h + k - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def boroondara_day(date):
    """No collections on these three days: they move to that week's Saturday."""
    closed = (date.month, date.day) in ((1, 1), (12, 25)) or date == easter(date.year) - dt.timedelta(2)
    return date + dt.timedelta(5 - date.weekday()) if closed and date.weekday() < 5 else date


BOROONDARA_MAP = "https://cdn.boroondara.vic.gov.au/binday/js/main-v2.min.js"
VICTORIA_ADDRESSES = "https://services-ap1.arcgis.com/P744lA0wf4LlBZ84/ArcGIS/rest/services/Vicmap_Address/FeatureServer/0/query"
# The council's own page counts weeks from this Sunday: even weeks are A, odd weeks are B.
WEEK_A_SUNDAY = dt.date(2023, 4, 2)


def read_zones(script):
    """Pull the zone map out of the council's bin day page: [(day, week, outline)]."""
    start = script.find("polygonData=")
    end = re.search(r'week:"[AB]"\}\}\]\}', script)
    try:
        text = script[start + len("polygonData="):end.end()]
        features = json.loads(re.sub(r'(?<!["\w])([a-zA-Z_]\w*):', r'"\1":', text))["features"]
        zones = [(WEEKDAYS.index(f["properties"]["day"].lower()), f["properties"]["week"],
                  f["geometry"]["coordinates"][0]) for f in features]
    except (AttributeError, KeyError, IndexError, TypeError, ValueError):
        raise LookupFailed("zone map: the council page layout may have changed") from None
    if start < 0 or not zones or any(day > 4 or week not in ("A", "B") for day, week, _ in zones):
        raise LookupFailed("zone map: the council page layout may have changed")
    return zones


def current_zones(today):
    """The council's map if it answers, else our saved copy. Its site is often slow, and zones rarely change."""
    saved = json.loads(ZONES.read_text()) if ZONES.exists() else None
    try:
        zones = read_zones(get_text(BOROONDARA_MAP, None, "zone map", tries=1 if saved else 3))
    except LookupFailed as error:
        if not saved:
            raise
        age = (today - dt.date.fromisoformat(saved["saved"])).days
        print(f"  using the saved zone map, {age} days old ({error})")
        if age > 90:
            print("::warning::The Boroondara zone map has not refreshed for 90 days. Check a date on the council site.")
        return saved["zones"]
    zones = [[day, week, [[round(x, 6), round(y, 6)] for x, y in outline]] for day, week, outline in zones]
    ZONES.parent.mkdir(exist_ok=True)
    ZONES.write_text(json.dumps({"source": BOROONDARA_MAP, "saved": today.isoformat(), "zones": zones}, separators=(",", ":")) + "\n")
    print("  zone map: fresh from the council")
    return zones


def inside(x, y, outline):
    found = False
    for (x1, y1), (x2, y2) in zip(outline, outline[1:] + outline[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            found = not found
    return found


def find_points(address):
    """Ask Vicmap, the Victorian Government's address map, where a home is: [(longitude, latitude)]."""
    wanted = " ".join(words(address)).upper()  # letters, numbers, / and - only, so safe in a query
    if not re.match(r"[0-9A-Z]*[0-9][0-9A-Z/-]* .+", wanted):
        raise LookupFailed("address search: the address must start with its number")
    tries = [wanted]
    if "/" in wanted.split()[0]:
        tries.append(wanted.split("/", 1)[1])  # the whole building, if the unit is not listed
    tries.append("1/" + tries[-1])  # or its first unit, if only units are listed
    for start in tries:
        reply = get_json(VICTORIA_ADDRESSES, {
            "f": "json", "where": f"ezi_address LIKE '{start}%'", "outFields": "ezi_address",
            "returnGeometry": "true", "outSR": 4326, "resultRecordCount": 100,
        }, "address search")
        if "features" not in reply:
            raise LookupFailed("address search: the address map did not answer properly")
        points = [(f["geometry"]["x"], f["geometry"]["y"]) for f in reply["features"] if f.get("geometry")]
        if points:
            return points
    raise LookupFailed("address search: no match. Check the spelling, and include the suburb and postcode")


def boroondara_zone(address, today):
    """Return a date in the home's red bin week, from its zone."""
    zones = current_zones(today)
    found = {next(((day, week) for day, week, outline in zones if inside(x, y, outline)), None)
             for x, y in find_points(address)}
    if len(found) > 1:
        raise LookupFailed("address search: it matches homes in different zones. Include the suburb and postcode")
    zone = found.pop()
    if zone is None:
        raise LookupFailed("zone map: this address is not in a Boroondara bin zone. Is it in Stonnington?")
    return WEEK_A_SUNDAY + dt.timedelta(1 + zone[0] + (7 if zone[1] == "B" else 0))


def boroondara_schedule(red, interval, today):
    """Work out the weeks ahead from one red bin date."""
    if red.weekday() == 5 and boroondara_day(red - dt.timedelta(1)) == red:
        red -= dt.timedelta(1)  # They gave a moved date: use the usual Friday.
    if red.weekday() > 4:
        raise LookupFailed("bin dates: the red bin date is on a weekend. Check it on the council site")
    days = {}
    for colour in ("green", "yellow", "red"):
        step = interval[colour]
        date = red + dt.timedelta(((today - red).days // step - 1) * step)
        while date <= today + dt.timedelta(weeks=WEEKS_AHEAD):
            actual = boroondara_day(date)
            if actual >= today:
                days.setdefault(actual, set()).add(colour)
            date += dt.timedelta(step)
    return [{"date": d.isoformat(), "bins": sorted(days[d], key=ORDER.index)} for d in sorted(days)]


def build_schedule(next_dates, interval, today):
    """Council gives only the next date per bin; repeat it to cover the weeks ahead."""
    days = {}
    end = today + dt.timedelta(weeks=WEEKS_AHEAD)
    for colour, date in next_dates.items():
        while date <= end:
            days.setdefault(date, set()).add(colour)
            date += dt.timedelta(interval[colour])
    return [{"date": d.isoformat(), "bins": sorted(days[d], key=ORDER.index)} for d in sorted(days)]


def dates_schedule(starts, interval, today):
    """Repeat the dates given for yellow and green. Red goes out weekly on the same day."""
    days = {}
    for colour, start in {"red": starts["yellow"], **starts}.items():
        if start is None:
            continue
        step = interval[colour]
        date = start + dt.timedelta(-((start - today).days // step) * step)
        while date <= today + dt.timedelta(weeks=WEEKS_AHEAD):
            days.setdefault(date, set()).add(colour)
            date += dt.timedelta(step)
    return [{"date": d.isoformat(), "bins": sorted(days[d], key=ORDER.index)} for d in sorted(days)]


def look_up(home, today):
    """Return (collections, hard rubbish date or None)."""
    if home["starts"]:
        return dates_schedule(home["starts"], home["interval"], today), None
    if home["red"]:
        return boroondara_schedule(home["red"], home["interval"], today), None
    if home["info"] is COUNCILS["boroondara"]:
        return boroondara_schedule(boroondara_zone(home["address"], today), home["interval"], today), None
    place = find_place(home)
    reply = get_json(
        home["council"] + "/ocapi/Public/myarea/wasteservices",
        {"geolocationid": place, "ocsvclang": "en-AU"}, "bin dates",
    )
    if not isinstance(reply, dict) or not reply.get("success") or not reply.get("responseContent"):
        raise LookupFailed("bin dates: the council has no dates for this address")
    listed, hard = read_hard(reply["responseContent"], today)
    print(f"  hard rubbish: {'has a date' if hard else 'listed without a date' if listed else 'not listed'}")
    return build_schedule(read_services(reply["responseContent"], today), home["interval"], today), hard


def build_site(names):
    """Each home gets its own folder, so its Home Screen icon opens the right bins."""
    shutil.rmtree(SITE, ignore_errors=True)
    SITE.mkdir()
    shutil.copy(APP / "landing.html", SITE / "index.html")
    for name in names:
        saved = DATA / f"{name}.json"
        shutil.copytree(APP, SITE / name, ignore=shutil.ignore_patterns("landing.html"))
        if saved.exists():
            shutil.copy(saved, SITE / name / "bins.json")


def main():
    problems = []
    homes = all_homes(os.environ, problems)
    today = dt.datetime.now(ZoneInfo("Australia/Melbourne")).date()
    DATA.mkdir(exist_ok=True)
    failed = bool(problems)
    for problem in problems:
        print(f"FAILED {problem}")
    for number, (name, home) in enumerate(homes.items(), 1):
        print(f"Home {number} of {len(homes)}")
        try:
            collections, hard = look_up(home, today)
        except LookupFailed as error:
            failed = True
            print(f"  FAILED {error}")
            continue
        except Exception as error:  # keep details out of the public log
            failed = True
            print(f"  FAILED unexpected {type(error).__name__}")
            continue
        info = home["info"]
        booked = home["hard"] if home["hard"] and home["hard"] >= today else None
        hard = min(filter(None, (booked, hard)), default=None)
        payload = {
            "checked": today.isoformat(),
            "council": home["council"] + info.get("bins", ""),
            "worked_out": bool(home["red"] or home["starts"]),
            "hard": {"date": hard.isoformat() if hard else None, "note": info.get("note", ""),
                     "link": home["council"] + info.get("hard", "")},
            "collections": collections,
        }
        (DATA / f"{name}.json").write_text(json.dumps(payload, indent=1) + "\n")
        print(f"  OK: {len(collections)} collection days saved")
    for old in DATA.glob("*.json"):
        if old.stem not in homes and not problems:
            old.unlink()
    build_site(sorted({*homes, *(f.stem for f in DATA.glob("*.json"))}))
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as output:
            output.write(f"failed={'true' if failed else 'false'}\n")
    elif failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
