# Malaysia METAR Board v1.1

A maintenance and visibility release: the board now tells you the state of its
own data, tracks what changed in the NOTAM summary, plots it on a map, and can
tell you when an update exists.

## Highlights

- **Board status page** (footer **status**): weather source health, last error,
  ABT and NOTAM data ages, installed version, storage availability - with a
  **Copy diagnostics** button for support reports.
- **Update hint**: the footer shows the installed version and links to the
  release when a newer one exists (checked at most once a day).
- **NOTAM delta view**: NEW and CHANGED tags, a delta chip in the top line and a
  **Changes only** filter showing what moved since the previous summary.
- **Map view**: the filtered NOTAMs plotted as an inline SVG map - aerodromes
  with notices (click to filter) and coordinate points from FIR-level entries.
  No tiles, works offline.
- **Clearer NOTAM age warning**: now says it is CAAM's summary that ages between
  monthly issues, not a board error.
- **Accessibility**: automated axe-core checks in the test suite, plus fixes
  (inert closed drawer, correct group roles, a single control per card, contrast).
- **CI**: the test suite runs on GitHub Actions.

## Install / upgrade

Download `malaysia-metar-board.html` and open it - that replaces your old copy.
The installer version additionally registers the optional daily NOTAM refresh:

- **Board only:** `malaysia-metar-board.html`
- **Installer:** `MalaysiaMetarBoardInstaller.cmd`

## Known limits

- **Not for operational use.** Always check the official aviation briefing.
- The NOTAM summary is CAAM's monthly snapshot, not a live feed; the age warning
  tells you how far behind it is.
- The daily refresh needs Python on Windows; the board itself needs nothing.

## Changelog

See [CHANGELOG.md](https://github.com/MoistMalone76/malaysia-metar-board/blob/main/CHANGELOG.md).
