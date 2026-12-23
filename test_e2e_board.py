"""End-to-end browser tests for the Malaysia METAR board.

Runs the real HTML in headless Edge via Playwright, with deterministic
fixtures and stubbed network feeds. No real network access is needed.

Setup (dev only):
    python -m pip install playwright pytest
    # Edge is used as the browser; no `playwright install` download needed.
    # Elsewhere: playwright install chromium and set PW_CHANNEL=chromium.

Run:
    python -m pytest test_e2e_board.py -q
"""
import json
import os
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from playwright.sync_api import Error, expect, sync_playwright

BOARD_URL = Path(__file__).with_name("malaysia-metar-board.html").as_uri()
STUB_METAR = "WMKK 190259Z 09005KT 9999 FEW030 SCT150 31/25 Q1008\n"
# Edge is used on Windows so no browser download is needed. Set PW_CHANNEL=chromium
# to use Playwright's bundled Chromium instead (CI does this after `playwright install chromium`).
CHANNEL = os.environ.get("PW_CHANNEL", "msedge")


@pytest.fixture(scope="session")
def now():
    return datetime.now(timezone.utc).replace(second=0, microsecond=0)


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel=None if CHANNEL == "chromium" else CHANNEL, headless=True)
        except Error as e:
            pytest.skip(f"Browser channel {CHANNEL!r} is unavailable: {e}")
        yield b
        b.close()


@pytest.fixture()
def page(browser, now):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    pg = ctx.new_page()
    b = (now - timedelta(days=1)).strftime("%y%m%d%H%M")
    c = (now + timedelta(days=2)).strftime("%y%m%d%H%M")
    live_payload = json.dumps([{
        "id": "A9999/26", "location": "WMKK", "Qcode": "QMRLC",
        "startdate": _iso(now - timedelta(days=1)), "enddate": _iso(now + timedelta(days=2)),
        "message": "RWY 14/32 CLSD FOR WIP.",
        "all": f"A9999/26 NOTAMN Q) WMFC/QMRLC/IV/NBO/A/000/999/0245N10142E005 A) WMKK B) {b} C) {c} "
               "E) RWY 14/32 CLSD FOR WIP. F) SFC G) 5000FT AMSL",
    }])
    notamify_payload = json.dumps({
        "notams": [{
            "notam_number": "N8888/26", "location": "WMKK",
            "starts_at": _iso(now - timedelta(days=1)), "ends_at": _iso(now + timedelta(days=2)),
            "is_permanent": False, "is_estimated": False,
            "message": "TWY B CLSD.",
            "icao_message": f"N8888/26 NOTAMN Q) WMFC/QMXLC/IV/NBO/A/000/999/0245N10142E005 A) WMKK B) {b} C) {c} "
                            "E) TWY B CLSD. F) SFC G) 1000FT AMSL",
            "interpretation": {
                "category": "AERODROME", "subcategory": "MOVEMENT_AREA",
                "excerpt": "Taxiway B closed.", "description": "TWY B CLSD DUE TO WIP.",
                "affected_elements": [{"effect": "CLOSED", "type": "TAXIWAY", "identifier": "B", "details": "closed"}],
                "schedule_description": "",
            },
        }],
        "total_count": 1, "page": 1, "per_page": 30,
    })

    def handle(route):
        url = route.request.url
        if "metar.vatsim.net" in url:
            route.fulfill(status=200, content_type="text/plain", body=STUB_METAR)
        elif "applications.icao.int/dataservices/api/notams-realtime-list" in url:
            route.fulfill(status=200, content_type="application/json", body=live_payload)
        elif "api.notamify.com/api/v2/notams" in url:
            route.fulfill(status=200, content_type="application/json", body=notamify_payload)
        else:
            route.abort()

    pg.route(re.compile(r"^https?://"), handle)
    yield pg
    ctx.close()


