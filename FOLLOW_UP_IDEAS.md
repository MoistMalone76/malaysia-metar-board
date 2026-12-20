# Follow-up ideas for the Malaysia METAR Board

## Already done

- Show data age and a stale-data warning.
- Search and filter (series, status, station, closures, free text).
- Active / next / expired evaluation from the NOTAM schedule.
- Export the filtered list to CSV or JSON.
- Dark and light views.
- Optional live NOTAM providers (ICAO API Data Service, Notamify) with user-supplied keys.
- Affected-element extraction (runway, taxiway, navaid, airspace).
- Daily scheduled refresh of the monthly summary.

## Still open, ranked by value

1. **Delta view between refreshes.** Highlight what is new or removed since the last run. Operators care most about change.
2. **Manual NOTAM refresh from the page.** Needs a small local helper, since browsers cannot run Python or write files.
3. **Health page.** Last refresh time, Python status and task status in one place. Most support questions are "why is my data old?".
4. **Map view of NOTAM locations.** Plot affected airports and areas; coordinates are already parsed.
5. **Auto-open the board** after install and after each scheduled refresh.
6. **Version check on startup.** Warn when a newer release exists.

The highest value for the least effort is likely 1, 2 and 3.
