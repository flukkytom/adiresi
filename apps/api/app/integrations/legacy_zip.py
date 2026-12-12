"""Legacy 6-digit postal code bridge.

The old NIPOST system codes a post-office catchment (region digit + dispatch
district + delivery office), not a building. The index is built from
data/legacy_zips.csv — a ~3,700-code community compilation of the NIPOST
directory (state, LGA, district/ward, locality, coordinates) — plus a curated
seed of well-known GPO codes the directory never printed (e.g. 100001 Ikeja).
Used to (a) answer "which legacy zip covers this place", (b) sanity-check a
zip a customer typed against where they actually are and (c) explain what an
old code meant.
"""

import csv
import re
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path

CLAIMED_ZIP_RE = re.compile(r"\b(\d{6})\b")
_NON_WORD = re.compile(r"[^a-z0-9 ]+")
_DATA = Path(__file__).resolve().parent.parent / "data"
_SOURCES = ("legacy_zips.csv", "legacy_zips_lagos.csv")  # +Lagos area table from zipcode.com.ng


@dataclass(frozen=True)
class LegacyZip:
    code: str
    locality: str
    lga: str
    state: str
    facility: str
    keywords: tuple[str, ...]
    towns: int = 1
    areas: tuple[str, ...] = ()
    lat: float | None = None
    lng: float | None = None


def _z(code: str, locality: str, lga: str, state: str, facility: str,
       *extra_keywords: str) -> LegacyZip:
    kws = {locality.lower(), lga.lower(), *(k.lower() for k in extra_keywords)}
    return LegacyZip(code, locality, lga, state, facility, tuple(kws))


# Seed index — verified state GPO codes plus major Lagos localities the
# directory itself never printed as six-digit codes (they are head-office
# numbers people actually quote). These names win keyword collisions.
SEED_ZIPS: list[LegacyZip] = [
    # Lagos — highest-traffic localities
    _z("100001", "Ikeja", "Ikeja", "Lagos", "Ikeja HO", "alausa"),
    _z("101241", "Victoria Island", "Eti-Osa", "Lagos", "Victoria Island", "vi"),
    _z("101233", "Ikoyi", "Eti-Osa", "Lagos", "Ikoyi"),
    _z("105102", "Lekki Phase 1", "Eti-Osa", "Lagos", "Lekki", "lekki", "lekki phase one"),
    _z("101212", "Yaba", "Lagos Mainland", "Lagos", "Yaba", "sabo yaba"),
    _z("101283", "Surulere", "Surulere", "Lagos", "Surulere"),
    _z("100221", "Lagos Island", "Lagos Island", "Lagos", "Marina", "marina", "lagos island"),
    _z("101001", "Apapa", "Apapa", "Lagos", "Apapa"),
    _z("104101", "Ikorodu", "Ikorodu", "Lagos", "Ikorodu"),
    _z("101245", "Ajah", "Eti-Osa", "Lagos", "Ajah"),
    _z("110105", "Festac Town", "Amuwo-Odofin", "Lagos", "Festac", "festac", "amuwo"),
    # FCT
    _z("900001", "Garki", "AMAC", "FCT", "Garki HO", "abuja", "amac", "wuse", "maitama"),
    # State capitals / GPOs
    _z("440001", "Umuahia", "Isiala Ngwa South", "Abia", "GPO"),
    _z("640001", "Yola", "Yola North", "Adamawa", "GPO"),
    _z("520001", "Uyo", "Uyo", "Akwa Ibom", "GPO"),
    _z("420001", "Awka", "Awka South", "Anambra", "Awka"),
    _z("740001", "Bauchi", "Bauchi", "Bauchi", "Wunti"),
    _z("561001", "Yenagoa", "Brass", "Bayelsa", "Brass", "yenagoa"),
    _z("970001", "Makurdi", "Makurdi", "Benue", "Makurdi"),
    _z("600001", "Maiduguri", "Maiduguri", "Borno", "GPO"),
    _z("540001", "Calabar", "Calabar Municipal", "Cross River", "Calabar"),
    _z("320001", "Asaba", "Oshimili South", "Delta", "Asaba"),
    _z("300001", "Benin City", "Oredo", "Edo", "GPO", "benin"),
    _z("360001", "Ado Ekiti", "Ado Ekiti", "Ekiti", "Ado Ekiti"),
    _z("400001", "Enugu", "Enugu North", "Enugu", "Asata"),
    _z("760001", "Gombe", "Gombe", "Gombe", "Gombe"),
    _z("460001", "Owerri", "Owerri Municipal", "Imo", "New Owerri"),
    _z("720001", "Dutse", "Dutse", "Jigawa", "GPO"),
    _z("800001", "Kaduna", "Kaduna North", "Kaduna", "GPO"),
    _z("700001", "Kano", "Nasarawa", "Kano", "GPO"),
    _z("820001", "Katsina", "Katsina", "Katsina", "Daura"),
    _z("810001", "Birnin Kebbi", "Birnin Kebbi", "Kebbi", "GPO"),
    _z("260001", "Lokoja", "Lokoja", "Kogi", "GPO"),
    _z("240001", "Ilorin", "Ilorin West", "Kwara", "GPO"),
    _z("950001", "Lafia", "Lafia", "Nasarawa", "GPO"),
    _z("920001", "Minna", "Chanchaga", "Niger", "GPO"),
    _z("110001", "Abeokuta", "Abeokuta South", "Ogun", "GPO"),
    _z("340001", "Akure", "Akure South", "Ondo", "GPO"),
    _z("230001", "Osogbo", "Osogbo", "Osun", "GPO"),
    _z("200001", "Ibadan", "Ibadan North", "Oyo", "GPO"),
    _z("930001", "Jos", "Jos North", "Plateau", "GPO"),
    _z("500001", "Port Harcourt", "Port Harcourt", "Rivers", "GPO", "portharcourt", "ph"),
    _z("840001", "Sokoto", "Sokoto South", "Sokoto", "GPO"),
    _z("660001", "Jalingo", "Jalingo", "Taraba", "GPO"),
    _z("620001", "Damaturu", "Damaturu", "Yobe", "GPO"),
    _z("860001", "Gusau", "Gusau", "Zamfara", "GPO"),
]