@pytest.fixture(autouse=True)
def fail_on_page_errors(page):
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    yield
    assert not errors, f"uncaught page errors: {errors}"


# ---------------- deterministic NOTAM fixture ----------------
def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:00Z")


def _entry(nid, loc, start, end, *, schedule="", segments=None, text="", tags=None,
           affected=None, coords=None, permanent=False, parsed=True, windowed=False):
    return {
        "id": nid, "series": nid[0], "type": "NOTAMN", "location": loc,
        "start": _iso(start) if start else None,
        "end": _iso(end) if end else None,
        "endEstimated": False, "permanent": permanent,
        "schedule": schedule, "scheduleParsed": parsed,
        "scheduleWindowed": windowed or bool(segments),
        "segments": segments or [],
        "text": text, "lower": "SFC", "upper": "2000FT AMSL",
        "tags": tags or [],
        "affected": affected or {"runways": [], "taxiways": [], "navaids": [], "airspace": []},
        "coords": coords or [],
    }


@pytest.fixture(scope="session")
def fixture_data(now):
    tomorrow = (now + timedelta(days=1)).date()
    tomorrow_iso = tomorrow.isoformat()
    schedule = f"{tomorrow.strftime('%b').upper()} {tomorrow.day:02d} 0000-0100"
    notams = [
        # ACTIVE, FIR level, coordinates close to WMKK (station view should include it)
        _entry("A0001/26", "WMFC", now - timedelta(days=1), now + timedelta(days=2),
               text="UA ACT WILL TAKE PLACE WI 5 NM RADIUS OF 0245N 10142E",
               tags=["AIRSPACE"], coords=[{"lat": 2.75, "lon": 101.70}]),
        # ACTIVE, FIR level, coordinates far from WMKK (station view should exclude it)
        _entry("A0002/26", "WMFC", now - timedelta(days=1), now + timedelta(days=2),
               text="UA ACT WILL TAKE PLACE WI 5 NM RADIUS OF 0530N 10300E",
               tags=["AIRSPACE"], coords=[{"lat": 5.5, "lon": 103.0}]),
        # ACTIVE, closure with affected elements
        _entry("A0003/26", "WMKK", now - timedelta(days=1), now + timedelta(days=1),
               text="RWY 14/32 CLSD DUE WIP. TWY A U/S.",
               tags=["CLOSURE", "RUNWAY", "TAXIWAY", "WIP"],
               affected={"runways": ["14/32"], "taxiways": ["A"], "navaids": [], "airspace": []}),
        _entry("A0004/26", "WMKK", now - timedelta(days=5), now - timedelta(days=1)),
        _entry("A0005/26", "WMKK", now + timedelta(days=1), now + timedelta(days=3)),
        # NEXT: active again tomorrow 00:00-01:00
        _entry("A0006/26", "WMKK", now - timedelta(days=1), now + timedelta(days=10),
               schedule=schedule,
               segments=[{"from": tomorrow_iso, "to": tomorrow_iso, "dow": None,
                          "times": [["00:00", "01:00"]]}]),
        # SCHED: daylight schedule, intentionally not decoded
        _entry("A0007/26", "WMKK", now - timedelta(days=1), now + timedelta(days=1),
               schedule="HJ", parsed=False),
        # LATER: a decoded schedule whose windows all fall outside the validity
        _entry("A0008/26", "WMKK", now - timedelta(days=1), now + timedelta(days=1),
               schedule="JAN 01 0000-0100", windowed=True),
        _entry("A0009/26", "WMKK", now - timedelta(days=1), None, permanent=True),
        _entry("D0001/26", "WBKK", now - timedelta(days=1), now + timedelta(days=1)),
        # foreign: must never be shown
        _entry("D0002/26", "WBSB", now - timedelta(days=1), now + timedelta(days=1)),
    ]
    locations = {}
    for n in notams:
        g = locations.setdefault(n["location"], {
            "icao": n["location"], "count": 0, "closure": 0,
            "foreign": n["location"] == "WBSB", "ids": [],
        })
        g["count"] += 1
        g["closure"] += int("CLOSURE" in n["tags"])
        g["ids"].append(n["id"])
    return {
        "generated": _iso(now), "issue": "e2e", "asAt": _iso(now - timedelta(days=1)),
        "source": {"authority": "test", "page": "https://example.invalid/notam-summary", "pdfs": []},
        "counts": {"total": len(notams), "series": {}, "closures": 1, "locations": len(locations), "malaysia": len(notams) - 1},
        "warnings": [], "locations": locations, "notams": notams,
    }


