"""Tests for the Malaysia NOTAM summary parser.

Run with:  python -m pytest test_parse_notam_summary.py -q
(pytest is a dev dependency; the parser itself only needs pypdf.)
"""
import json
from pathlib import Path

import pytest

import parse_notam_summary as p


def test_http_get_rejects_non_http_urls():
    with pytest.raises(ValueError):
        p.http_get("file:///etc/passwd")
    with pytest.raises(ValueError):
        p.http_get("ftp://example.com/summary.pdf")


def test_compute_delta():
    old = {"issue": "old", "generated": "2026-01-01T00:00:00Z", "notams": [
        {"id": "A1", "location": "WMKK", "text": "one"},
        {"id": "A2", "location": "WMKK", "text": "two"},
        {"id": "A3", "location": "WMKK", "text": "three"},
    ]}
    new = {"notams": [
        {"id": "A1", "location": "WMKK", "text": "one"},
        {"id": "A2", "location": "WMKK", "text": "two CHANGED"},
        {"id": "A4", "location": "WMKK", "text": "four"},
    ]}
    d = p.compute_delta(old, new)
    assert d["fromIssue"] == "old"
    assert d["added"] == ["A4"]
    assert d["removed"] == ["A3"]
    assert d["changed"] == ["A2"]
    assert p.compute_delta(None, new) is None


def test_notam_time_formats():
    assert p.parse_notam_time("2611020001") == ("2026-11-02T00:01:00Z", False)
    assert p.parse_notam_time("PERM") == (None, False)
    assert p.parse_notam_time("2611301000EST") == ("2026-11-30T10:00:00Z", True)


def test_split_fields_keeps_parentheses_in_e():
    body = ("\nA) WMKK B) 2611010000 C) 2612010000 \nD) DLY 0100-0900 \n"
            "E) CRANE AT (BORF) \nF) SFC G) 400FT AGL)")
    f = p.split_fields(body)
    assert f["A"] == "WMKK"
    assert f["B"] == "2611010000"
    assert f["C"] == "2612010000"
    assert f["D"].strip() == "DLY 0100-0900"
    assert f["E"].strip() == "CRANE AT (BORF)"
    assert f["F"].strip() == "SFC"
    assert f["G"].strip() == "400FT AGL"


def test_split_fields_notamr_prefix():
    body = "\nA4262/26 \nA) WMKA B) 2610290600 C) 2611061000 \nE) CRANE ERECTED \nF) GND G) 65FT AMSL)"
    f = p.split_fields(body)
    assert f["A"] == "WMKA" and f["E"].strip() == "CRANE ERECTED"


def test_coords_hemispheres():
    ne = p.parse_coords("0312N 10142E")[0]
    assert abs(ne["lat"] - 3.2) < 1e-6 and abs(ne["lon"] - 101.7) < 1e-6
    sw = p.parse_coords("0312S 10142W")[0]
    assert abs(sw["lat"] + 3.2) < 1e-6 and abs(sw["lon"] + 101.7) < 1e-6


def test_affected_elements():
    a = p.derive_affected("RWY 14/32 CLSD. TWY A AND B U/S. DVOR VKL U/S. UA ACT WI WMD231.")
    assert a["runways"] == ["14/32"]
    assert a["taxiways"] == ["A", "B"]
    assert a["navaids"] == ["DVOR VKL"]
    assert a["airspace"] == ["WMD231"]


def test_schedule_daily_overnight():
    segs, ok = p.parse_schedule("DLY 2300-1100", "2026-11-01T00:00:00Z")
    assert ok and segs == [{"from": None, "to": None, "dow": None, "times": [["23:00", "11:00"]]}]


def test_schedule_multiple_windows():
    segs, ok = p.parse_schedule("2200-0200 0230-0530 0600-0800", "2026-11-01T00:00:00Z")
    assert ok and len(segs[0]["times"]) == 3


def test_schedule_explicit_dates():
    segs, ok = p.parse_schedule("NOV 18 0800 - 1000 NOV 19 - 20 0700 - 0900", "2026-11-01T00:00:00Z")
    assert ok
    assert [(s["from"], s["to"]) for s in segs] == [("2026-11-18", "2026-11-18"), ("2026-11-19", "2026-11-20")]


def test_schedule_weekdays():
    segs, ok = p.parse_schedule("DLY MON-FRI:0900-2300 SAT AND SUN:1600-1559", "2026-11-01T00:00:00Z")
    assert ok
    assert segs[0]["dow"] == [1, 2, 3, 4, 5]
    assert segs[1]["dow"] == [0, 6]


def test_schedule_daylight_is_flagged_not_guessed():
    segs, ok = p.parse_schedule("OCT 27 0520-1126 OCT 28- JAN 27 HJ", "2026-10-27T00:00:00Z")
    assert segs == [] and ok is False


