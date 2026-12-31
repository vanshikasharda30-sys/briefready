# Architecture

## Parts

```mermaid
flowchart TB
  UI[Next.js pages] -->|same-origin /api| R[FastAPI routers]
  R --> S[Services]
  S --> G[engine: extraction, impact, risks, simulator, catalog]
  S --> A[ai: prompts and OpenAI calls]
  A -->|no key, no consent or failure| G
  S --> D[(PostgreSQL)]
```

| Folder | Responsibility |
| --- | --- |
| `frontend/src/app` | Pages |
| `frontend/src/components` | Shared interface, including the React Flow map |
| `backend/app/routers` | HTTP only: input, output, ownership |
| `backend/app/services` | Business rules and database work |
| `backend/app/engine` | Pure functions with no database or network, so they are easy to test |
| `backend/app/ai` | One prompt per task, response schemas, fallback |

## Keeping five kinds of information apart

| Information | Table |
| --- | --- |
| Original client words | `client_messages` |
| Real client answers | `client_responses` |
| AI or rule suggestions | `requirements` and `graph_nodes` with origin `ai_suggestion`, and `risks` |
| Simulator output | `simulator_sessions`, `simulator_messages` |
| Approved requirements | `requirements` with approval status `approved` |

`requirement_sources` can point only at a client message or a client answer. No column can point at a simulator message.

## How a claim becomes confirmed

1. The rule engine or OpenAI proposes an item with quotations.
2. Each quotation must be found in the stored client text. Case, spacing and quote style may differ; words may not.
3. A second check rejects a real quotation that does not support the claim, for example one with no words in common or one that says the opposite.
4. If either check fails, the item is downgraded to unclear or missing.
5. A person approves it. A database constraint refuses approval of anything not confirmed.

## Impact analysis

An edge means "source depends on target". It is either `requires` (cannot work without it) or `uses`.

1. Find what the new decision removes and adds.
2. Walk the edges backwards, breadth first, from the changed component. One step is direct; more steps are indirect. The shortest route is kept as the explanation.
3. A component that `requires` something obsolete may be obsolete too. `uses` does not spread this.
4. Add components that the new decision normally needs, marked as suggestions.
5. Compare risks before and after.

The result depends only on the graph, so the same input always gives the same answer. Tests confirm that removing an edge changes the result, so the WhatsApp example is not scripted.

A proposal remembers the project revision it was based on. If the project has changed since, applying is refused until it is analysed again. A change can be applied only when a real client answer is attached; until then it is a what-if. Applying marks components obsolete or for review, deletes nothing, and saves a version.

## Technical decisions

| Decision | Reason | Cost |
| --- | --- | --- |
| Graph traversal, not AI, finds impacts | Repeatable, explainable and testable | Depends on the quality of the graph |
| A rule engine as fallback | The demo works with no key, no cost and no outage risk | Understands far less language than a model |
| Hand-written component catalogue | Every dependency has a written reason | Covers the common web and shop features only |
| Next.js forwards `/api` | The session cookie stays first-party, and no CORS setup is needed | One extra network hop |
| Opaque session tokens, not JWT | A session can be revoked at once | One database lookup per request |
| Whole snapshots for versions | Simple, fixed and easy to compare | More storage |
| PDF made on the server | Same output in every browser, with selectable text | Fonts must be bundled |

## Security and privacy

- Passwords are hashed with argon2id. Session tokens are stored only as SHA-256 hashes, in an httpOnly, SameSite=Lax cookie.
- Requests that change data need an `X-BriefReady: 1` header, which cross-site forms cannot send.
- Every project query checks the owner. Other people's projects return 404.
- Client text goes to OpenAI as JSON data with instructions to ignore commands inside it. The model has no tools and cannot approve anything. Suspicious text is also flagged to the user.
- Live AI needs both a server key and the user's agreement for that project. Demo workspaces never use it.
- API keys exist only on the backend. Logs record error types, not client text.
- Deleting a project or account removes its data through database cascades.

## Planned for Round 3

Not implemented yet. The full plan is in the [project document](project-document.md#5-round-3-roadmap).

| Improvement | Effect on this architecture |
| --- | --- |
| Smarter requirement detection | Changes inside `backend/app/engine` only. Text is cleaned before matching, with a map back to the client's original characters |
| AI-powered analysis | `backend/app/ai` combines AI and rule results instead of choosing one. The quotation checks stay the same |
| Interactive project brief | A new `briefs` service and router, a guided page, and a public read-only page |

What will not change: AI cannot approve anything, impact detection stays in code, and simulated text stays separate.
