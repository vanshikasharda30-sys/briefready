# BriefReady: project document

**Turn vague ideas into clear project requirements.**
Team ByteForce: Vanshika Sharda and Lakshay Munjal

This document covers what BriefReady does today, how it is built, and what we plan for Round 3. Each part is marked with one of these labels:

| Label | Meaning |
| --- | --- |
| **Working** | In the code and covered by automated tests |
| **Built, not proven** | In the code, but not yet run against the real outside service |
| **Planned** | Round 3 work. Not in the code |

## 1. Summary

Clients often start a project with a two-line message. Developers fill the gaps with guesses, and the guesses surface later as rework. BriefReady separates what the client said from what is unclear, missing or contradictory. The team can rehearse the client call, record the real answers, approve the scope, and see what a late change affects.

One rule shapes the product: **a guess can never become a requirement.** Only an item backed by the client's own words can be approved, and only a person can approve it.

Round 3 improves the two ends of that process: how well BriefReady reads a message, and how easily the result can be shared.

| Round 3 improvement | Today | After Round 3 |
| --- | --- | --- |
| 1. Smarter requirement detection | Works well on clear English messages. Misses typos, chat shorthand and some budgets | Handles more kinds of message, with accuracy measured |
| 2. AI-powered analysis | Code is ready but has never run on the real OpenAI service | Proven live, understands context, and works together with the rules |
| 3. Interactive project brief | Review, answers and PDF exist on separate pages | One guided flow that produces a brief to share by link or PDF |

## 2. What works today

| Module | What a user can do | Status |
| --- | --- | --- |
| Requirement intelligence | See each point as confirmed, unclear, missing or contradictory, with the client's quotation, confidence, risk and a question. Edit, approve or reject it | Working |
| Client simulator | Hold a practice meeting, then get a report and a message to send. Every reply is labelled SIMULATED and cannot become a requirement | Working |
| Living project map | View and edit components and their dependencies. It updates when requirements change | Working |
| Change impact | Compare an old and a new decision, see direct, indirect, obsolete and new work with reasons, then approve or reject | Working |
| Scope and risk detection | Resolve, track or dismiss risks, including requests outside the approved scope | Working |
| Client answers | Record what the real client said and settle open items | Working |
| History and export | Compare versions, see approvals, download a PDF specification | Working |
| Accounts and demo | Sign up, or try a private demo with no account | Working |
| Live OpenAI analysis | Agree per project to use a language model instead of the rules | Built, not proven |

"Working" features run on the built-in rule engine. This is ordinary code, not a language model, and the interface labels its results "Built-in rule engine".

The code has 137 backend tests, 11 frontend tests and 5 browser tests. See [testing.md](testing.md) for results and gaps.

### Progress against the Round 1 plan

| Round 1 plan | State |
| --- | --- |
| Paste a message and sort it into four groups with evidence | Working |
| Practise with a simulated client | Working with rules. Live AI is built, not proven |
| Project map with editable links | Working |
| Change preview, approval and history | Working |
| Risk list with questions, and PDF export | Working |
| Live updates with server-sent events | Not built. Pages refresh their data after each action |
| A priority on each requirement | Not built. Question order is part of improvement 3 |
| Reuse saved AI results | Not built. Part of improvement 2 |
| Accuracy checks against lists made by people | Not done. Part of improvement 1 |
| Watch five people use it | Not done. See [user-feedback.md](user-feedback.md) |

## 3. Architecture today

```mermaid
flowchart LR
  B[Browser] --> N[Next.js] -->|/api| F[FastAPI]
  F --> S[Services: approvals, history, map]
  S --> E[Rule engine and graph traversal]
  S --> A[AI service]
  A -.->|key and consent| O[OpenAI]
  A -->|otherwise| E
  S --> P[(PostgreSQL)]
```

