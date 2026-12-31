# Database schema

PostgreSQL, 17 tables. Defined in `backend/app/models.py` and created by the Alembic migration in `backend/migrations`.

```mermaid
erDiagram
  users ||--o{ auth_sessions : has
  users ||--o{ projects : has
  projects ||--o{ client_messages : has
  projects ||--o{ requirements : has
  projects ||--o{ client_responses : has
  requirements ||--o{ client_responses : has
  client_messages ||--o{ requirement_sources : has
  client_responses ||--o{ requirement_sources : has
  requirements ||--o{ requirement_sources : has
  requirements ||--o{ graph_nodes : has
  projects ||--o{ graph_nodes : has
  projects ||--o{ dependencies : has
  graph_nodes ||--o{ dependencies : has
  projects ||--o{ simulator_sessions : has
  simulator_sessions ||--o{ simulator_messages : has
  requirements ||--o{ risks : has
  projects ||--o{ risks : has
  requirements ||--o{ change_proposals : has
  client_responses ||--o{ change_proposals : has
  projects ||--o{ change_proposals : has
  change_proposals ||--o{ change_impacts : has
  graph_nodes ||--o{ change_impacts : has
  change_proposals ||--o{ project_versions : has
  projects ||--o{ project_versions : has
  projects ||--o{ approval_records : has
  projects ||--o{ activity_events : has
```

## Rules the database enforces

- An approved requirement must be confirmed.
- Evidence must point at exactly one real client message or answer, and the quotation cannot be empty.
- Simulator messages always carry the label `SIMULATED`.
- An applied change must have a real client answer behind it.
- A component cannot depend on itself, and the same link cannot exist twice.
- Categories, severities and statuses accept only known values.
- Deleting a user or project removes everything inside it.

## Tables

### users

Accounts, including temporary demo users.

| Column | Type | Notes |
| --- | --- | --- |
| `email` | varchar(320) | unique |
| `name` | varchar(120) |  |
| `password_hash` | varchar(255) | optional |
| `is_demo` | boolean |  |
| `expires_at` | timestamp with time zone | optional |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### auth_sessions

Hashed session tokens.

| Column | Type | Notes |
| --- | --- | --- |
| `user_id` | uuid | → `users` |
| `token_hash` | varchar(64) | unique |
| `expires_at` | timestamp with time zone |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### projects

Projects, with AI consent and a revision number.

| Column | Type | Notes |
| --- | --- | --- |
| `owner_id` | uuid | → `users` |
| `name` | varchar(160) |  |
| `client_name` | varchar(160) |  |
| `project_type` | varchar(40) |  |
| `is_sample` | boolean |  |
| `ai_consent` | boolean |  |
| `analysis_engine` | varchar(80) |  |
| `analysis_notice` | text |  |
| `revision` | integer |  |
| `map_generated_at` | timestamp with time zone | optional |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### client_messages

The client's original and later messages, unedited.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `kind` | varchar(20) |  |
| `body` | text |  |
| `injection_flags` | jsonb |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### client_responses

Answers from the real client.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `requirement_id` | uuid | → `requirements`, optional |
| `question` | text |  |
| `answer` | text |  |
| `channel` | varchar(40) |  |
| `is_sample` | boolean |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### requirements

Requirements, their category and approval.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `ref` | varchar(12) |  |
| `title` | varchar(200) |  |
| `description` | text |  |
| `category` | varchar(20) |  |
| `confidence` | varchar(10) |  |
| `risk` | text |  |
| `question` | text |  |
| `approval_status` | varchar(10) |  |
| `origin` | varchar(20) |  |
| `capability` | varchar(60) | optional |
| `excluded` | boolean |  |
| `is_scope_change` | boolean |  |
| `note` | text |  |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### requirement_sources

Quotations that support a requirement.

| Column | Type | Notes |
| --- | --- | --- |
| `requirement_id` | uuid | → `requirements` |
| `message_id` | uuid | → `client_messages`, optional |
| `response_id` | uuid | → `client_responses`, optional |
| `quote` | text |  |
| `start` | integer |  |
| `end` | integer |  |
| `superseded` | boolean |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### graph_nodes

Map components.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `key` | varchar(80) |  |
| `label` | varchar(120) |  |
| `group` | varchar(60) |  |
| `description` | text |  |
| `status` | varchar(20) |  |
| `needs_review` | boolean |  |
| `review_reason` | text |  |
| `origin` | varchar(20) |  |
| `requirement_id` | uuid | → `requirements`, optional |
| `x` | float |  |
| `y` | float |  |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### dependencies

