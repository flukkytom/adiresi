import math
import re


def normalize_handle(raw: str) -> str:
    h = raw.strip().lower()
    # Phone-ish handles collapse to canonical "234…" digits — "0803 123 4567",
    # "+234 803 123 4567" and "2348031234567" are the same subscriber.
    if re.fullmatch(r"[+\d][\d\s\-().]+", h):
        h = re.sub(r"\D", "", h)
        if h.startswith("0"):
            h = "234" + h[1:]
    return h


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))