| Layer | Technology | Role |
| --- | --- | --- |
| Website | Next.js 16, React 19, TypeScript, Tailwind CSS 4, React Flow | Pages and the interactive map |
| API | Python 3.13, FastAPI, Pydantic, SQLAlchemy 2, Alembic | Rules, ownership, approvals, history |
| Database | PostgreSQL 16, 17 tables | Evidence, requirements, map, versions |
| AI | OpenAI Responses API with structured outputs, optional | Suggestions only |
| PDF | ReportLab | Specification export |

### Main technical decisions

- **AI proposes, code decides.** Quotations are checked against the stored client text. Unsupported claims are downgraded. The database itself refuses to approve anything that is not confirmed.
- **Impact comes from walking the dependency graph,** not from AI. The same change on the same map always gives the same list.
- **Simulated text is kept in separate tables.** Evidence can point only to real client words.
- **Rules are the fallback.** If OpenAI is missing, refused or down, the app keeps working and says so.

More detail: [architecture.md](architecture.md), [database-schema.md](database-schema.md), [api-documentation.md](api-documentation.md).

## 4. What we measured before planning

We ran ten messages of different kinds through the current rule engine on 31 December 2026. We wrote these messages to look for weaknesses, so this is not an accuracy score. These are the clearest failures:

| Message (shortened) | What happens now | Problem |
| --- | --- | --- |
| "My partner thinks we need a payment gateway, but I disagree." | Payment Gateway is marked **confirmed** | A real quotation, wrong meaning. The most serious case |
| "We cannot spend more than 2 lakh." | Budget is listed as missing | Amounts without a currency sign are ignored |
| "We must go live before Eid." | Deadline is listed as missing | Festivals and events are not read as dates |
| "need site 4 my bakery … ppl shld order thru insta n pay gpay" | Nothing is recognised | Chat shorthand |
| "a websit for my resturant with onlin ordring" | Nothing is recognised | Spelling mistakes |
| "Mujhe apni kapdo ki dukaan ke liye website chahiye … Budget 50 hazaar hai" | Website is found; urgency and the budget amount are not | Mixed Hindi and English |
| "No one should need to register. Repeat buyers should see what they ordered last time." | No contradiction found | The conflict is in the meaning, not the words |
| "My staff write every order in a notebook and we lose track of who has paid." | Nothing is recognised | The need is implied |
| A list with catalogue, checkout and card payments | Items are found, but the project type is not | "Online shop" is never said, so shop questions are not asked |

The first five and the last can be fixed largely with better rules. The rest need an understanding of meaning. That split is why improvements 1 and 2 are separate.

## 5. Round 3 roadmap

> **Everything in this section is planned. None of it is implemented yet.** File names marked "new" do not exist today.

```mermaid
flowchart LR
  M[Client message] --> R[1. Improved rules]
  M -.->|with consent| A[2. AI analysis]
  R --> C[Combine and check quotations]
  A --> C
  C --> V[3. Review and answer questions]
  V --> H[Human approval]
  H --> D[Final brief: link and PDF]
```

The checks that work today stay in place: verified quotations, human approval and labelled sources.

### Improvement 1: Smarter requirement detection

**Goal:** find unclear, missing and important details in more kinds of message, with fewer wrong results.

**Approach**

1. **Test set first.** Collect short, detailed, informal and confusing messages. Two people list the expected results before the engine sees them, as planned in Round 1.
2. **Text clean-up.** Correct common misspellings and chat shorthand before matching, and keep a map back to the original characters. Quotations must still show exactly what the client wrote.
3. **Who said it, and do they agree?** Recognise "my partner thinks", "I disagree" and "we used to". Such statements become unclear, not confirmed.
4. **Wider rules.** Read budgets such as "2 lakh" when the sentence is about spending. Treat festivals and events as unclear deadlines that need a date. Add vocabulary such as GPay and Instagram orders.
5. **Better project type.** Work out the type from its features, so catalogue plus checkout suggests an online shop and brings up shop questions.
6. **Lists and emails.** Read bullet points separately, and skip greetings and signatures.