def _load_board(page, data):
    page.goto(BOARD_URL)
    page.wait_for_selector('.card[data-icao="WMKK"]', timeout=15000)
    page.evaluate("data => { document.querySelector('#notamData').textContent = JSON.stringify(data); }", data)


def _open_board(page, data):
    _load_board(page, data)
    page.click("#notamBtn")
    expect(page.locator("#notamDlg")).to_be_visible()
    expect(page.locator("#notamList .notam-group").first).to_be_visible()


def _badge_counts(page):
    return {
        "active": page.locator(".notam-state.on").count(),
        "next": page.locator(".notam-state.next").count(),
        "upcoming": page.locator(".notam-state.up").count(),
        "expired": page.locator(".notam-state.exp").count(),
        "sched": page.locator(".notam-state.unk").count(),
        "later": page.locator(".notam-state.later").count(),
    }


def test_dialog_renders_fixture(page, fixture_data):
    _open_board(page, fixture_data)
    assert page.evaluate("document.activeElement && document.activeElement.id") == "notamQ"
    assert page.locator(".notam-item").count() == 9  # expired hidden, WBSB foreign hidden
    groups = page.locator(".notam-group h4 .loc").all_text_contents()
    assert {"WMFC", "WMKK", "WBKK"} <= set(groups)
    assert "WBSB" not in groups
    assert _badge_counts(page) == {"active": 5, "next": 1, "upcoming": 1, "expired": 0, "sched": 1, "later": 1}
    meta = page.locator("#notamMeta").inner_text()
    assert "10 NOTAMs" in meta and "3 locations" in meta


def test_filters_and_search(page, fixture_data):
    _open_board(page, fixture_data)

    page.click('#notamSeriesSeg [data-series="D"]')
    assert page.locator(".notam-item").count() == 1
    assert page.locator(".notam-id").first.inner_text().startswith("D")

    page.click('#notamSeriesSeg [data-series="ALL"]')
    page.check("#notamCrit")
    assert page.locator(".notam-item").count() == 1
    assert page.locator(".notam-id").first.inner_text() == "A0003/26"
    page.uncheck("#notamCrit")

    page.select_option("#notamStatus", "expired")
    assert page.locator(".notam-item").count() == 1
    assert page.locator(".notam-state.exp").count() == 1

    page.select_option("#notamStatus", "active")
    assert page.locator(".notam-item").count() == 5
    assert page.locator(".notam-state:not(.on)").count() == 0
    page.select_option("#notamStatus", "open")

    page.fill("#notamQ", "A0006/26")
    assert page.locator(".notam-item").count() == 1
    assert "1 shown" in page.locator("#notamCount").inner_text()


def test_notam_delta_view(page, fixture_data, now):
    data = dict(fixture_data)
    data["delta"] = {
        "fromIssue": "e2e-previous", "fromGenerated": _iso(now - timedelta(days=2)),
        "added": ["A0003/26"], "removed": ["A0999/25"], "changed": ["A0001/26"],
    }
    _open_board(page, data)
    chip = page.locator("#notamDeltaChip")
    expect(chip).to_contain_text("+1 new")
    expect(chip).to_contain_text("1 changed")
    expect(chip).to_contain_text("1 removed")
    expect(page.locator(".notam-item", has_text="A0003/26").locator("i.delta-add")).to_have_text("NEW")
    expect(page.locator(".notam-item", has_text="A0001/26").locator("i.delta-chg")).to_have_text("CHANGED")
    chip.click()
    expect(page.locator("#notamChange")).to_be_checked()
    assert page.locator(".notam-item").count() == 2  # only the added and changed ones


