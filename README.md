# Malaysia METAR Board

A live weather board for Malaysian aerodromes, plus the official monthly NOTAM summary, in **one HTML file**.

![Malaysia METAR Board](screenshot.png)

## Download

Not a developer? Click one of these, save the file, then double-click it:

- **Board only (recommended):** [malaysia-metar-board.html](https://github.com/MoistMalone76/malaysia-metar-board/releases/latest/download/malaysia-metar-board.html)
- **Installer (board + optional daily NOTAM refresh):** [MalaysiaMetarBoardInstaller.cmd](https://github.com/MoistMalone76/malaysia-metar-board/releases/latest/download/MalaysiaMetarBoardInstaller.cmd)

Both are attached to the [latest release](https://github.com/MoistMalone76/malaysia-metar-board/releases/latest).

Avoid the green **Code → Download ZIP** button unless you know how to extract the archive first: opening the HTML from inside the ZIP can lose the optional data file next to it.

No account. No server. No installation to use the board.

## Just want to use it?

New here? Read the **[How to use guide](HOW-TO-USE.md)**.

1. Open `malaysia-metar-board.html` in Edge, Chrome or Firefox (double-click works).
2. That's it. The weather updates by itself and the NOTAM summary is already inside the file.

The board works from disk, from a USB stick, or from any static web host. There is no backend.

> **Not for operational use.** It is a situational-awareness aid. Always check the official aviation briefing before flight.

## What it shows

- **33 Malaysian aerodromes** with live METAR weather: flight category, wind, visibility, ceiling, temperature, pressure.
- **ATIS and MET REPORT fallback** where available, including closure indications.
- **ABT warnings and advisories**: official aerodrome (AD) and wind shear (WS) warnings from MET Malaysia, when published.
- **Monthly NOTAM summary** from CAAM AIS: every NOTAM still in force, grouped by FIR and airport, with validity, schedule, limits, affected runways/taxiways/navaids, and searchable text.
- **Active / next badges**: each NOTAM is evaluated against the current time, so you can see what applies now and what is next.
- **Change tracking**: when a new summary is published, NEW/CHANGED tags and a delta chip show what moved since the previous snapshot.
- **Map view**: the filtered NOTAMs plotted by aerodrome and coordinates, with click-to-filter, no tiles or network needed.
- **Station view**: pick an airport to see its NOTAMs plus FIR-level notices that mention it or lie within 25 NM.
- **Optional live NOTAMs** with your own ICAO API Data Service key or Notamify token. The key stays in your browser and is only used when you press **Fetch live**.
- **Exports**: the filtered NOTAM list as CSV or JSON.
- **Board status page** (footer): source health, last error, ABT and NOTAM data ages, version and storage, with copyable diagnostics.

## Screenshots

| Monthly NOTAM summary | Station detail |
|---|---|
| ![Monthly NOTAM summary](screenshot-notams.png) | ![Station detail](screenshot-station.png) |

| Optional live NOTAM key | Mobile |
|---|---|
| ![Settings](screenshot-settings.png) | ![Mobile](screenshot-mobile.png) |

## Getting newer NOTAM data (optional)

The HTML ships with a snapshot of the monthly summary. CAAM publishes a new summary each month.

With Python installed:

```cmd
python -m pip install pypdf
python parse_notam_summary.py --latest
```

That downloads the current official summary, parses it, and updates the HTML.

For a daily automatic check, run `install-task.cmd` once (no administrator rights needed). It registers a Windows task at 06:00 that only rewrites the files when the published NOTAMs changed, and opens the board when it does. `MalaysiaMetarBoardInstaller.cmd` does the same as a single self-contained installer.

The board itself never needs Python; only this optional refresh does.

## Privacy

- No telemetry, no analytics, no backend.
- METAR data comes from the public VATSIM/NOAA feed (or the source you configure).
- API keys are stored in this browser's `localStorage` and sent only to the provider you selected.
- Once a day the board asks GitHub for the latest release number (to show an update hint if one exists); no identifiers are sent.
- NOTAM data is read from the public CAAM AIS publications.

## For developers

Files:

| File | Purpose |
|---|---|
| `malaysia-metar-board.html` | The whole app. Inline CSS/JS and the current NOTAM data block. |
| `parse_notam_summary.py` | Downloads and parses CAAM's Monthly NOTAM Summary PDFs into JSON/JS and the HTML data block. |
| `notams-my.json`, `notams-my.js` | Generated data artifacts (same content as the inline block). |
| `test_parse_notam_summary.py` | Parser unit tests. |
| `test_e2e_board.py` | End-to-end browser tests (Playwright + installed Edge). |
| `install-task.ps1`, `install-task.cmd` | Register the optional daily refresh task. |
| `refresh-notams.cmd` | Runs the refresh; used by the task. |
| `build-installer.ps1` | Rebuilds `MalaysiaMetarBoardInstaller.cmd` after changes. |

Run the tests:

```cmd
python -m pip install pypdf pytest playwright
python -m pytest test_parse_notam_summary.py test_e2e_board.py -q
```

The E2E tests use Microsoft Edge through Playwright, so no browser download is needed on Windows. On other systems, run `playwright install chromium` and set `PW_CHANNEL=chromium`; the GitHub Actions workflow (`.github/workflows/tests.yml`) does this automatically. The accessibility test needs axe-core: put `axe.min.js` next to the tests (or set `AXE_PATH`); it is skipped when missing, and CI downloads it.

Design notes:

- Single-file app: no build step, no framework, no external assets.
- `VERSION` in the HTML is compared with the latest GitHub release (at most once a day); bump it with the release tag.
- The NOTAM data is inlined so the page also works from `file://` (browsers block most local fetches).
- Interpretation is deterministic: schedules are decoded by rules, not by AI; anything undecodable is labelled rather than guessed.
- Live NOTAM providers are optional and fetched only on demand, to conserve free API calls.

## License

MIT. See `LICENSE`.
