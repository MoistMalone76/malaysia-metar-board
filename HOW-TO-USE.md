# How to use the Malaysia METAR Board

A practical guide for first-time users. No programming needed.

## 1. Open the board

1. Download it from the latest release:
   - **Board only:** [malaysia-metar-board.html](https://github.com/MoistMalone76/malaysia-metar-board/releases/latest/download/malaysia-metar-board.html)
   - **Installer:** [MalaysiaMetarBoardInstaller.cmd](https://github.com/MoistMalone76/malaysia-metar-board/releases/latest/download/MalaysiaMetarBoardInstaller.cmd)
2. Double-click the downloaded file. The HTML opens in Edge, Chrome or Firefox.
3. That's it. There is no account, no server and nothing to install.

If you use the green **Code → Download ZIP** button instead, extract the ZIP first (right-click → Extract All), then open the HTML inside it.

The NOTAM summary is stored inside the file, so it works offline. Live weather needs an internet connection.

> **Not for operational use.** Always check the official aviation briefing before a flight.

## 2. Read the weather board

Each card is one Malaysian aerodrome:

- **ICAO / IATA** code, airport name, city and state.
- **Condition** colour: VFR (green), MVFR (blue), IFR (red), LIFR (purple), NIL (grey).
- **Wind arrow**: it points where the wind is blowing *toward*; the number is speed in knots.
- **VIS / CEIL / TEMP**: visibility, ceiling and temperature.
- **Cloud layers** and the raw METAR line.
- **Observation age**: how old the report is.
- **Nearest airport distance** is shown when a station has no report.

Across the top:

- **Condition chips** (VFR, MVFR, ...) filter the board; click again to clear.
- **ATTENTION** shows official warnings when available.
- **Search** accepts ICAO, IATA, airport name or city.
- **All / Starred / Reporting** chooses the scope. The star on a card is saved in this browser.
- **Sort** changes the order of cards.
- **status** in the footer opens a board status page: data source, last attempt and error, ABT and NOTAM ages, version and storage. Use **Copy diagnostics** when reporting a problem.

## 3. Station detail

Click a card to open the side panel:

- **Radio briefing** with a copy button.
- **Field status**: closure indications from METAR remarks or ATIS.
- **ABT warnings**: official aerodrome and wind-shear warnings when published.
- **NOTAMs**: relayed NOTAMs when available, plus a **Monthly summary** link.
- **Nearby traffic**: ADS-B aircraft around the field (heuristic, not a closure detector).
- **Wind compass**, cloud, temperature, pressure, raw report, history and location.

Close it with the **X**, by clicking outside, or with **Escape**.

## 4. The NOTAM summary

Click **NOTAMs** in the header.

- The top line shows the summary date, counts, when the page checked it, and a warning if CAAM's summary is old (it ages between monthly issues).
- **Search** looks in the NOTAM number, location, text and tags.
- **Series** filters A, C, D or F.
- **Location** filters to one FIR or aerodrome. The station view includes NOTAMs filed there, mentioning it, or with coordinates within 25 NM.
- **Status** defaults to *Active + upcoming*; choose *Expired* or *All statuses* to see everything.
- **Closures only** keeps closure-related notices.
- Each row has a badge: **ACTIVE**, **NEXT**, **UPCOMING**, **EXPIRED**, **SCHED** (schedule not decoded) or **LATER**.
- Click a row to expand: full text, schedule, limits, affected runways/taxiways/navaids, status detail and **Copy NOTAM**.
- When the summary changed since the previous one, NEW and CHANGED tags mark the affected rows; click the delta chip in the top line or tick **Changes only** to filter them. Removed NOTAMs are counted in the chip's tooltip.
- **Map** plots the filtered NOTAMs: aerodromes with NOTAMs (click one to filter that station) and coordinate points from FIR-level notices.
- **Export CSV / Export JSON** saves the current filtered list.
- **Clear filters** appears when nothing matches.

Remember: this is CAAM's monthly summary, not a live feed. The age warning tells you how far behind it is.

## 5. Optional: live NOTAMs with your own key

1. Open **Settings** (the gear icon).
2. Under **Live NOTAM source**, choose a provider.
3. Paste your key and press **Save & refresh**.
4. In the NOTAM dialog press **Fetch live**.

Providers:

- **ICAO API Data Service** (`applications.icao.int/dataservices`): 100 free trial calls. A full Malaysia fetch uses about 4 requests.
- **Notamify** (`notamify.com`): a Pro token. A full Malaysia fetch uses about 7 requests/credits.

Your key is stored only in this browser and sent only to that provider. The board never fetches in the background; it fetches only when you press the button, caches the result for the tab, and offers **clear**.

If it fails: *key rejected* means check the key or provider, *rate limit* means wait or check your quota, and a network error may mean the provider does not allow browser requests.

## 6. Settings

The gear icon opens:

- **Data source** for METARs (VATSIM by default).
- **Stations** to include.
- **Refresh interval**, **Units**, **Compact cards**, **Auto-refresh**.
- **ABT MET REPORT fallback** and **ABT warnings**.
- **Live NOTAM source / key**.
- Theme via the sun/moon button.

## 7. Keeping NOTAM data fresh (optional)

The board ships with a snapshot. To update it you need Python:

```cmd
python -m pip install pypdf
python parse_notam_summary.py --latest
```

For a daily automatic check, run `install-task.cmd` once. It registers a 06:00 Windows task that only rewrites the files when CAAM publishes something new, and opens the board when it does. Use `MalaysiaMetarBoardInstaller.cmd` for a one-file install.

## 8. Keyboard shortcuts

- `/` search
- `R` refresh weather
- `T` switch theme
- `Escape` close the panel or dialog

## 9. Troubleshooting

| Problem | What to do |
|---|---|
| A station shows NIL / no METAR | Not every aerodrome publishes one; the ABT fallback may still have a MET REPORT. |
| Weather does not load | Check the connection, or choose another data source in Settings. |
| NOTAM summary is old | Run the refresh command, or wait for the monthly task. |
| Fetch live says key rejected | Check the provider, the key and your quota. |
| Fetch live fails with a network error | The provider may block browser requests; try another provider. |
| The page looks broken after editing files | Keep the HTML and its data together, or re-open the original file. |

## 10. Privacy

No telemetry, no analytics, no backend. Your API keys stay in this browser's storage. Weather and live NOTAM requests go directly to the providers. Once a day the board asks GitHub for the latest release number so it can hint at updates.