def test_notam_map_view(page, fixture_data):
    _open_board(page, fixture_data)
    page.check("#notamMapToggle")
    expect(page.locator("#notamMap svg")).to_be_visible()
    expect(page.locator("#notamList")).to_be_hidden()
    # A0003 sits at WMKK; A0001 and A0002 are FIR entries with coordinates.
    expect(page.locator('#notamMap .ap-hit[data-map-icao="WMKK"]')).to_have_count(1)
    assert page.locator("#notamMap .pt").count() == 2
    legend = page.locator("#notamMap .notam-map-legend")
    expect(legend).to_contain_text("2 with NOTAMs")
    expect(legend).to_contain_text("2 coordinate points")
    expect(legend).to_contain_text("9 NOTAMs shown")
    # Clicking an airport on the map filters the station view.
    page.click('#notamMap [data-map-icao="WMKK"] circle')
    assert page.input_value("#notamStation") == "WMKK"


AXE = Path(os.environ.get("AXE_PATH") or Path(__file__).with_name("axe.min.js"))


def _axe_violations(page):
    if not page.evaluate("typeof axe === 'object'"):
        page.add_script_tag(path=str(AXE.resolve()))
    return page.evaluate(
        """async () => {
            const r = await axe.run();
            return r.violations.map(v => ({
                id: v.id, impact: v.impact, help: v.help,
                nodes: v.nodes.slice(0, 3).map(n => n.target.join(" "))
            }));
        }""")


def _serious(violations):
    return [v for v in violations if v["impact"] in ("serious", "critical")]


def test_accessibility_board_and_notam_dialog(page, fixture_data):
    if not AXE.exists():
        pytest.skip("axe-core not available: set AXE_PATH or put axe.min.js next to the tests")
    _load_board(page, fixture_data)
    bad = _serious(_axe_violations(page))
    assert not bad, "board: " + json.dumps(bad, indent=1)
    page.click("#notamBtn")
    expect(page.locator("#notamList .notam-group").first).to_be_visible()
    bad = _serious(_axe_violations(page))
    assert not bad, "NOTAM dialog: " + json.dumps(bad, indent=1)
    page.click('[data-notam-close]')
    page.click('.card[data-icao="WMKK"]')
    expect(page.locator("#drawer")).to_have_class(re.compile(r"\bon\b"))
    bad = _serious(_axe_violations(page))
    assert not bad, "station drawer: " + json.dumps(bad, indent=1)


def test_station_view(page, fixture_data):
    _open_board(page, fixture_data)
    page.select_option("#notamStatus", "all")
    page.select_option("#notamStation", "WMKK")
    ids = page.locator(".notam-id").all_text_contents()
    assert len(ids) == 8  # seven WMKK NOTAMs + the nearby WMFC one
    assert "A0001/26" in ids      # FIR entry within 25 NM
    assert "A0002/26" not in ids  # FIR entry far away
    assert set(page.locator(".notam-group h4 .loc").all_text_contents()) == {"WMFC", "WMKK"}


def test_affected_elements_in_details(page, fixture_data):
    _open_board(page, fixture_data)
    page.fill("#notamQ", "A0003/26")
    page.locator(".notam-item summary").first.click()
    expect(page.locator(".notam-item[open] .notam-body")).to_contain_text("Affected: RWY 14/32 \u00b7 TWY A")


