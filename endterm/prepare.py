"""Cleaning from the midterm notebook, packaged as one function for the end-term work.

Every step is the same as in ../notebook.ipynb (sections 2 and 3); only the printing is gone.
`load_clean()` returns one row per report (141,247 rows) with the parsed and flagged columns.
"""
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "data" / "nuforc_reports.json"

UNIT_SECONDS = {
    "s": 1, "sec": 1, "secs": 1, "second": 1, "seconds": 1, "seg": 1, "segundos": 1,
    "m": 60, "min": 60, "mins": 60, "minute": 60, "minutes": 60, "minuets": 60, "minuts": 60, "minits": 60, "mns": 60,
    "h": 3600, "hr": 3600, "hrs": 3600, "hour": 3600, "hours": 3600, "hora": 3600, "horas": 3600,
    "day": 86400, "days": 86400,
}
WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
    "thirty": 30, "forty": 40, "fourty": 40, "forty-five": 45, "fifty": 50, "sixty": 60, "ninety": 90,
    "couple": 2, "a couple": 2,
}
_NUM = r"\d+(?:\.\d+)?(?:\s*1/2)?|\d+/\d+|" + "|".join(sorted(map(re.escape, WORD_NUMBERS), key=len, reverse=True))
_UNIT = "|".join(sorted(map(re.escape, UNIT_SECONDS), key=len, reverse=True))
_PAIR = re.compile(rf"(?<![a-z])(?P<a>{_NUM})(?:\s*(?:-|to|or)\s*(?P<b>{_NUM}))?\s*(?:\+\s*)?(?P<u>{_UNIT})\.?(?![a-z])")

COUNTRY_ALIASES = {
    "USA": {"usa", "us", "u.s.a", "u.s", "united states", "united states of america", "untied states of america",
            "usausa", "usav", "america"},
    "Canada": {"canada"},
    "United Kingdom": {"united kingdom", "uk", "u.k", "uk/england", "england", "scotland", "wales", "north wales",
                       "uk/wales", "great britain", "britain", "northern ireland"},
    "Australia": {"australia", "western australia"},
}
US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
                "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())


def _to_number(tok):
    tok = tok.strip()
    if tok in WORD_NUMBERS:
        return WORD_NUMBERS[tok]
    if m := re.fullmatch(r"(\d+)\s*1/2", tok):
        return int(m.group(1)) + 0.5
    if re.fullmatch(r"\d+/\d+", tok):
        n, d = map(int, tok.split("/"))
        return n / d if d else np.nan
    return float(tok)


def parse_duration(text):
    if not isinstance(text, str):
        return np.nan
    t = text.lower().replace("�", " 1/2")
    t = re.sub(r"(\d+):(\d{2})\s*(?=[a-z])", lambda m: f"{int(m.group(1)) + int(m.group(2)) / 60:g} ", t)
    t = re.sub(r"(\d)\s*(?=[a-z])", r"\1 ", t)
    t = re.sub(r"(?<=[a-z])(?=\d)", " ", t)
    t = re.sub(r"\b(one|two|three|four|five|ten|twenty|thirty)(?=(sec|min|hour|hr))", r"\1 ", t)
    t = re.sub(r"\bhalf\s+(?:an|a)\s+hour\b|\bhalf\s*hour\b", "0.5 hour", t)
    pairs = list(_PAIR.finditer(t))
    if not pairs:
        return np.nan
    values = []
    for m in pairs:
        a = _to_number(m.group("a"))
        b = _to_number(m.group("b")) if m.group("b") else a
        values.append((a + b) / 2 * UNIT_SECONDS[m.group("u")])
    if len(values) == 1:
        return values[0]
    if re.search(r"-|\bto\b|\bor\b", t[pairs[0].end():pairs[1].start()]):
        return (values[0] + values[1]) / 2
    return sum(values)


