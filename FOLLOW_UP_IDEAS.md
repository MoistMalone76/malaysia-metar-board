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
- ABT warnings (aerodrome / wind shear) with NIL filtering, coverage states and error-path tests.
- Attribute the NOTAM age warning to CAAM, with a tooltip explaining the monthly issue cadence.
- Bandit clean: http(s)-only scheme guard in `http_get` (with a test) and `usedforsecurity=False` for the cache-filename SHA1.
- GitHub Actions CI (`.github/workflows/tests.yml`): pytest on Ubuntu with bundled Chromium; the E2E suite takes `PW_CHANNEL` and skips when the browser is missing.
- Live NOTAM error paths tested (key rejected, rate limit) for both providers.
- Version check on startup: `VERSION` in the footer, compared with the latest GitHub release (once a day, silent offline), with an update link.
- Board status page (footer **status**): source health, last attempt and error, ABT/NOTAM ages, version, storage, and copyable diagnostics.
- Delta view between summaries: NEW/CHANGED badges, a delta chip and a "Changes only" filter, computed by the parser against the previous snapshot.
- Map view of the filtered NOTAMs (inline SVG, no tiles): aerodromes with notices, click-to-filter, and coordinate points from FIR-level entries.
- Automated accessibility check (axe-core) of the board, the NOTAM dialog and the station drawer; the five issues it first found are fixed (inert drawer, group roles, nil-card contrast, stretched card button).
- Auto-open the board after install, and after a scheduled refresh only when the NOTAM data changed.

## Still open, ranked by value

Nothing open right now.

Dropped as won't-do: **manual NOTAM refresh from the page** - browsers cannot run Python or rewrite the embedded data, so it would need a local helper or installer, which contradicts the single-file, no-install design. The live NOTAM providers and the documented one-command refresh cover that need.