**Changes**

| Area | Files | Change |
| --- | --- | --- |
| Backend | `backend/app/engine/text.py` | Clean-up with an offset map; attribution and disagreement |
| Backend | `backend/app/engine/extraction.py` | Budgets, event deadlines, lists, project type from features |
| Backend | `backend/app/engine/catalog.py` | More vocabulary and missing-detail topics |
| Backend | `backend/tests/evaluation/messages.json` (new), `backend/tests/test_evaluation.py` (new) | Labelled messages and accuracy report |
| Frontend | None required | The requirements page already shows every result type |
| Database | None | |

**Done when**

- No message in the test set produces a confirmed item that the client did not state.
- At least 80% of the missing details listed by people are found.
- All existing tests still pass.

### Improvement 2: AI-powered analysis

**Goal:** understand context and meaning, so complex or indirect messages give useful suggestions.

**What already exists, not proven:** an OpenAI client with structured outputs, separate prompts for each task, per-project consent, quotation checks, and fallback to rules. These have been tested only against a local stand-in.

**Approach**

1. **Prove it live.** Run the existing path with a real key on the test set from improvement 1. Record accuracy, time and cost, then adjust the prompts.
2. **Combine instead of replace.** Today a project uses either AI or rules. Run both, merge items about the same thing, and send disagreements to a person as unclear.
3. **Use the project's context.** A follow-up message is currently analysed alone, and an answer to a specific question always uses rules. Give the model the existing requirements and the question being answered.
4. **Explain suggestions.** Add a short reason to each AI item, for example "Repeat buyers can see past orders only if they have an account".
5. **Keep suggestions separate.** An implied need is stored as a suggestion with a question. It is never confirmed without the client's words.
6. **Save results.** Reuse the stored result when the same text is analysed again with the same model and prompt.

**Changes**

| Area | Files | Change |
| --- | --- | --- |
| Backend | `backend/app/ai/prompts.py`, `backend/app/ai/schemas.py` | Context, reasons and implied needs |
| Backend | `backend/app/ai/service.py` | Merge AI and rule results; reuse saved results |
| Backend | `backend/app/services/requirements.py` | Pass project context; store the source of each item |
| Backend | `backend/app/schemas.py`, `backend/app/services/views.py` | Return the new fields |
| Backend | `backend/tests/test_ai.py` | Merge, context and saved-result tests |
| Frontend | `frontend/src/lib/types.ts`, `frontend/src/app/(app)/projects/[id]/requirements/page.tsx` | Show the reason and whether AI, rules or both found the item |
| Database | New migration, `backend/app/models.py` | `requirements.engine`, `requirements.reason`; new table `analysis_runs` |

`analysis_runs` would hold the project, task, model, prompt version, a hash of the input, the result, duration, token counts and outcome. It would be deleted with its project.

**Needs from the team:** an OpenAI API key, set on the server only, with a spending limit.

**Done when**

- Live results are measured on the test set and published in [testing.md](testing.md), including failures.
- Live AI finds more of the expected items than rules alone, with no made-up confirmed items.
- With OpenAI switched off, every page still works and says which engine was used.

### Improvement 3: Interactive project brief

**Goal:** go from detected requirements to a finished brief in one guided flow.

**What already works:** editing, approving and rejecting requirements; recording client answers; version snapshots; a PDF specification. They are on separate pages, the PDF text cannot be edited as a whole, and there is no share link.

**Approach**

1. **Review.** One page lists the items that still need attention. It uses the existing editing and approval rules.
2. **Answer.** Clarification questions appear one at a time, most important first. Answers are saved as real client answers through the existing route, so the evidence checks still apply.
3. **Write.** BriefReady drafts a structured brief: summary, goals, agreed scope, exclusions, open questions, risks, and timeline and budget if known. The user can edit the summary and goals. Agreed scope comes only from approved requirements.
4. **Finish.** Finishing saves a fixed copy, so a shared brief does not change without notice. Later edits create a new brief.
5. **Share.** Download a PDF, or create a read-only link that expires and can be switched off. The user chooses a client view or a development team view, which adds components and dependencies.