Links between components: source depends on target.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `source_id` | uuid | → `graph_nodes` |
| `target_id` | uuid | → `graph_nodes` |
| `kind` | varchar(10) |  |
| `origin` | varchar(20) |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### simulator_sessions

Practice meetings and reports.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `engine` | varchar(80) |  |
| `notice` | text |  |
| `ended_at` | timestamp with time zone | optional |
| `report` | jsonb | optional |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### simulator_messages

Practice conversation, always labelled SIMULATED.

| Column | Type | Notes |
| --- | --- | --- |
| `session_id` | uuid | → `simulator_sessions` |
| `position` | integer |  |
| `role` | varchar(10) |  |
| `body` | text |  |
| `label` | varchar(10) |  |
| `topics` | jsonb |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### risks

Risks and the decision made on each.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `fingerprint` | varchar(160) |  |
| `kind` | varchar(40) |  |
| `title` | varchar(200) |  |
| `severity` | varchar(10) |  |
| `source_text` | text |  |
| `source_label` | varchar(120) |  |
| `why` | text |  |
| `consequence` | text |  |
| `question` | text |  |
| `status` | varchar(10) |  |
| `resolution_note` | text |  |
| `cleared` | boolean |  |
| `engine` | varchar(80) |  |
| `requirement_id` | uuid | → `requirements`, optional |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### change_proposals

Proposed changes, old and new.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `requirement_id` | uuid | → `requirements` |
| `status` | varchar(10) |  |
| `old_title` | varchar(200) |  |
| `old_text` | text |  |
| `new_title` | varchar(200) |  |
| `new_text` | text |  |
| `base_revision` | integer |  |
| `response_id` | uuid | → `client_responses`, optional |
| `new_edges` | jsonb |  |
| `risk_changes` | jsonb |  |
| `explanation` | text |  |
| `ai_suggestions` | jsonb |  |
| `engine` | varchar(80) |  |
| `notice` | text |  |
| `decided_at` | timestamp with time zone | optional |
| `id` | uuid | primary key |
| `updated_at` | timestamp with time zone |  |
| `created_at` | timestamp with time zone |  |

### change_impacts

Each affected component, its route and reason.

| Column | Type | Notes |
| --- | --- | --- |
| `proposal_id` | uuid | → `change_proposals` |
| `node_id` | uuid | → `graph_nodes`, optional |
| `position` | integer |  |
| `key` | varchar(80) |  |
| `label` | varchar(120) |  |
| `group` | varchar(60) |  |
| `reach` | varchar(10) |  |
| `obsolete` | boolean |  |
| `depth` | integer |  |
| `path` | jsonb |  |
| `reason` | text |  |
| `accepted` | boolean |  |
| `id` | uuid | primary key |

### project_versions

Fixed snapshots.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `number` | integer |  |
| `label` | varchar(160) |  |
| `summary` | text |  |
| `snapshot` | jsonb |  |
| `proposal_id` | uuid | → `change_proposals`, optional |
| `created_by` | uuid | → `users`, optional |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### approval_records

Who approved or rejected what, and when.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `user_id` | uuid | → `users`, optional |
| `entity_type` | varchar(20) |  |
| `entity_id` | uuid |  |
| `entity_label` | varchar(240) |  |
| `from_status` | varchar(20) |  |
| `to_status` | varchar(20) |  |
| `note` | text |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

### activity_events

Activity log.

| Column | Type | Notes |
| --- | --- | --- |
| `project_id` | uuid | → `projects` |
| `user_id` | uuid | → `users`, optional |
| `kind` | varchar(40) |  |
| `message` | text |  |
| `detail` | jsonb |  |
| `id` | uuid | primary key |
| `created_at` | timestamp with time zone |  |

## Planned for Round 3

None of this exists in the database yet. Each change needs a new Alembic migration.

| Change | For | Purpose |
| --- | --- | --- |
| `requirements.engine`, `requirements.reason` | AI-powered analysis | Whether AI, rules or both found an item, and why |
| New table `analysis_runs` | AI-powered analysis | Saved results, time, token counts and outcome |
| New table `project_briefs` | Interactive project brief | Draft and finished briefs, with a hashed share token and expiry date |

Smarter requirement detection needs no database change.