def test_drawer_monthly_summary_link(page, fixture_data):
    _load_board(page, fixture_data)
    page.click('.card[data-icao="WMKK"]')
    expect(page.locator("#drawer")).to_have_class(re.compile(r"\bon\b"))
    link = page.locator("#dwBody [data-notam-station]")
    link.wait_for(state="visible", timeout=15000)
    link.click()
    expect(page.locator("#notamDlg")).to_be_visible()
    assert page.input_value("#notamStation") == "WMKK"
    assert "on" not in (page.locator("#drawer").get_attribute("class") or "")


def test_stale_summary_warning(page, fixture_data, now):
    data = dict(fixture_data)
    data["asAt"] = _iso(now - timedelta(days=40))
    _open_board(page, data)
    stale = page.locator("#notamMeta .nm-stale")
    expect(stale).to_contain_text("CAAM summary is 40 days old")
    expect(stale).to_have_attribute("title", re.compile("monthly"))


def test_empty_state_can_clear_filters(page, fixture_data):
    _open_board(page, fixture_data)
    page.fill("#notamQ", "ZZZZ-nothing")
    expect(page.locator(".notam-empty")).to_contain_text("No NOTAMs match this filter")
    page.click("#notamClear")
    assert page.locator(".notam-item").count() == 9
    assert page.input_value("#notamQ") == ""


def test_export_csv_of_filtered_list(page, fixture_data):
    _open_board(page, fixture_data)
    page.select_option("#notamStatus", "active")
    with page.expect_download() as dl:
        page.click('[data-export="csv"]')
    download = dl.value
    assert download.suggested_filename.endswith(".csv")
    content = Path(download.path()).read_text(encoding="utf-8")
    lines = content.strip().splitlines()
    assert lines[0].startswith("id,series,type,location")
    assert len(lines) == 6  # header + the five active NOTAMs


def test_live_notams_with_own_key(page, fixture_data):
    calls = []
    page.on("request", lambda r: calls.append(r.url) if "applications.icao.int" in r.url else None)
    _load_board(page, fixture_data)
    page.click("#settingsBtn")
    page.fill("#setNotamKey", "test-key")
    page.click("#saveSettings")
    expect(page.locator("#settingsDlg")).to_be_hidden()
    assert page.evaluate("JSON.parse(localStorage.getItem('my-metar-board-v1')).notamKeys.icao") == "test-key"

    page.click("#notamBtn")
    expect(page.locator("#notamLiveBtn")).to_be_visible()
    page.click("#notamLiveBtn")
    item = page.locator(".notam-item", has_text="A9999/26")
    expect(item).to_be_visible()
    expect(item.locator(".notam-tags i.live")).to_be_visible()
    expect(item.locator(".notam-state.on")).to_be_visible()
    assert calls, "no ICAO API request was made"
    assert "api_key=test-key" in calls[0] and "locations=" in calls[0]


def test_live_notams_with_notamify_token(page, fixture_data):
    calls = []
    page.on("request", lambda r: calls.append(r) if "api.notamify.com" in r.url else None)
    _load_board(page, fixture_data)
    page.click("#settingsBtn")
    page.select_option("#setNotamProvider", "notamify")
    page.fill("#setNotamKey", "notamify-token")
    page.click("#saveSettings")
    expect(page.locator("#settingsDlg")).to_be_hidden()
    saved = "JSON.parse(localStorage.getItem('my-metar-board-v1'))"
    assert page.evaluate(saved + ".notamProvider") == "notamify"
    assert page.evaluate(saved + ".notamKeys.notamify") == "notamify-token"

    page.click("#notamBtn")
    expect(page.locator("#notamLiveBtn")).to_be_visible()
    page.click("#notamLiveBtn")
    item = page.locator(".notam-item", has_text="N8888/26")
    expect(item).to_be_visible()
    expect(item.locator(".notam-tags i.live")).to_be_visible()
    assert calls, "no Notamify request was made"
    assert "location=WMFC" in calls[0].url
    headers = {k.lower(): v for k, v in calls[0].headers.items()}
    assert headers.get("authorization") == "Bearer notamify-token"