def _norm(s: str | None) -> str:
    return _NON_WORD.sub(" ", (s or "").lower()).strip()


def _mode(values: list[str]) -> str:
    c = Counter(v.strip() for v in values if v.strip())
    return c.most_common(1)[0][0] if c else ""


def _load_csv() -> dict[str, LegacyZip]:
    by_code: dict[str, list[dict[str, str]]] = {}
    for name in _SOURCES:
        with (_DATA / name).open(newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                code = (r.get("Postal Code") or "").strip()
                if not re.fullmatch(r"\d{6}", code):
                    continue
                by_code.setdefault(code, []).append(r)

    out: dict[str, LegacyZip] = {}
    for code, rows in by_code.items():
        state = _mode([r["State"] for r in rows])
        if state == "Abuja":
            state = "FCT"
        lga = _mode([r["LGA"] for r in rows])
        districts = sorted(
            {r["District/Ward"].strip() for r in rows if r["District/Ward"].strip()}
        )
        localities = sorted(
            {r["Locality"].strip() for r in rows if r["Locality"].strip()}
        )
        suburbs = sorted({r["Suburb"].strip() for r in rows if r["Suburb"].strip()})
        lats = [float(r["Latitude"]) for r in rows if r["Latitude"].strip()]
        lngs = [float(r["Longitude"]) for r in rows if r["Longitude"].strip()]
        label = districts[0] if districts else (localities[0] if localities else lga)
        kws = {
            _norm(v)
            for r in rows
            for v in (r["Locality"], r["Suburb"], r["District/Ward"])
        }
        kws.add(_norm(lga))
        kws.discard("")
        out[code] = LegacyZip(
            code=code,
            locality=label,
            lga=lga,
            state=state,
            facility=", ".join(districts[:3]) if districts else label,
            keywords=tuple(kws),
            towns=len(localities) + len(suburbs),
            areas=tuple(districts[:8] if districts else localities[:8]),
            lat=sum(lats) / len(lats) if lats else None,
            lng=sum(lngs) / len(lngs) if lngs else None,
        )
    return out


_BY_CODE: dict[str, LegacyZip] = _load_csv()

# Merge the curated seed: seed naming wins, CSV coverage stats are kept.
for _seed in SEED_ZIPS:
    _cur = _BY_CODE.get(_seed.code)
    if _cur is None:
        _BY_CODE[_seed.code] = _seed
    else:
        _BY_CODE[_seed.code] = replace(
            _cur,
            locality=_seed.locality,
            lga=_seed.lga or _cur.lga,
            state=_seed.state or _cur.state,
            facility=_seed.facility,
            keywords=tuple({*(_cur.keywords), *(_seed.keywords)}),
        )

# Keyword → codes index (a name like "Akoka" exists in more than one state).
# Seed entries index first so famous names bind to the code people mean.
_KW_INDEX: dict[str, list[str]] = {}
for _z_e in SEED_ZIPS:
    for _kw in _z_e.keywords:
        _KW_INDEX.setdefault(_kw, []).append(_z_e.code)
for _z_e in _BY_CODE.values():
    for _kw in _z_e.keywords:
        _KW_INDEX.setdefault(_kw, []).append(_z_e.code)


def lookup_by_zip(code: str) -> LegacyZip | None:
    return _BY_CODE.get(code.strip())


def extract_claimed_zip(text: str) -> str | None:
    m = CLAIMED_ZIP_RE.search(text)
    return m.group(1) if m else None


def match_locality(text: str | None) -> LegacyZip | None:
    """Best-match a geocoded label/description to a legacy zip by keyword.
    Longest matched keyword wins; ties prefer the candidate whose state or
    LGA is also mentioned in the text."""
    toks = _norm(text).split()
    if not toks:
        return None
    low = " ".join(toks)
    hits: dict[str, int] = {}  # code -> longest matched keyword
    for n in range(min(4, len(toks)), 0, -1):
        for i in range(len(toks) - n + 1):
            kw = " ".join(toks[i : i + n])
            for code in _KW_INDEX.get(kw, ()):
                if hits.get(code, 0) < len(kw):
                    hits[code] = len(kw)
    if not hits:
        return None
    best_len = max(hits.values())
    cands = [c for c, kw_len in hits.items() if kw_len == best_len]
    for c in cands:
        z = _BY_CODE[c]
        if _norm(z.state) in low or _norm(z.lga) in low:
            return z
    return _BY_CODE[cands[0]]
