# BriefReady

**Turn vague ideas into clear project requirements.**
By team ByteForce: Vanshika Sharda and Lakshay Munjal.

![A client message with its evidence highlighted](docs/screenshots/01-landing.png)

## Overview

BriefReady takes a client's message and separates what they actually said from what is unclear, missing or contradictory. Teams can rehearse the client call, record the real answers, see the project as a dependency map, and check what a late change affects before agreeing to it.

One rule shapes the whole product: **a guess can never become a requirement.** Only items backed by the client's own words can be approved. The API checks this, and so does the database.

> **For judges:** the [project document](docs/project-document.md) explains current features, architecture and the Round 3 roadmap in one place.

## Problem statement

> "I need a premium e-commerce website for my clothing brand. It should look modern and be ready as soon as possible."

Only one thing here is settled: it is an online shop for a clothing brand. "Premium", "modern" and "as soon as possible" mean different things to different people, and payments, delivery, refunds and budget are not mentioned. Teams often fill those gaps with assumptions and find out late. When the client later says "let customers order on WhatsApp", the effect on stock, tracking and the cart is easy to miss.

## Key features

These work today, using the built-in rule engine.

| Module | What it does |
| --- | --- |
| Requirement intelligence | Sorts each point into confirmed, unclear, missing or contradiction, with the client's quotation, confidence, risk and a question to ask. Edit, approve or reject each one. |
| Client simulator | A practice meeting with a client who hesitates. Every reply is labelled SIMULATED and cannot become a requirement. Ends with a report and a message ready to send. |
| Living project map | Components and their dependencies, editable, and updated when requirements change. Agreed work and suggestions look different. |
| Change impact | Walks the dependency graph to find direct, indirect, obsolete and new work, with the reason and route for each. Nothing changes until you approve. |
| Scope and risk detection | Vague wording, missing decisions, tight timelines and requests outside the approved scope. Resolve, track or dismiss each one. |

There is also version history with comparison, an approval log, PDF export, and account and data deletion.

## Screenshots

| | |
| --- | --- |
| ![Requirements](docs/screenshots/03-requirements.png) Requirements with evidence | ![Simulator](docs/screenshots/04-simulator.png) Client simulator |
| ![Map](docs/screenshots/07-project-map.png) Project map | ![Risks](docs/screenshots/09-risks.png) Risks |
| ![History](docs/screenshots/11-history.png) Version history | ![Dashboard](docs/screenshots/02-dashboard.png) Dashboard |

[Change impact, full page](docs/screenshots/08-change-impact.png)

## Tech stack

- **Frontend:** Next.js 16, React 19, TypeScript, Tailwind CSS 4, React Flow (`@xyflow/react`), SWR, Lucide icons, Hanken Grotesk font
- **Backend:** Python 3.13, FastAPI, Pydantic, SQLAlchemy 2, Alembic, ReportLab (PDF, with DejaVu fonts), argon2
- **Database:** PostgreSQL 16
- **AI:** OpenAI Responses API with structured outputs (optional), or the built-in rule engine
- **Tests:** Pytest, Vitest, Testing Library, Playwright

### AI models, APIs, datasets and external services

- **OpenAI API**, model set by `OPENAI_MODEL` (default `gpt-5.4-mini`). Used only when the server has a key **and** the user agrees for that project. Client messages, recorded answers, requirements and practice conversations are then sent to OpenAI, with `store=False`.
- **Built-in rule engine.** Used in all other cases, including the public demo. It is ordinary code: word patterns plus a hand-written catalogue of 50 components and 47 dependencies. It is not a language model, and its results are labelled "Built-in rule engine".
- **Datasets:** none. No model was trained or fine-tuned. The sample client is invented.
- No analytics, tracking or other external services.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> N[Next.js] -->|/api proxy| F[FastAPI]
  F --> E[Rule engine and graph traversal]
  F --> P[(PostgreSQL)]
  F -.->|key and consent| O[OpenAI]
