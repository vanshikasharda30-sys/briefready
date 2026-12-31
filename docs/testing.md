# Testing

## Latest results

Run on 31 December 2026, on Linux with Python 3.13.18, Node.js 22.24.0 and a real PostgreSQL 16 database.

| Check | Command | Result |
| --- | --- | --- |
| Backend tests | `uv run pytest` | 137 passed |
| Backend lint | `uv run ruff check .` | No problems |
| Models match migrations | `uv run alembic check` | No differences |
| Frontend tests | `npm test` | 11 passed |
| Types and lint | `npm run typecheck`, `npm run lint` | No problems |
| Production build | `npm run build` | Succeeded |
| End-to-end, Chromium | `npm run test:e2e` | 5 passed |

The same checks, plus a start of the production Docker image against PostgreSQL, run in GitHub Actions. See the repository's Actions tab for current results.

## What is covered

**Engine:** the sample message gives the expected 1 confirmed, 3 unclear and 7 missing items; invented and unrelated quotations are refused; contradictions quote both sides; traversal finds shortest routes and survives cycles; unrelated components are not reached; the WhatsApp change finds every component named in the brief.

**API, on PostgreSQL:** sign-up, sessions and ownership; approval rules, including direct database writes; isolation of simulated text; what-if, stale, partial and reversed changes; risks; versions; PDF content; data after a restart; deletion.

**Configuration:** pasted, quoted, blank and malformed database URLs; special characters in passwords; clear start-up errors that never contain the password.

**AI:** a local HTTP server stands in for OpenAI. Tests check the request format, consent, invented quotations, unknown references and fallback after failures.

**End to end, in a browser:** message to approval to simulator to answers to map to applied change to PDF; the demo; what-if changes; risks and map editing; no sideways scrolling at phone width.

## Problems found and fixed

- "Returns within 7 days" was read as a project deadline.
- A confirmed item was wrongly downgraded when its description repeated the client's own mixed sentence.
- Components marked obsolete, and links the user had removed, came back when the map updated.
- The map did not show its area labels, and links crossed over text.

## Not tested

- The real OpenAI service. No key was available.
- Firefox, Safari and physical phones.
- Screen readers.
- Load or performance.
- A deployed copy.

## Known detection mistakes

On 31 December 2026 we ran ten varied messages through the rule engine by hand to look for weaknesses. The [project document](project-document.md#4-what-we-measured-before-planning) lists the mistakes. No automated test covers them yet.

## Planned for Round 3

Not done yet:

- A labelled set of short, detailed, informal and confusing messages, with expected results written by two people first.
- An accuracy report for rules alone, AI alone and both together. Goals: no made-up confirmed items, and at least 80% of missing details found.
- Runs against the real OpenAI service.
- Tests for finished briefs, share links and expiry.
