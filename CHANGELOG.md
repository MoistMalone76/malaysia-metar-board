# Changelog

All notable changes to the Malaysia METAR Board. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[semantic versioning](https://semver.org/).

## [1.1] - 2026-12-23

### Added

- Board status page (footer **status**): source health, last attempt and error,
  ABT and NOTAM data ages, version, storage, and copyable diagnostics.
- Version check against the latest GitHub release, with an update hint in the footer.
- NOTAM delta view: NEW/CHANGED tags, a delta chip and a **Changes only** filter,
  computed by the parser against the previous snapshot.
- Map view of the filtered NOTAMs (inline SVG, no tiles): aerodromes with notices,
  click-to-filter, and coordinate points from FIR-level entries.
- CI workflow (GitHub Actions) running the test suite.
- Automated accessibility test (axe-core), skipped when axe-core is absent.
- Auto-open the board after install, and after a refresh that changed data.

### Changed

- The NOTAM age warning is attributed to CAAM and explains the monthly issue cadence.
- Nil station cards and NOTAM status badges no longer rely on opacity for contrast.
- Cards use a stretched button instead of a button role wrapping the star button.
- The closed station drawer is `inert`.
- The E2E suite can run on Playwright's bundled Chromium via `PW_CHANNEL`.

### Fixed

- `http_get` refuses non-http(s) URLs (with a test); the cache-filename SHA1 is
  marked `usedforsecurity=False`.

## [1.0] - 2026-12-20

- First public release: live METAR board for 33 Malaysian aerodromes, ATIS and
  ABT MET REPORT fallback, embedded monthly NOTAM summary with filters and
  exports, optional live NOTAM providers, dark/light themes.