def test_live_notams_key_rejected(page, fixture_data):
    page.route(re.compile(r"applications\.icao\.int/dataservices/api/notams-realtime-list"),
               lambda route: route.fulfill(status=401, content_type="application/json", body="{}"))
    _load_board(page, fixture_data)
    page.click("#settingsBtn")
    page.fill("#setNotamKey", "bad-key")
    page.click("#saveSettings")
    page.click("#notamBtn")
    page.click("#notamLiveBtn")
    expect(page.locator("#toasts .toast", has_text="Live NOTAMs failed")).to_contain_text("ICAO API key rejected")
    expect(page.locator("#notamLive")).to_contain_text("0 live")


def test_live_notams_rate_limited(page, fixture_data):
    page.route(re.compile(r"api\.notamify\.com/api/v2/notams"),
               lambda route: route.fulfill(status=429, content_type="application/json", body="{}"))
    _load_board(page, fixture_data)
    page.click("#settingsBtn")
    page.select_option("#setNotamProvider", "notamify")
    page.fill("#setNotamKey", "token")
    page.click("#saveSettings")
    page.click("#notamBtn")
    page.click("#notamLiveBtn")
    expect(page.locator("#toasts .toast", has_text="Live NOTAMs failed")).to_contain_text("Notamify rate limit reached")


def test_abt_warnings_in_ui(page):
    # Pin the board clock mid-month so the warning VALID windows never land on
    # a day or month boundary.
    page.clock.install(time=datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc))
    feed = [[
        "WMKK WS WRNG 3 VALID 151130/151500 WS RWY 14 MOD OBS=",
        "WMKK WS WRNG 4 VALID 151130/151500 NIL=",
        "WBKK AD WRNG 2 VALID 151130/151500 HVY TSRA OBS=",
        "WMKP WS WRNG 5 VALID 150000/150200 WS RWY 32 MOD OBS=",
    ]]
    page.route(re.compile(r"abt\.met\.gov\.my/api/api"),
               lambda route: route.fulfill(status=200, content_type="application/json",
                                          body=json.dumps(feed)))
    page.goto(BOARD_URL)
    page.wait_for_selector('.card[data-icao="WMKK"]', timeout=15000)

    # Wind shear warning: badge on the card, decoded in the drawer.
    ws_badge = page.locator('.card[data-icao="WMKK"] .src.warn')
    expect(ws_badge).to_have_text("WX")
    expect(ws_badge).to_have_attribute("title", "Wind shear warning 3")
    page.click('.card[data-icao="WMKK"]')
    expect(page.locator("#drawer")).to_have_class(re.compile(r"\bon\b"))
    items = page.locator("#dwBody .warn-item")
    expect(items).to_have_count(1)  # the NIL line is dropped
    expect(items.first.locator(".warn-top b")).to_have_text("Wind shear warning 3")
    expect(items.first.locator(".warn-txt")).to_contain_text("Wind shear runway 14")
    page.click("#dwClose")

    # Aerodrome warning is labelled by kind, not as wind shear.
    ad_badge = page.locator('.card[data-icao="WBKK"] .src.warn')
    expect(ad_badge).to_have_attribute("title", "Aerodrome warning 2")
    page.click('.card[data-icao="WBKK"]')
    expect(page.locator("#dwBody .warn-top b")).to_have_text("Aerodrome warning 2")
    expect(page.locator("#dwBody .warn-txt")).to_contain_text("thunderstorm with rain")
    page.click("#dwClose")

    # In the feed but only an expired warning: covered, nothing current.
    page.click('.card[data-icao="WMKP"]')
    expect(page.locator("#dwBody")).to_contain_text("No current aerodrome or wind shear warning")
    page.click("#dwClose")

    # Not in the feed at all: say so instead of implying "no warning".
    page.click('.card[data-icao="WMKD"]')
    expect(page.locator("#dwBody")).to_contain_text("not covered by ABT")


