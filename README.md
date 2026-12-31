# Bin Day

Shows each family home which bins to put out, and when. Free to run on GitHub.

Every night GitHub looks up each home on the council website, saves the dates, and updates the web app. Each home has its own link.

## Set up (once, about 15 minutes, easiest on a computer)

1. **Create the repo.** On GitHub, create a new **public** repository called `bin-day`, then upload everything in this folder to it.
   - The `.github` folder is hidden on a Mac. Press Cmd + Shift + . in Finder to see it.
   - Check that `.github/workflows/bins.yml` is there after uploading. Nothing runs without it.
2. **Turn on the website.** Go to Settings > Pages, and set Source to **GitHub Actions**.
3. **Add the homes, one secret each.** Go to Settings > Secrets and variables > Actions > New repository secret. Name the first `HOME_1`, the next `HOME_2`, up to `HOME_10`. Each holds one line:

   ```
   koala | 4 Carson Street, Mulgrave 3170
   ```

   - Copy each address exactly as the council's address search suggests it.
   - Nicknames are **public**. Use made-up words, not surnames or street names.
   - An older `BIN_HOMES` secret, with one home per line, still works alongside these.
4. **Run it.** Go to Actions > Update bin days > Run workflow. A green tick means it worked.
5. **Check the dates** for every home against the council website before sharing.
6. **Send each home its link:** `https://tfrancis2024-lang.github.io/bin-day/koala/`

On an iPhone, open the link in Safari. On Android, open it in Chrome. The page shows how to add it to the Home Screen.

## iPhone widget

Each home has a setup page: add `widget.html` to its link, such as `https://tfrancis2024-lang.github.io/bin-day/koala/widget.html`. It uses the free Scriptable app and takes about 5 minutes per phone.

The widget keeps the last dates it loaded, so it still works offline. iOS decides when widgets refresh. If `app/widget.js` changes, phones need the new copy pasted in.

To see a rough preview on a computer: `node tests/widget_preview.js > preview.html`

## Android app and widget

The Android app shows the same page and adds a Home Screen widget. It works on Android 8 or newer, and is tested on Android 10 at every build. Setup page: add `android.html` to a home's link.

- **One-time setup:** add a secret called `ANDROID_KEY_PASSWORD`: a random password of at least 24 characters. Then go to Actions > Android app > Run workflow.
- **Keep that password safe.** It locks the signing key, `android/release.p12`, which is public in this repo. Without the same key and password, phones can't update the app and must uninstall it first.
- Google is bringing in developer checks for apps from outside the Play Store. A free limited distribution account in the Android Developer Console covers small groups.

## Options for a home

Add these to the end of a line, with another `|`:

- `red=7` if the red bin is collected weekly, as some shared bins are.
- `council=stonnington` for a home in Stonnington.
- For a home in **Greater Dandenong** (such as Springvale or Noble Park), give the next recycling and garden bin dates from the [council page](https://www.greaterdandenong.vic.gov.au/find-my-bin-day) instead of an address. Use `green=none` if there is no garden bin:

  ```
  wombat | dandenong | yellow=2027-01-05 | green=2027-01-12
  ```

- `council=https://www.example.vic.gov.au` for another council. This only works if its website uses the same system as Monash (OpenCities).
- `hard=2027-03-10` to show a hard rubbish collection you have booked.

- `council=boroondara` for a home in Boroondara:

  ```
  wattle | 12 Example Street, Glen Iris 3146 | council=boroondara
  ```

  Boroondara publishes a map of bin zones rather than dates. The address is looked up on Vicmap, the Victorian Government's public address map (hosted by Esri), then matched to its zone, and the dates are worked out the same way as on the council's own page. Christmas Day, New Year's Day and Good Friday move to Saturday.

  To avoid giving an address, use the next date for the household waste (red or dark green lid) bin instead: `wattle | boroondara | red=2027-01-06`

To change a home, edit only its own secret, then run the workflow.

## Good to know

- The council gives only the **next** date for each bin. Later dates are worked out from the usual weekly or fortnightly pattern and corrected each night, so a holiday change may not show until close to the day.
- If a lookup fails, phones keep showing the saved dates, and GitHub marks the run as failed. After 5 days the app shows a warning.
- Addresses are not saved in the repo or printed in the logs. The bin dates and nicknames are public.
- GitHub can switch off nightly runs after 60 days without activity. The nightly save should prevent that. If the dates go stale, look in the Actions tab.
- To preview another day, add `?today=2026-12-28` to a link.

## If the first run fails

Open the run and look at "Look up bin days":

| Message | What to do |
|---|---|
| HTTP 403, or did not return data | The site is refusing GitHub. Don't try to get around it; use the council's published calendar instead |
| no match, or possible matches | Copy the address again from the council's search |
| none found | The council page has changed, and the script needs updating |

Tests: `python3 -m unittest discover tests`
