"""Input parsing: free text, landmarks, Pidgin → a structured query
Google Maps can geocode. Falls back to a light heuristic without a key."""

from pydantic import BaseModel, field_validator

from app.config import Settings

PARSE_PROMPT = """You are parsing Nigerian address descriptions into a Google Maps search query.
The input may include landmarks, Pidgin, directions ("opposite Mobil, after the second gate"),
or partial postcodes. Extract a single best search query plus structured hints.

Return JSON only:
{"query": "<best geocodable search string>", "street": "<street or null>",
"locality": "<area/neighbourhood or null>", "lga": "<LGA or null>",
"state": "<state name or null>",
"landmarks": [{"name": "<place name>", "type": "<category>",
"relation": "<how the address relates>"}]}

Landmark types: fuel_station, market, church, mosque, school, hospital, bank,
junction, bus_stop, estate_gate, eatery, hotel, landmark, other.
Relations: opposite, beside, behind, after, before, inside, near, off, at.
Omit landmarks that are just street names. Empty array if none.

Rules: always append ", Lagos, Nigeria" or the detected state to query if a city/state is
known or strongly implied; otherwise append ", Nigeria". Never invent street numbers."""


class Landmark(BaseModel):
    name: str
    type: str | None = None
    relation: str | None = None


class ParsedAddress(BaseModel):
    query: str
    street: str | None = None
    locality: str | None = None
    lga: str | None = None
    state: str | None = None
    landmarks: list[Landmark] = []

    @field_validator("landmarks", mode="before")
    @classmethod
    def _coerce(cls, v):
        # tolerate older-style ["Mobil"] string lists in model output
        if isinstance(v, list):
            return [{"name": lm} if isinstance(lm, str) else lm for lm in v]
        return v


LAGOS_HINTS = {
    "lekki",
    "ikeja",
    "yaba",
    "ikoyi",
    "surulere",
    "ajah",
    "apapa",
    "oshodi",
    "festac",
    "maryland",
    "magodo",
    "ojota",
    "ikorodu",
    "badagry",
    "epe",
    "victoria island",
    "lagos island",
    "gbagada",
    "ojuelegba",
    "mushin",
}


def _heuristic(text: str) -> ParsedAddress:
    query = text.strip()
    lowered = query.lower()
    if "nigeria" in lowered:
        return ParsedAddress(query=query)
    implies_lagos = "lagos" in lowered or any(h in lowered for h in LAGOS_HINTS)
    query += ", Lagos, Nigeria" if implies_lagos else ", Nigeria"
    return ParsedAddress(query=query)


async def parse_address(text: str, settings: Settings) -> ParsedAddress:
    if not settings.anthropic_api_key:
        return _heuristic(text)
    import anthropic

    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)
    try:
        msg = await client.messages.create(
            model=settings.anthropic_model,
            max_tokens=400,
            system=PARSE_PROMPT,
            messages=[{"role": "user", "content": text}],
        )
        raw = "".join(b.text for b in msg.content if b.type == "text")
        return ParsedAddress.model_validate_json(raw)
    except Exception:  # noqa: BLE001 — any LLM/parse failure falls back to the heuristic
        return _heuristic(text)