def load_clean(path=DATA_PATH):
    raw = pd.read_json(path, lines=True, dtype=False)
    clean = raw.copy()

    # null-like and blank strings -> missing
    null_like = clean.apply(lambda s: s.str.strip().str.lower().isin({"null", "none", "nan", "n/a"}))
    blank_str = clean.apply(lambda s: s.str.strip().eq(""))
    clean = clean.mask(null_like | blank_str)

    # re-posted submissions
    clean = clean[~clean["stats"].duplicated(keep="first")].reset_index(drop=True)

    # dates
    st = clean["stats"]
    occ_date = pd.to_datetime(st.str.extract(r"Occurred\s*:\s*(\d{1,2}/\d{1,2}/\d{4})")[0], format="%m/%d/%Y", errors="coerce")
    occ_time = st.str.extract(r"Occurred\s*:\s*\d{1,2}/\d{1,2}/\d{4}\s+(\d{1,2}:\d{2})")[0]
    dt_parts = clean["date_time"].str.extract(r"^(\d{1,2}/\d{1,2}/\d{2})(?:\s+(\d{1,2}:\d{2}))?$")
    fb_date = pd.to_datetime(dt_parts[0], format="%m/%d/%y", errors="coerce")
    fb_date = fb_date.mask(fb_date.dt.year > 2022, fb_date - pd.DateOffset(years=100))
    use_fb = occ_date.isna() & fb_date.notna()
    occ_date = occ_date.where(~use_fb, fb_date)
    occ_time = occ_time.where(~use_fb, dt_parts[1])

    hh = pd.to_numeric(occ_time.str.split(":").str[0], errors="coerce")
    mm = pd.to_numeric(occ_time.str.split(":").str[1], errors="coerce")
    rollover = hh.eq(24)
    occ_date = occ_date + pd.to_timedelta(rollover.astype(int), unit="D")
    hh = hh.mask(rollover, 0)
    hh = hh.where(hh.between(0, 23) & mm.between(0, 59))

    entered = st.str.extract(r"Entered as\s*:\s*([^)]*)\)")[0].str.strip()
    precise_entry = entered.str.match(r"^(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{6}(\d{2})?)(\s|$)", na=False)
    rep_dt = pd.to_datetime(st.str.extract(r"Reported\s*:\s*(\d{1,2}/\d{1,2}/\d{4})")[0], format="%m/%d/%Y", errors="coerce")
    posted_dt = pd.to_datetime(st.str.extract(r"Posted\s*:\s*(\d{1,2}/\d{1,2}/\d{4})")[0], format="%m/%d/%Y", errors="coerce")

    clean["occurred_date"] = occ_date
    clean["year_implausible"] = occ_date.dt.year < 1900
    clean["date_ok"] = occ_date.notna() & ~clean["year_implausible"]
    clean["date_precise"] = clean["date_ok"] & (precise_entry | use_fb)
    clean["year"] = occ_date.dt.year.astype("Int64")
    clean["month"] = occ_date.dt.month.astype("Int64")
    clean["day"] = occ_date.dt.day.astype("Int64")
    clean["weekday"] = occ_date.dt.dayofweek.astype("Int64")
    clean["is_weekend"] = clean["weekday"].isin([5, 6]).where(occ_date.notna())
    clean["hour"] = hh.astype("Int64")
    clean["time_ok"] = clean["date_ok"] & clean["hour"].notna()
    clean["reported_date"] = rep_dt
    clean["posted_date"] = posted_dt
    clean["lag_reported_days"] = (rep_dt - occ_date).dt.days.astype("Int64")
    clean["lag_posted_days"] = (posted_dt - occ_date).dt.days.astype("Int64")
    clean["lag_error"] = clean["lag_reported_days"] < -1

    # duration
    clean["duration_seconds"] = clean["duration"].map(parse_duration)
    clean["duration_seconds"] = clean["duration_seconds"].where(clean["duration_seconds"] > 0)
    clean["duration_ok"] = clean["duration_seconds"].notna()

    # shape
    clean["shape_missing"] = clean["shape"].isna()
    clean["shape_clean"] = clean["shape"].str.strip().str.lower().fillna("unknown")
    counts = clean["shape_clean"].value_counts()
    rare = counts[counts < 1000].index
    clean["shape_group"] = clean["shape_clean"].mask(clean["shape_clean"].isin(rare), "other")

    # country and state
    alias_to_group = {a: g for g, aliases in COUNTRY_ALIASES.items() for a in aliases}
    key = clean["country"].str.strip().str.lower().str.replace(r"\s+", " ", regex=True).str.rstrip(".")
    clean["country_group"] = key.map(alias_to_group).fillna("other").mask(clean["country"].isna(), "unknown")
    code = clean["state"].str.strip().str.upper()
    clean["us_state"] = code.where(code.isin(US_STATES) & clean["country_group"].eq("USA"))

    # junk and hoax flags
    text = clean["text"].fillna("")
    clean["is_madar"] = text.str.contains(r"MADAR\s+Node", case=False)
    clean["text_empty"] = clean["text"].isna()
    clean["nuforc_hoax"] = (clean["summary"].fillna("") + " " + text).str.contains(r"\(\(\s*HOAX", case=False)
    clean["is_junk"] = clean["is_madar"] | clean["text_empty"]
    return clean
