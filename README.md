# Adiresi

Adiresi turns the way Nigerians describe where they live ("opposite Mobil, after
the second gate, Lekki") into the official NIPOST building postcode, with
coordinates and a confidence score.

> **Status:** the hosted service at adiresi.com.ng is offline. This repository is
> the complete source code. It is free to run, fork and build on under the MIT
> license.

## The problem

Most Nigerian buildings have no street number. NIPOST has given every building a
digital postcode such as `LA 11 W06 TC 10`, but few people know theirs, and the
official lookup does not accept the way people describe a location: landmarks,
Pidgin, dropped pins, Google Maps links.

Adiresi sits in between. It takes that everyday input and returns the official
code. When a building has no code yet, it says so and keeps checking.

## What is in the box

- **Address resolution.** Free text, a Maps link, a Google place ID or a map pin
  goes in. A postcode, coordinates and a confidence score come out.
- **Address suggestions.** Typeahead results for a search box.
- **Embeddable widget.** One script tag adds search, pin confirmation and the
  postcode result to any web page.
- **Capture links.** Send a customer a link or QR code. They confirm their pin
  and you receive the verified address.
- **Pending codes.** Buildings without a postcode are stored and rechecked. You
  are notified when a code is assigned.
- **Webhooks.** Signed notifications when an address resolves.
- **Batch cleansing.** Resolve a list of addresses in one job.
- **Dashboard.** Sign in, create API keys, see usage and try the API live.
- **SDKs and MCP server.** Python and JavaScript clients, plus a Model Context
  Protocol server so AI agents can resolve addresses.

## How it works

```
 text, link,       ┌─────────────┐
 place or pin ───▶ │   resolve   │
                   └──────┬──────┘
                          │  1. parse the description (AI model, or built-in rules)
                          │  2. find coordinates (Google Maps)
                          │  3. look up the building postcode (NIPOST)
                          │  4. score confidence
                          ▼
   resolved: postcode returned
   needs_pin: ask the user to confirm on a map
   pending: no postcode yet, recheck later
```

## Repository layout

```
apps/
  api/       Backend API (Python, FastAPI) and background worker
  widget/    Embeddable address widget (single JavaScript file)
  capture/   Public page where a customer confirms their pin
  site/      Marketing site with live demos
  console/   Dashboard and API playground
sdks/
  js/        JavaScript client
  python/    Python client
infra/       Docker Compose files and example AWS deploy scripts
scripts/     Test runner and an end-to-end check against a running API
```

## Run it locally

You need Docker, [uv](https://docs.astral.sh/uv/), Node 20 or newer, and pnpm.

```bash
# 1. Database and Redis
docker compose -f infra/docker-compose.yml up -d

# 2. API
cd apps/api
uv sync
cp .env.example .env            # runs with no external keys by default
uv run alembic upgrade head     # create the database tables
uv run python -m app.seed       # creates a demo organisation and prints an API key
uv run uvicorn app.main:app --reload

# 3. Background worker, in a second terminal
uv run arq app.workers.jobs.WorkerSettings

# 4. Frontends, from the repository root
for app in site console widget; do
  echo "VITE_DEMO_KEY=<the key printed in step 2>" > apps/$app/.env
done
pnpm install
pnpm --filter @adiresi/site dev       # http://localhost:5181
pnpm --filter @adiresi/console dev    # http://localhost:5180
pnpm --filter @adiresi/capture dev    # http://localhost:5173
pnpm --filter @adiresi/widget dev     # http://localhost:5175
```

The API runs at `http://localhost:8000`. Interactive API documentation is at
`http://localhost:8000/docs`.

## Configuration

Everything runs without external accounts. Add keys to `apps/api/.env` to switch
on the real services.

| Setting | What it enables | Without it |
| --- | --- | --- |
| `NIPOST_API_KEY` with `NIPOST_MOCK=false` | Real NIPOST postcode lookups | A small set of sample Lagos buildings |
| `GOOGLE_MAPS_API_KEY` | Finding coordinates from text, and suggestions | Only map pins can be resolved |
| `ANTHROPIC_API_KEY` | AI parsing of free-form descriptions | Built-in pattern matching |
| `TERMII_API_KEY` with `SMS_PROVIDER=termii` | Sending capture links by SMS | Messages are logged, not sent |
| `EMAIL_PROVIDER=ses` | Sending email through AWS SES | Messages are logged, not sent |

A real NIPOST key is issued by NIPOST at
[postcode.gov.ng](https://postcode.gov.ng). Each app has an `.env.example` file
listing its settings.

## API overview

Most endpoints are authenticated with an `X-API-Key` header.

| Endpoint | What it does |
| --- | --- |
| `POST /v1/resolve` | Resolve text, a Maps link, a place ID or coordinates to a postcode |
| `GET /v1/suggest?q=` | Address suggestions for a search box |
| `POST /v1/capture` | Create a capture link, optionally sent by SMS |
| `POST /v1/cleanse` | Resolve a batch of addresses |
| `POST /v1/watch` | Be notified when a building gets a postcode |
| `GET /v1/geo/nearby` | Coded buildings near a point |
| `GET /v1/legacy-zip/{code}` | Look up an old 6-digit postal code |
| `/v1/webhooks` | Manage webhook endpoints |
| `GET /v1/widget.js` | The widget script |
| `/mcp` | MCP server for AI agents |

The full list, with request and response formats, is in the interactive
documentation at `/docs` on a running API.

## Embedding the widget

```html
<div data-adiresi
     data-api-url="https://your-api-host"
     data-api-key="adr_your_key"></div>
<script src="https://your-api-host/v1/widget.js"></script>
```

## Tests

```bash
./scripts/check.sh
```

This runs the API tests, both SDK test suites and the frontend type checks. The
API tests need the Docker database running and a database named `adiresi_test`.

## License

MIT. See [LICENSE](./LICENSE).