**Changes**

| Area | Files | Change |
| --- | --- | --- |
| Backend | `backend/app/services/briefs.py` (new) | Build, save and share a brief |
| Backend | `backend/app/routers/briefs.py` (new), `backend/app/main.py`, `backend/app/schemas.py` | New routes, listed below |
| Backend | `backend/app/services/pdf.py`, `backend/app/services/requirements.py` | PDF from a saved brief; question order |
| Backend | `backend/tests/test_briefs.py` (new) | Evidence rules, fixed copies, expired links, no simulated text |
| Frontend | `frontend/src/app/(app)/projects/[id]/brief/page.tsx` (new) | Guided review, questions, editing and preview |
| Frontend | `frontend/src/app/shared/[token]/page.tsx` (new) | Read-only shared brief |
| Frontend | `frontend/src/components/shell.tsx`, `frontend/src/lib/types.ts`, `frontend/e2e/workflow.spec.ts` | Navigation, types and a browser test |
| Database | New migration, `backend/app/models.py` | New table `project_briefs` |

`project_briefs` would hold the project, number, status (draft or final), title, audience, content, linked version, creator and dates. For sharing, it would store only a hash of the link token, plus an expiry date.

| Planned route | Purpose |
| --- | --- |
| `POST /api/projects/{project_id}/briefs` | Create a draft from the current project |
| `GET /api/projects/{project_id}/briefs` | List briefs |
| `PATCH /api/projects/{project_id}/briefs/{brief_id}` | Edit a draft |
| `POST /api/projects/{project_id}/briefs/{brief_id}/finish` | Save a fixed copy |
| `GET /api/projects/{project_id}/briefs/{brief_id}/export.pdf` | Download it |
| `POST` and `DELETE /api/projects/{project_id}/briefs/{brief_id}/share` | Create or switch off the link |
| `GET /api/shared/{token}` | Read a shared brief without an account |

**Done when**

- A new user can go from message to finished brief without help.
- A finished brief stays the same after the project changes.
- An expired or switched-off link shows nothing.
- No simulated or unapproved text appears as agreed scope.

### Order of work

| Step | Work | Why in this order |
| --- | --- | --- |
| 1 | Test set and baseline score | Shows whether later changes help |
| 2 | Improvement 1 | Needs no outside service, and improves the fallback for AI |
| 3 | Improvement 2 | Uses the same test set for a fair comparison |
| 4 | Improvement 3 | Turns better results into something to share |
| 5 | User testing with at least five people | Checks the full flow |

### Risks

| Risk | Response |
| --- | --- |
| Wider rules create new false results | Score every change on the test set, and choose unclear when in doubt |
| AI misreads a real quotation | Keep human approval, and show the client's words beside every claim |
| AI cost or downtime | Reuse saved results, set a spending limit, and fall back to rules |
| A shared link reaches the wrong person | Random tokens, expiry dates and a switch-off button |

### Not part of Round 3

Client accounts, importing email or files, voice, team editing and cost estimates stay on the later list from our Round 1 plan.

## 6. Current limits

- Live OpenAI analysis has not run against the real service.
- The rules read English only and know online shops best. Section 4 lists known mistakes.
- No user testing has been done.
- A public deployment has not been confirmed. See [deployment.md](deployment.md).
- There is no email verification, password reset or team sharing.

## 7. Further reading

[README](../README.md) · [Architecture](architecture.md) · [API](api-documentation.md) · [Database](database-schema.md) · [Testing](testing.md) · [Deployment](deployment.md) · [User feedback](user-feedback.md) · [Team contributions](team-contributions.md)
