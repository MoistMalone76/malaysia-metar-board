#!/usr/bin/env python3
"""
Parse Malaysia's Monthly NOTAM Summary (CAAM AIS) into a small data file the
METAR board can load, with no AI and no backend.

Sources (official, public):
  - Monthly NOTAM Summary page (A/C/D/F series PDFs), linked from the eAIP:
    https://aip.caam.gov.my/aip/eAIP/<issue>/html/NOTAMs/WM-NOTAM-summary-en-MS.html
  - Older combined summaries are also published on caam.gov.my.

Usage:
  python parse_notam_summary.py --latest
  python parse_notam_summary.py "COMBINED-JUL-2025.pdf"
  python parse_notam_summary.py A.pdf C.pdf D.pdf F.pdf -o notams-my.js

Outputs (next to malaysia-metar-board.html by default):
  notams-my.js    window.NOTAM_SUMMARY = {...};  (loads from file:// too)
  notams-my.json  same data as plain JSON

Requires: pypdf  (pip install pypdf)
"""

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:
    sys.exit("pypdf is required: pip install pypdf")

EIP_BASE = "https://aip.caam.gov.my/aip/eAIP/"
HISTORY_URL = EIP_BASE + "history-en-MS.html"
USER_AGENT = "Malaysia-METAR-Board/1.0 (local NOTAM summary parser)"

ENTRY_RE = re.compile(r"\(([A-Z]\d{4}/\d{2})\s+NOTAM([NRC])\s*")
FIELD_HEAD_RE = re.compile(
    r"\s*A\)\s*([A-Z]{4})\s*B\)\s*([0-9A-Z]+)\s*C\)\s*([0-9A-Z]+)\s*"
)

CLOSURE_RE = re.compile(
    r"\b(CLSD|CLOSED|CLOSE[DN]?|NOT AVBL|U/S|UNSERVICEABLE|OUT OF SERVICE|"
    r"SUSPENDED|WITHDRAWN|NOT USABLE|UNAVAILABLE|NOT AVAILABLE)\b"
)
TAG_RULES = [
    ("CLOSURE", CLOSURE_RE),
    ("RUNWAY", re.compile(r"\bRWY\b|\bRUNWAY\b")),
    ("TAXIWAY", re.compile(r"\bTWY\b|\bTAXIWAY\b")),
    ("APRON", re.compile(r"\bAPN\b|\bAPRON\b|\bSTAND\b|\bBAY\b")),
    ("NAVAID", re.compile(r"\b(VOR|DVOR|DME|ILS|LOC|LLZ|GS|NDB|VORTAC|TACAN|PAPI|RVR)\b")),
    ("LIGHTING", re.compile(r"\bLGT\b|\bLIGHT(S|ING)?\b")),
    ("AIRSPACE", re.compile(r"\b(FIR|AIRSPACE|CTA|CTR|TMA|AWY|UA ACT|UAV|UAS|DRONE|BALLOON)\b")),
    ("OBSTACLE", re.compile(r"\b(CRANE|OBSTACLE|MAST|ANTENNA|TOWER ERECTED)\b")),
    ("MIL", re.compile(r"\b(MIL|MILITARY|RMAF|EXER|EXERCISE)\b")),
    ("WIP", re.compile(r"\b(WIP|MAINT|CONSTRUCTION|REPLACEMENT|PAVEMENT|RESURFAC)\w*")),
]
RUNWAY_RE = re.compile(r"\bRWY\s*(\d{2}[LCR]?(?:\s*/\s*\d{2}[LCR]?)?)")
COORD_RE = re.compile(
    r"\b(\d{4,6}(?:\.\d+)?)([NS])\s*(\d{5,7}(?:\.\d+)?)([EW])\b", re.I
)


def log(msg):
    print(msg, file=sys.stderr)