```

Impact detection is always graph traversal in code. AI may explain a result, but it cannot add or remove an affected component. See [docs/architecture.md](docs/architecture.md) for the design decisions.

## Installation

You need Git, Docker, [uv](https://docs.astral.sh/uv/getting-started/installation/) and Node.js 22 or later. uv installs Python 3.13 if it is missing.

```bash
git clone https://github.com/vanshikasharda30-sys/briefready.git
cd briefready
docker compose up -d --wait
```

Start the API. On Windows, use `copy` instead of `cp`.

```bash
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --port 8000
```

In a second terminal, from the `briefready` folder, start the website:

```bash
cd frontend
cp .env.example .env.local
npm ci
npm run dev
```

Open http://localhost:3000 and choose **Try the demo**.

Without Docker, use any PostgreSQL 16 database and set `DATABASE_URL` in `backend/.env`.

## Environment variables

| Variable | Where | Default | Purpose |
| --- | --- | --- | --- |
| `DATABASE_URL` | backend | local database | PostgreSQL connection string |
| `DATABASE_PASSWORD` | backend | empty | Optional. Plain password, used instead of the one in `DATABASE_URL` |
| `OPENAI_API_KEY` | backend | empty | Optional. Turns on live AI for users who agree |
| `OPENAI_MODEL` | backend | `gpt-5.4-mini` | Any model with structured outputs |
| `COOKIE_SECURE` | backend | `false` | Set to `true` when served over HTTPS |
| `ALLOWED_ORIGINS` | backend | `http://localhost:3000` | Origins that may call the API directly |
| `SESSION_DAYS` | backend | `7` | How long a sign-in lasts |
| `DEMO_SESSION_HOURS` | backend | `24` | How long a demo workspace lasts |
| `BACKEND_URL` | frontend | `http://localhost:8000` | Where Next.js forwards `/api`. Read at build time |

No secret is ever needed in the frontend. `.env` files are ignored by Git.

## API documentation

Interactive docs run at http://localhost:8000/api/docs. See [docs/api-documentation.md](docs/api-documentation.md) for every route.

## Demo instructions

**Try the demo** needs no account and no API key. Each visitor gets a private workspace with two sample projects, deleted after 24 hours.

1. Open **Clothing store: new brief**, then **Requirements**. One item is confirmed, three are unclear and seven are missing. Unclear and missing items have no approve button.
2. Open **Client simulator**, start a meeting, ask "How should customers pay?", then end it to see what you missed.
3. Go back to the dashboard and open **Clothing store: after the client call**, then **Project map**.
4. Open **Change impact** and the change waiting for review. The client now wants WhatsApp orders. See each affected component and the route to it.
5. Untick anything you disagree with, then choose **Approve and apply**.
6. Return to the map, compare versions in **History**, and download the PDF from **Export**.

## Testing instructions

Backend tests need PostgreSQL running. They create and use their own database, `briefready_test`, and never touch your data.

```bash
cd backend
uv run ruff check .
uv run pytest
```

```bash
cd frontend
npm run typecheck && npm run lint && npm test
```

End-to-end tests need the database running with migrations applied:

```bash
cd frontend
npx playwright install chromium
npm run build
npm run test:e2e
```

Actual results are in [docs/testing.md](docs/testing.md).

## Round 3 roadmap: planned, not implemented

| Improvement | What it will add | What exists today |
| --- | --- | --- |
| Smarter requirement detection | Typos, chat shorthand, more ways to state budgets and dates, and opinions the client rejects. Accuracy measured on a test set | A rule engine that handles clear English messages |
| AI-powered analysis | Live, measured analysis that uses context and works together with the rules | OpenAI code with consent, checks and fallback, tested only against a stand-in |
| Interactive project brief | One guided flow to review, answer questions, edit and share a final brief | Editing, client answers and PDF export on separate pages |

The approach, files and database changes are in the [project document](docs/project-document.md#5-round-3-roadmap).

## Known limitations

- **The live OpenAI path has not been run against the real OpenAI service.** It is tested against a local stand-in only. Try it with your own key before relying on it.
- The rule engine reads English and looks for known words. It knows online shops best and will miss unusual requests, typos and chat shorthand. It can also mark an opinion the client rejects as confirmed, so read the quotation before approving. [Measured examples](docs/project-document.md#4-what-we-measured-before-planning).
- There is no email verification or password reset yet, because no email service is connected.
- Rate limits are kept in memory per API process. Behind a hosting proxy, sign-up and demo limits are shared by all visitors.
- Each project belongs to one account. There is no team sharing.
- The PDF font does not cover Hindi and some other scripts.
- No user testing has taken place yet. See [docs/user-feedback.md](docs/user-feedback.md).

## More documentation

[Project document](docs/project-document.md) · [Architecture](docs/architecture.md) · [API](docs/api-documentation.md) · [Database](docs/database-schema.md) · [Testing](docs/testing.md) · [Deployment](docs/deployment.md) · [User feedback](docs/user-feedback.md) · [Team contributions](docs/team-contributions.md)