def test_clamp_segments_drops_wrong_year():
    segs = [{"from": "2025-12-01", "to": "2025-12-02", "dow": None, "times": [["01:00", "09:00"]]},
            {"from": "2026-11-10", "to": "2026-11-10", "dow": None, "times": [["01:00", "09:00"]]}]
    kept = p._clamp_segments(segs, "2026-11-01T00:00:00Z", "2026-11-30T00:00:00Z")
    assert [s["from"] for s in kept] == ["2026-11-10"]


# Every D) format seen in a real CAAM summary (Nov 2026 + Jul 2025).
SCHEDULES = [
    "DLY 2300-1100", "DLY 0000-0900", "DLY 0100-0900", "DLY 0100-1000", "DLY 0200-0800",
    "DLY 0000-1000", "0000-0900", "0100-0900", "0000-1000", "DLY 0000 - 1000",
    "DLY 0100-0800", "NOV 2-6 0000-1100, NOV 7 0000-0500", "DLY 2200-1200",
    "DLY 2300 - 1100", "0000-1100", "0000-1600", "DLY 2330-0930", "DLY 0000-1100",
    "0100-0300", "EV FRI SAT AND SUN 1130-1230 1330-1430", "DLY 0001-0900",
    "0900-1500", "DLY 0001 - 1000", "DLY MON-FRI:0900-2300 SAT AND SUN:1600-1559",
    "DLY 0100 - 1000", "H24", "0001-2359", "DLY 2300-1200", "DLY 2300-2359 0000-1100",
    "DLY 2300-1800", "SEP 3 0330-0600 SEP 4 - NOV 30 0200-0600", "DLY 0030-0930",
    "DLY 0000-0400",
    "OCT 02 05 07 09 12 16 19 21 23 26 30 0001-0900 NOV 02 04 06 10 13 16 18 20 23 27 30 0001-0900",
    "OCT 2,9,16,23,30 0100-0900 NOV 6,13,20,27 0100-0900",
    "DLY 0000-0800", "DLY 0100-0400",
    "OCT 31 2300-2359 NOV 01-07 0000-1400 2300-2359 NOV 08 0000-1400",
    "OCT 26 28 0100-0800 NOV 2 4 9 11 0100-0800",
    "NOV 4,6,11,13,18,20,25,27 0000-1600 DEC 2,4,9,10,16,18,23,24,30,31 0000-1600",
    "DLY 0001-1000", "6 NOV 1500-1900 7 NOV 1100-1430",
    "OCT 29 0600-0700 0830-0930 OCT 30 0930-1030 NOV 01 0600-0700",
    "2 NOV 1400-2100 4 NOV 1100-1500", "DLY 2300-0100", "0001-1000", "1500-2359",
    "0100-0700", "SEP 01 11 30 OCT 01 05 30 NOV 03 18 27 0001-0900", "1600 - 1559",
    "DLY BTN 0001 - 1000", "DLY BTN 1600 - 1559", "0130-0400", "0001-0900",
    "DLY 0700-0830", "DLY 1400-2200", "1400-2100",
    "DEC 10-11 0900 - 1500 DEC 12 1230 - 1430", "DLY 0100 - 0900", "DEC 08 0100-0930",
    "NOV 24 0100-0900", "OCT 13,29 0100-0900 NOV 05 0100-0900", "DLY 1600-2200",
    "NOV 1,7,14,28 0100 - 0900 DEC 1,7,14,28 0100 - 0900",
    "DLY BTW 0100-0400", "DAILY 1700-2200", "0100-1000",
    "OCT 26 NOV 2,9,16,23,30 0100-1000",
    "NOV 18 0800 - 1000 NOV 19 - 20 0700 - 0900 NOV 21 0800 - 1000",
    "SEP 2 0200-0700 SEP 3-DEC 1 0100-0700", "DLY 0100-1100", "2300-1100",
    "05-06 0900-1500 07-08 1230-1430", "DLY 0200-1400", "21 NOV 1500-1515 22 NOV 1700-1715",
    "DLY 0000-0700", "2300-2359 0000-1200", "2200-0200 0230-0530 0600-0800 0900-1000",
]


def test_every_known_schedule_decodes():
    for s in SCHEDULES:
        if "HJ" in s:
            continue
        segs, ok = p.parse_schedule(s, "2026-11-01T00:00:00Z")
        assert ok, f"not decoded: {s}"
        if s == "H24":
            assert segs == []
            continue
        assert segs, f"no segments: {s}"


def test_generated_data_if_present():
    path = Path(__file__).with_name("notams-my.json")
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    for n in data["notams"]:
        if "HJ" in (n.get("schedule") or "").upper():
            continue
        segs, ok = p.parse_schedule(n.get("schedule") or "", n.get("start"))
        assert ok, f"{n['id']}: {n.get('schedule')}"
