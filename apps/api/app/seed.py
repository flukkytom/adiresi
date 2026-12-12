"""Create a demo org + API key. Run: `uv run python -m app.seed`"""

import asyncio

from app.db import SessionLocal, create_all
from app.deps import generate_key, hash_key
from app.models import ApiKey, Org


async def main() -> None:
    await create_all()
    raw = generate_key()
    async with SessionLocal() as db:
        org = Org(name="Demo Org", is_admin=True)
        db.add(org)
        await db.flush()
        db.add(ApiKey(org_id=org.id, label="dev", prefix=raw[:16], key_hash=hash_key(raw)))
        await db.commit()
    print(f"org: {org.name} ({org.id})")
    print(f"API key (shown once): {raw}")
    print('Use it as: X-API-Key header')


if __name__ == "__main__":
    asyncio.run(main())
