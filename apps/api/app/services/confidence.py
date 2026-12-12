"""Composite confidence scoring.

Inputs: how we got the coordinate (match method), how far the snapped building
is from it (NIPOST distance), and NIPOST's own distance-graded confidence.
Auto-accept = NIPOST grade at/above the configured minimum AND composite score
at/above the configured floor; anything short asks for a pin confirm.
"""

METHOD_BASE = {
    "pin_confirm": 0.97,  # user dropped and confirmed a pin on their building
    "pin": 0.90,
    "place": 0.85,        # maps link or picked place
    "text_geocode": 0.60,
    "unknown": 0.30,
}

NIPOST_GRADE = {"high": 1.0, "medium": 0.8, "low": 0.55}
GRADE_ORDER = {"low": 0, "medium": 1, "high": 2}

PIN_REQUIRED = 0.50


def auto_accept(
    nipost_confidence: str | None,
    conf: float,
    min_grade: str = "medium",
    floor: float = 0.35,
) -> bool:
    """True when the snap is trustworthy enough to return `resolved` without a
    human pin confirm. Both knobs come from settings (AUTO_ACCEPT_GRADE /
    AUTO_ACCEPT_CONFIDENCE) so the policy tightens as data quality improves."""
    grade_ok = GRADE_ORDER.get(nipost_confidence or "", -1) >= GRADE_ORDER.get(
        min_grade, 1
    )
    return grade_ok and conf >= floor


def score(
    match_method: str,
    distance_m: float | None,
    nipost_confidence: str | None,
    candidate_margin_m: float | None = None,
) -> float:
    base = METHOD_BASE.get(match_method, METHOD_BASE["unknown"])
    grade = NIPOST_GRADE.get(nipost_confidence or "", 0.5)

    distance_factor = 1.0
    if distance_m is not None:
        # 0m → 1.0, decays to ~0.3 at 250m
        distance_factor = max(0.3, 1.0 - (distance_m / 350))

    ambiguity_penalty = 0.0
    if candidate_margin_m is not None and candidate_margin_m < 15:
        ambiguity_penalty = 0.1  # two buildings nearly equidistant — user should confirm

    return round(min(1.0, max(0.0, base * grade * distance_factor - ambiguity_penalty)), 3)