def test_abt_warnings_http_error_degrades(page):
    page.route(re.compile(r"abt\.met\.gov\.my/api/api"),
               lambda route: route.fulfill(status=500, content_type="text/plain", body="server error"))
    page.goto(BOARD_URL)
    page.wait_for_selector('.card[data-icao="WMKK"]', timeout=15000)

    # The METAR board keeps working and claims no warnings it does not have.
    assert page.locator(".src.warn").count() == 0
    page.click('.card[data-icao="WMKK"]')
    expect(page.locator("#dwBody .warn-sec")).to_have_count(0)


def test_abt_warnings_malformed_feed_degrades(page):
    feed = [["NOT A WARNING"], "not a group", None, [None, 42, {"x": 1}]]
    page.route(re.compile(r"abt\.met\.gov\.my/api/api"),
               lambda route: route.fulfill(status=200, content_type="application/json",
                                          body=json.dumps(feed)))
    page.goto(BOARD_URL)
    page.wait_for_selector('.card[data-icao="WMKK"]', timeout=15000)

    assert page.locator(".src.warn").count() == 0
    page.click('.card[data-icao="WMKK"]')
    expect(page.locator("#dwBody .warn-sec")).to_have_count(0)


def test_update_available_in_footer(page):
    page.route(re.compile(r"api\.github\.com/repos/.*/releases/latest"),
               lambda route: route.fulfill(status=200, content_type="application/json",
                                          body=json.dumps({"tag_name": "v99.0"})))
    page.goto(BOARD_URL)
    foot = page.locator("#footUpdate")
    expect(foot).to_contain_text("v1.1")
    expect(foot).to_contain_text("update v99.0 available")


def test_health_dialog_reports_state(page, fixture_data):
    _load_board(page, fixture_data)
    page.click("#healthBtn")
    dlg = page.locator("#healthDlg")
    expect(dlg).to_be_visible()
    expect(dlg).to_contain_text("Weather feed")
    expect(dlg).to_contain_text("VATSIM METAR")
    expect(dlg).to_contain_text("NOTAM summary")
    expect(dlg).to_contain_text("e2e")  # the injected summary's issue label
    expect(dlg).to_contain_text("v1.1")
    expect(dlg.locator("#healthCopy")).to_be_visible()
    page.keyboard.press("Escape")
    expect(dlg).to_be_hidden()


def test_no_data_error_state(page, tmp_path):
    html = Path(__file__).with_name("malaysia-metar-board.html").read_text(encoding="utf-8")
    html = re.sub(r'(<script id="notamData" type="application/json">).*?(</script>)', r"\1{}\2", html, flags=re.S)
    target = tmp_path / "board.html"
    target.write_text(html, encoding="utf-8")
    page.goto(target.as_uri())
    page.wait_for_selector("#notamBtn")
    page.click("#notamBtn")
    expect(page.locator("#notamRetry")).to_be_visible()
    expect(page.locator(".notam-empty")).to_contain_text("NOTAM summary unavailable")


def test_external_data_fallback(page, tmp_path):
    html = Path(__file__).with_name("malaysia-metar-board.html").read_text(encoding="utf-8")
    html = re.sub(r'(<script id="notamData" type="application/json">).*?(</script>)', r"\1{}\2", html, flags=re.S)
    target = tmp_path / "board.html"
    target.write_text(html, encoding="utf-8")
    shutil.copy(Path(__file__).with_name("notams-my.js"), tmp_path / "notams-my.js")
    page.goto(target.as_uri())
    page.wait_for_selector("#notamBtn")
    page.click("#notamBtn")
    expect(page.locator(".notam-group").first).to_be_visible()


def test_closes_with_escape(page, fixture_data):
    _open_board(page, fixture_data)
    page.keyboard.press("Escape")
    expect(page.locator("#notamDlg")).to_be_hidden()
    assert page.evaluate("document.activeElement && document.activeElement.id") == "notamBtn"
