# API documentation

Every route starts with `/api`. Interactive documentation with full types is at `/api/docs`, and the OpenAPI file is at `/api/openapi.json`.

## Conventions

- Sign in with `/api/auth/signup`, `/login` or `/demo`. The session is an httpOnly cookie.
- Requests that change data need the header `X-BriefReady: 1`.
- `…` below stands for `/api/projects/{project_id}`. A `?` marks an optional field.
- `engine` in a response says what produced it: `rules` or `openai:<model>`. `notice` explains a fallback.

Errors share one shape:

```json
{"error": {"code": "not_found", "message": "Project not found."}}
```

| Status | Meaning |
| --- | --- |
| 401 | Not signed in |
| 403 | The `X-BriefReady` header is missing |
| 404 | Not found, or it belongs to someone else |
| 409 | Not allowed in the current state, for example a stale change |
| 422 | Invalid input, for example simulated text entered as a client answer |
| 429 | Too many requests |

## Example

```bash
curl -c cookies.txt -X POST -H "X-BriefReady: 1" http://localhost:8000/api/auth/demo
```

```bash
curl -b cookies.txt http://localhost:8000/api/dashboard
```

## Routes

### Authentication

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| POST | `/api/auth/signup` | Create an account and sign in. | `name`, `email`, `password` |
| POST | `/api/auth/login` | Sign in. | `email`, `password` |
| POST | `/api/auth/demo` | A private, temporary workspace with sample projects. No account or API key needed. |  |
| POST | `/api/auth/logout` | End this session. |  |
| GET | `/api/auth/me` | The signed-in user. |  |
| DELETE | `/api/auth/me` | Delete the account and all its data. | `password`? |
| PATCH | `/api/auth/me` | Change the display name. | `name` |
| POST | `/api/auth/password` | Change the password and sign out other devices. | `current_password`, `new_password` |

### Projects

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `/api/ai/status` | Whether live AI is set up on this server. |  |
| GET | `/api/dashboard` | Totals, projects and recent activity. |  |
| POST | `/api/projects` | Create a project and analyse the client's message. | `name`, `client_name`?, `message`, `ai_consent`? |
| GET | `…` | One project with its counts. |  |
| PATCH | `…` | Change the name, client or live AI consent. | `name`?, `client_name`?, `ai_consent`? |
| DELETE | `…` | Deletes the project and everything in it. This cannot be undone. |  |
| GET | `…/messages` | Client messages. |  |
| POST | `…/messages` | A later message from the real client. Requests outside the approved scope are flagged. | `text` |

### Requirements

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/requirements` | Requirements with their evidence. |  |
| POST | `…/requirements` | Added by hand. Confirmed only if a quotation from the client's message supports it. | `title`, `description`?, `risk`?, `question`?, `quote`? |
| PATCH | `…/requirements/{requirement_id}` | Edit. Claims beyond the evidence lose confirmed status. | `title`?, `description`?, `category`?, `confidence`?, `risk`?, `question`? |
| POST | `…/requirements/{requirement_id}/approval` | Only a confirmed requirement with verified client evidence can be approved. | `status`, `note`? |
| GET | `…/responses` | Recorded client answers. |  |
| POST | `…/responses` | Record what the real client said. Text copied from the simulator is refused. | `answer`, `question`?, `requirement_id`?, `channel`?, `from_real_client` |

### AI client simulator

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/simulator` | Practice meetings. |  |
| POST | `…/simulator` | Start a practice meeting. |  |
| POST | `…/simulator/{session_id}/messages` | Ask the simulated client something. | `text` |
| POST | `…/simulator/{session_id}/end` | End the meeting and create the report. |  |
| DELETE | `…/simulator/{session_id}` | Delete a practice meeting. |  |

### Project map

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/graph` | Components and dependencies. |  |
| POST | `…/graph/generate` | Build the map, or add anything new to it. Existing components are never removed or moved. |  |
| POST | `…/graph/nodes` | A component added by hand is a suggestion until an approved requirement covers it. | `label`, `group`?, `description`?, `x`?, `y`? |
| PATCH | `…/graph/nodes/{node_id}` | Edit a component or mark it reviewed. | `label`?, `group`?, `description`?, `reviewed`? |
| DELETE | `…/graph/nodes/{node_id}` | Only components added by hand can be removed; the rest are kept for the record. |  |
| PUT | `…/graph/positions` | Save where components sit. | `positions` |
| POST | `…/graph/edges` | source depends on target. | `source_id`, `target_id`, `kind`? |
| DELETE | `…/graph/edges/{edge_id}` | Remove a dependency. |  |

### Change impact

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/changes` | Change proposals. |  |
| POST | `…/changes` | Analyse a new version of an approved requirement. Changes nothing in the project. | `requirement_id`, `new_text`, `new_title`?, `from_real_client`?, `channel`? |
| GET | `…/changes/{change_id}` | One proposal with its impacts and preview map. |  |
| POST | `…/changes/{change_id}/reanalyse` | Analyse again after the project has changed. |  |
| POST | `…/changes/{change_id}/client-confirmation` | Record what the real client decided, which turns a what-if into a change that can be applied. | `statement`, `channel`?, `from_real_client` |
| POST | `…/changes/{change_id}/apply` | Apply the change to the components the user accepted. Components are marked, never deleted. | `accepted`, `note`? |
| POST | `…/changes/{change_id}/reject` | Reject the change. The record is kept. | `note`? |

### Risks

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/risks` | Risks. |  |
| POST | `…/risks/rescan` | Check the project again. Decisions already made about risks are kept. |  |
| PATCH | `…/risks/{risk_id}` | Resolve, track, dismiss or reopen. | `status`, `note`? |

### History and export

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `…/versions` | Saved versions. |  |
| POST | `…/versions` | Save a version. | `label` |
| GET | `…/versions/compare` | Differences between two versions. | query: `before`, `after` |
| GET | `…/versions/{number}` | One version with its snapshot. |  |
| GET | `…/activity` | Activity log. |  |
| GET | `…/approvals` | Approval log. |  |
| GET | `…/export.pdf` | The project specification. Simulated conversations are never included. | query: `open_items`?, `risks`?, `changes`? |

### Health

| Method | Path | Purpose | Input |
| --- | --- | --- | --- |
| GET | `/api/health` | Checks the API and database. |  |

## Planned for Round 3

These routes do not exist yet. They belong to the interactive project brief. See the [project document](project-document.md#improvement-3-interactive-project-brief).

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `…/briefs` | Create a draft brief |
| GET | `…/briefs` | List briefs |
| PATCH | `…/briefs/{brief_id}` | Edit a draft |
| POST | `…/briefs/{brief_id}/finish` | Save a fixed copy |
| GET | `…/briefs/{brief_id}/export.pdf` | Download it |
| POST, DELETE | `…/briefs/{brief_id}/share` | Create or switch off a read-only link |
| GET | `/api/shared/{token}` | Read a shared brief |

The other two improvements add no routes. AI-powered analysis would add fields to existing requirement responses.