def http_get(url, timeout=60):
    url = urllib.parse.quote(url, safe=":/?#[]@!$&'()*+,;=%")
    if urllib.parse.urlparse(url).scheme.lower() not in ("http", "https"):
        raise ValueError(f"Refusing to fetch non-http(s) URL: {url}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    # The scheme is restricted to http(s) above, so urlopen cannot open file: or custom schemes.
    with urllib.request.urlopen(req, timeout=timeout) as res:  # nosec B310
        return res.read()


def http_download(url, dest, refresh=False):
    dest = Path(dest)
    if dest.exists() and not refresh:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    log(f"  downloading {url}")
    dest.write_bytes(http_get(url))
    return dest


def discover_latest():
    """Return (summary_page_url, [pdf_urls], issue)."""
    log("Discovering the current eAIP issue...")
    try:
        history = http_get(HISTORY_URL).decode("utf-8", "replace")
    except Exception as e:
        raise SystemExit(f"Could not reach {HISTORY_URL} ({e}). Pass PDF files manually instead.")
    section = re.search(r"Currently Effective Issue(.*?)(?:Next Issues|Expired Issues)", history, re.S)
    issues = re.findall(
        r'href="(\d{4}-\d{2}-\d{2}(?:-AIRAC)?)/html/index-en-MS\.html"',
        section.group(1) if section else history,
    )
    if not issues:
        raise SystemExit("Could not find the current eAIP issue on " + HISTORY_URL)
    issue = issues[0]
    page_url = f"{EIP_BASE}{issue}/html/NOTAMs/WM-NOTAM-summary-en-MS.html"
    log(f"  current issue {issue}")
    log(f"  NOTAM summary page {page_url}")
    try:
        page = http_get(page_url).decode("utf-8", "replace")
    except Exception as e:
        raise SystemExit(f"Could not fetch {page_url} ({e}). Download the PDFs manually and pass them as arguments.")
    hrefs = re.findall(r'<a href="([^"]+\.pdf)"', page, re.I)
    pdfs = []
    for href in hrefs:
        url = urllib.parse.urljoin(page_url, href)
        if url not in pdfs:
            pdfs.append(url)
    if not pdfs:
        raise SystemExit("No PDF links found on " + page_url)
    return page_url, pdfs, issue


def pdf_text(path):
    reader = PdfReader(str(path))
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def clean_text(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    # page furniture repeated between NOTAM entries
    text = re.sub(r"\n\s*Page \d+ of \d+\s*\n", "\n", text)
    text = re.sub(r"\n\s*NOTAM SUMMARY \d+/\d+\s*\n", "\n", text, flags=re.I)
    text = text.replace("\ufffd", "-")
    # drop control characters, keep newlines and tabs
    return "".join(ch if (ch in "\n\t" or ord(ch) >= 32) else " " for ch in text)


def parse_notam_time(value):
    """YYMMDDHHMM (UTC) -> ISO string. Handles PERM/UFN and an EST suffix."""
    raw = (value or "").strip().upper()
    estimated = raw.endswith("EST")
    if estimated:
        raw = raw[:-3]
    if raw in ("PERM", "UFN", ""):
        return None, estimated
    m = re.match(r"^(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})$", raw)
    if not m:
        return None, estimated
    yy, mo, dd, hh, mi = map(int, m.groups())
    return f"20{yy:02d}-{mo:02d}-{dd:02d}T{hh:02d}:{mi:02d}:00Z", estimated


def split_fields(body):
    fields = {}
    # NOTAMR/NOTAMC carry the replaced/cancelled number before A)
    body = re.sub(r"^\s*[A-Z]\d{4}/\d{2}\s*", "", body)
    head = FIELD_HEAD_RE.match(body)
    if not head:
        return fields
    fields["A"], fields["B"], fields["C"] = head.group(1), head.group(2), head.group(3)
    rest = body[head.end():]

    m_e = re.search(r"(?:^|\n)\s*E\)\s*", rest)
    m_d = re.search(r"(?:^|\n)\s*D\)\s*", rest)
    if m_d and (not m_e or m_d.start() < m_e.start()):
        fields["D"] = rest[m_d.end(): m_e.start() if m_e else len(rest)]
    if m_e:
        tail = rest[m_e.end():]
        m_f = re.search(r"(?<![A-Z0-9])F\)\s*", tail)
        if m_f:
            fields["E"] = tail[: m_f.start()]
            tail = tail[m_f.end():]
            m_g = re.search(r"(?<![A-Z0-9])G\)\s*", tail)
            if m_g:
                fields["F"] = tail[: m_g.start()]
                fields["G"] = tail[m_g.end():]
            else:
                fields["F"] = tail
        else:
            fields["E"] = tail
    # the message's closing parenthesis belongs to the last field present
    for key in ("G", "F", "E"):
        if key in fields:
            fields[key] = re.sub(r"\)\s*$", "", fields[key]).strip()
            break
    return fields


def parse_coords(text):
    coords = []
    for m in COORD_RE.finditer(text):
        lat_raw, lat_hem, lon_raw, lon_hem = m.groups()

        def dms(raw, deg_digits):
            whole, _, frac = raw.partition(".")
            deg = int(whole[:deg_digits])
            if len(whole) == deg_digits + 2:  # DDMM / DDDMM
                return round(deg + int(whole[deg_digits:]) / 60, 5)
            minutes = int(whole[deg_digits:deg_digits + 2])
            seconds = float(whole[deg_digits + 2:] + ("." + frac if frac else ""))
            return round(deg + minutes / 60 + seconds / 3600, 5)

        lat = dms(lat_raw, 2)
        lon = dms(lon_raw, 3)
        if lat_hem == "S":
            lat = -lat
        if lon_hem == "W":
            lon = -lon
        coords.append({"lat": lat, "lon": lon})
    return coords


def derive_tags(text):
    return [name for name, rx in TAG_RULES if rx.search(text)]


# ---------------- schedule (D field) and affected elements ----------------
MONTH_NUM = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}
WEEKDAY_NUM = {"SUN": 0, "MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6}
DAY_WORD_RE = re.compile(r"\b(" + "|".join(list(MONTH_NUM) + list(WEEKDAY_NUM)) + r")\b")
TIME_RANGE_RE = re.compile(r"\b(\d{2})(\d{2})\s*-\s*(\d{2})(\d{2})\b")
TAXIWAY_RE = re.compile(r"\bTWY\s+([A-Z0-9]{1,3}(?:\s*(?:/|&|AND|,)\s*[A-Z0-9]{1,3})*)")
NAVAID_RE = re.compile(
    r"\b(DVOR|VOR|DME|ILS|LOC|LLZ|GS|GP|NDB|VORTAC|TACAN|PAPI|RVR|MLS)\b(?:\s+([A-Z0-9]{2,5}))?")
AIRSPACE_RE = re.compile(r"\b(WMFC|WBFC|WMD\d{1,3}[A-Z]?|CTA|CTR|TMA|AWY\s+[A-Z]\d{1,3}[A-Z]?)\b")


def _infer_year(month, day, base):
    try:
        d = date(base.year, month, day)
    except ValueError:
        return None
    if d < base - timedelta(days=180):
        try:
            d = date(base.year + 1, month, day)
        except ValueError:
            return None
    return d


def _parse_day_desc(desc, base):
    """Parse a D-field day descriptor into ([(from, to)], weekdays or None)."""
    d = desc.upper()
    dow = set()
    for a, b in re.findall(r"\b(SUN|MON|TUE|WED|THU|FRI|SAT)\s*-\s*(SUN|MON|TUE|WED|THU|FRI|SAT)\b", d):
        x, last = WEEKDAY_NUM[a], WEEKDAY_NUM[b]
        dow.add(x)
        while x != last:
            x = (x + 1) % 7
            dow.add(x)
    for w in re.findall(r"\b(SUN|MON|TUE|WED|THU|FRI|SAT)\b", d):
        dow.add(WEEKDAY_NUM[w])
    d = re.sub(r"\b(SUN|MON|TUE|WED|THU|FRI|SAT)\b", " ", d)

    tokens = re.findall(r"[A-Z]{3}|\d{1,2}|-|,", d)
    dates = []
    last_month = None
    pending_from = None
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in MONTH_NUM:
            last_month = MONTH_NUM[tok]
            i += 1
            continue
        if tok.isdigit():
            day = int(tok)
            if last_month is None and i + 1 < len(tokens) and tokens[i + 1] in MONTH_NUM:  # 6 NOV
                mon = MONTH_NUM[tokens[i + 1]]
                last_month = mon
                d1 = _infer_year(mon, day, base)
                if d1:
                    if pending_from:
                        dates.append((pending_from, d1))
                        pending_from = None
                    else:
                        dates.append((d1, d1))
                i += 2
                continue
            mon = last_month or base.month
            if i + 2 < len(tokens) and tokens[i + 1] == "-" and tokens[i + 2].isdigit():
                day2 = int(tokens[i + 2])
                d1, d2 = _infer_year(mon, day, base), _infer_year(mon, day2, base)
                if d1 and d2:
                    if d2 < d1:
                        d2 = date(d2.year + 1, d2.month, d2.day)
                    if pending_from:
                        dates.append((pending_from, d1))
                        pending_from = None
                    dates.append((d1, d2))
                i += 3
                continue
            d1 = _infer_year(mon, day, base)
            if d1:
                if pending_from:
                    dates.append((pending_from, d1))
                    pending_from = None
                else:
                    dates.append((d1, d1))
            i += 1
            continue
        if tok == "-" and dates and not pending_from:
            pending_from = dates[-1][0]
        i += 1
    return dates, (sorted(dow) if dow else None)


def parse_schedule(text, base_iso):
    """Return (segments, parsed). Segment = {from, to, dow, times[[start, end]]}."""
    if not text:
        return [], True
    t = text.upper()
    if re.search(r"\bH24\b", t):
        return [], True
    if re.search(r"\b(HJ|HN|SR|SS)\b", t):
        return [], False
    matches = list(TIME_RANGE_RE.finditer(t))
    if not matches:
        return [], False
    try:
        base = datetime.fromisoformat(base_iso.replace("Z", "+00:00")).date()
    except Exception:
        base = date.today()

    groups = []
    prev_end = 0
    for m in matches:
        between = t[prev_end:m.start()]
        new_group = (not groups) or bool(DAY_WORD_RE.search(between)) or bool(re.search(r"\d", between))
        times = [f"{int(m.group(1)):02d}:{int(m.group(2)):02d}",
                 f"{int(m.group(3)):02d}:{int(m.group(4)):02d}"]
        if new_group:
            groups.append({"desc": between, "times": [times]})
        else:
            groups[-1]["times"].append(times)
        prev_end = m.end()

    segments = []
    last_spec = None
    for g in groups:
        dates, dow = _parse_day_desc(g["desc"], base)
        if not dates and not dow and last_spec:
            dates, dow = last_spec
        elif dates or dow:
            last_spec = (dates, dow)
        if dates:
            for d1, d2 in dates:
                segments.append({"from": d1.isoformat(), "to": d2.isoformat(), "dow": dow, "times": g["times"]})
        else:
            segments.append({"from": None, "to": None, "dow": dow, "times": g["times"]})
    return segments, bool(segments)


def _clamp_segments(segments, start_iso, end_iso):
    """Drop windows that fall entirely outside the NOTAM validity (wrong year guesses)."""
    b = datetime.fromisoformat(start_iso.replace("Z", "+00:00")).date() if start_iso else None
    c = datetime.fromisoformat(end_iso.replace("Z", "+00:00")).date() if end_iso else None
    out = []
    for seg in segments:
        if seg.get("from") and seg.get("to"):
            d1, d2 = date.fromisoformat(seg["from"]), date.fromisoformat(seg["to"])
            if b and d2 < b - timedelta(days=1):
                continue
            if c and d1 > c + timedelta(days=1):
                continue
        out.append(seg)
    return out


def derive_affected(text):
    t = text.upper()
    taxiways = []
    for m in TAXIWAY_RE.finditer(t):
        for part in re.split(r"\s*(?:/|&|AND|,)\s*", m.group(1)):
            if part and part not in taxiways:
                taxiways.append(part)
    navaids = []
    for m in NAVAID_RE.finditer(t):
        label = m.group(1) + (" " + m.group(2) if m.group(2) else "")
        if label not in navaids:
            navaids.append(label)
    return {
        "runways": sorted(set(x.replace(" ", "") for x in RUNWAY_RE.findall(t))),
        "taxiways": taxiways,
        "navaids": navaids,
        "airspace": sorted(set(re.sub(r"\s+", " ", x) for x in AIRSPACE_RE.findall(t))),
    }


def is_foreign(location):
    # The WBFC summary also lists Brunei; Singapore is adjacent to WMFC.
    return location.startswith("WS") or location == "WBSB"


def parse_as_at(text):
    m = re.search(
        r"as at\s+(\d{4})\s*UTC\s+on\s+(\d{1,2})(?:st|nd|rd|th)?\s+([A-Z]{3})\s+(\d{4})",
        text, re.I,
    )
    if not m:
        return None
    hhmm, day, mon, year = m.group(1), int(m.group(2)), m.group(3).upper(), int(m.group(4))
    try:
        dt = datetime.strptime(f"{day:02d} {mon} {year} {hhmm}", "%d %b %Y %H%M")
    except ValueError:
        return None
    return dt.replace(tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")


def parse_text(text):
    text = clean_text(text)
    matches = list(ENTRY_RE.finditer(text))
    entries = []
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        fields = split_fields(text[m.end():end])
        if not fields:
            continue
        for key in fields:
            fields[key] = re.sub(r"\s+", " ", fields[key]).strip()

        start, _ = parse_notam_time(fields.get("B"))
        stop, estimated = parse_notam_time(fields.get("C"))
        text_e = fields.get("E", "")
        affected = derive_affected(text_e)
        raw_segments, schedule_parsed = parse_schedule(fields.get("D", ""), start)
        segments = _clamp_segments(raw_segments, start, stop)
        entries.append({
            "id": m.group(1),
            "series": m.group(1)[0],
            "type": "NOTAM" + m.group(2),
            "location": fields.get("A", ""),
            "start": start,
            "end": stop,
            "endEstimated": estimated,
            "permanent": fields.get("C", "").upper().startswith("PERM"),
            "schedule": fields.get("D", ""),
            "scheduleParsed": schedule_parsed,
            "scheduleWindowed": bool(raw_segments),
            "segments": segments,
            "text": text_e,
            "lower": fields.get("F", ""),
            "upper": fields.get("G", ""),
            "tags": derive_tags(text_e),
            "affected": affected,
            "coords": parse_coords(text_e),
        })
    return entries


def build_summary(pdfs, page_url=None, issue=None):
    all_entries = []
    as_at = None
    for pdf in pdfs:
        log(f"Parsing {pdf}")
        text = pdf_text(pdf)
        if as_at is None:
            as_at = parse_as_at(text)
        entries = parse_text(text)
        log(f"  {len(entries)} NOTAMs")
        all_entries.extend(entries)

    # de-duplicate (same NOTAM can appear in a combined and a series PDF)
    by_id = {}
    for entry in all_entries:
        prev = by_id.get(entry["id"])
        if not prev or (len(entry["text"]) > len(prev["text"])):
            by_id[entry["id"]] = entry
    entries = sorted(by_id.values(), key=lambda e: (e["series"], e["location"], e["id"]))

    warnings = []
    if entries:
        bad = sum(1 for e in entries if not e["location"] or not e["start"])
        if bad / len(entries) > 0.05:
            msg = (f"{bad}/{len(entries)} NOTAMs are missing a location or start time - "
                   "the CAAM PDF layout may have changed.")
            log("WARNING: " + msg)
            warnings.append(msg)
    if not as_at:
        warnings.append("Could not read the 'as at' date from the PDF header.")

    locations = {}
    for entry in entries:
        loc = entry["location"] or "UNKNOWN"
        group = locations.setdefault(loc, {"icao": loc, "count": 0, "closure": 0,
                                           "foreign": is_foreign(loc), "ids": []})
        group["count"] += 1
        group["closure"] += 1 if "CLOSURE" in entry["tags"] else 0
        group["ids"].append(entry["id"])

    return {
        "schema": 1,
        "generated": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "issue": issue,
        "asAt": as_at,
        "source": {
            "authority": "Civil Aviation Authority of Malaysia (CAAM) - Aeronautical Information Services",
            "page": page_url,
            "pdfs": [str(p if isinstance(p, str) else Path(p).name) for p in pdfs],
        },
        "counts": {
            "total": len(entries),
            "series": dict(Counter(e["series"] for e in entries)),
            "closures": sum(1 for e in entries if "CLOSURE" in e["tags"]),
            "locations": len(locations),
            "malaysia": sum(1 for e in entries if not is_foreign(e["location"])),
        },
        "warnings": warnings,
        "locations": dict(sorted(locations.items())),
        "notams": entries,
    }


DELTA_FIELDS = ("location", "start", "end", "endEstimated", "permanent", "schedule",
                "text", "lower", "upper", "tags")


def compute_delta(old, new):
    """Ids added, removed or changed between two summaries, or None without an old one."""
    if not old or not isinstance(old.get("notams"), list):
        return None

    def key(n):
        return tuple(json.dumps(n.get(f), sort_keys=True) for f in DELTA_FIELDS)

    old_by_id = {n["id"]: n for n in old["notams"] if n.get("id")}
    new_by_id = {n["id"]: n for n in new.get("notams", []) if n.get("id")}
    return {
        "fromIssue": old.get("issue"),
        "fromGenerated": old.get("generated"),
        "added": sorted(set(new_by_id) - set(old_by_id)),
        "removed": sorted(set(old_by_id) - set(new_by_id)),
        "changed": sorted(i for i in set(old_by_id) & set(new_by_id)
                          if key(old_by_id[i]) != key(new_by_id[i])),
    }


def write_outputs(summary, out_js, out_json):
    out_js = Path(out_js)
    out_json = Path(out_json)
    payload = json.dumps(summary, ensure_ascii=False, separators=(",", ":"))
    out_js.write_text(
        "/* Malaysia Monthly NOTAM Summary - generated by parse_notam_summary.py */\n"
        "window.NOTAM_SUMMARY = " + payload + ";\n",
        encoding="utf-8",
    )
    out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"Wrote {out_js} ({out_js.stat().st_size // 1024} KB) and {out_json}")


def inject_html(html_path, summary):
    """Embed the data in the board so it also works when opened from disk (file://)."""
    path = Path(html_path)
    if not path.exists():
        log(f"Skipping inline data: {path} not found")
        return
    with open(path, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    start, end = "<!-- NOTAM_DATA_START -->", "<!-- NOTAM_DATA_END -->"
    if start not in text or end not in text:
        log(f"Skipping inline data: markers not found in {path}")
        return
    payload = json.dumps(summary, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    block = (start + "\n" + '<script id="notamData" type="application/json">' +
             payload + "</script>\n" + end)
    text = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, text, flags=re.S)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    log(f"Inlined NOTAM data into {path}")


def clear_inline_html(html_path):
    """Blank the inline data so the board falls back to notams-my.js."""
    path = Path(html_path)
    if not path.exists():
        return
    with open(path, "r", encoding="utf-8", newline="") as fh:
        text = fh.read()
    start, end = "<!-- NOTAM_DATA_START -->", "<!-- NOTAM_DATA_END -->"
    if start not in text or end not in text:
        return
    block = start + "\n" + '<script id="notamData" type="application/json">{}</script>\n' + end
    text = re.sub(re.escape(start) + r".*?" + re.escape(end), lambda _: block, text, flags=re.S)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        fh.write(text)
    log(f"Cleared inline NOTAM data in {path}")


def main():
    ap = argparse.ArgumentParser(description="Parse Malaysia's Monthly NOTAM Summary PDFs.")
    ap.add_argument("pdfs", nargs="*", help="NOTAM summary PDF files (A/C/D/F or a combined summary)")
    ap.add_argument("--latest", action="store_true", help="discover and download the latest summary from aip.caam.gov.my")
    ap.add_argument("--refresh", action="store_true", help="re-download PDFs even if cached")
    ap.add_argument("--cache", default="notam_summary_cache", help="directory for downloaded PDFs")
    ap.add_argument("-o", "--out-js", default="notams-my.js", help="output JS data file")
    ap.add_argument("--json", default="notams-my.json", help="output JSON data file")
    ap.add_argument("--html", default=None, help="HTML board to inline the data into (default: malaysia-metar-board.html if present)")
    ap.add_argument("--no-inline", action="store_true", help="do not inline data; clears any existing inline copy so the board falls back to notams-my.js")
    ap.add_argument("--if-changed", action="store_true", help="only write outputs when the NOTAM content changed (for scheduled runs)")
    args = ap.parse_args()

    page_url = None
    issue = None
    source_urls = []
    pdfs = list(args.pdfs)
    if args.latest:
        page_url, source_urls, issue = discover_latest()
        cache = Path(args.cache)
        for url in source_urls:
            plain_name = urllib.parse.unquote(Path(urllib.parse.urlparse(url).path).name)
            stem, suffix = Path(plain_name).stem, Path(plain_name).suffix
            name = f"{stem}-{hashlib.sha1(url.encode('utf-8'), usedforsecurity=False).hexdigest()[:8]}{suffix}"
            plain, hashed = cache / plain_name, cache / name
            if plain.exists() and not hashed.exists():
                hashed.parent.mkdir(parents=True, exist_ok=True)
                plain.rename(hashed)
            pdfs.append(str(http_download(url, hashed, refresh=args.refresh)))
    if not pdfs:
        ap.print_help()
        sys.exit(1)

    summary = build_summary(pdfs, page_url=page_url, issue=issue)
    if source_urls:
        summary["source"]["pdfs"] = source_urls
    old = None
    if Path(args.json).exists():
        try:
            old = json.loads(Path(args.json).read_text(encoding="utf-8"))
        except Exception:
            old = None
    delta = compute_delta(old, summary)
    if delta is not None:
        summary["delta"] = delta
    if args.if_changed and old:
        def fingerprint(s):
            return (s.get("issue"), s.get("asAt"), (s.get("source") or {}).get("page"),
                    [(n.get("id"), n.get("start"), n.get("end"), n.get("endEstimated"),
                      n.get("permanent"), n.get("text"), n.get("schedule"))
                     for n in s.get("notams", [])])

        if fingerprint(old) == fingerprint(summary):
            log("No change in the published NOTAMs; outputs left untouched.")
            return
    write_outputs(summary, args.out_js, args.json)
    html = args.html
    if html is None and Path("malaysia-metar-board.html").exists():
        html = "malaysia-metar-board.html"
    if args.no_inline:
        if html:
            clear_inline_html(html)
    elif html:
        inject_html(html, summary)
    print(f"Parsed {summary['counts']['total']} NOTAMs "
          f"({summary['counts']['closures']} closure-related) "
          f"for {summary['counts']['locations']} locations, as at {summary['asAt'] or 'unknown'}.")


if __name__ == "__main__":
    main()
