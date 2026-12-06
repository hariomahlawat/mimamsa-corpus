# Offline user feedback and continuous improvement framework

**Status:** research proposal for the first research edition. Not an implementation approval.

## Constraints taken as fixed

- The application runs fully offline. **No telemetry. Nothing leaves the machine unless an Admin exports a file by hand.**
- Two roles: Admin and User. Both search and read everything published.
- Feedback is not legal validation, and a user's correction is not authority. It is a lead for review.
- Working documents and their contents never enter shared feedback.

## What to collect

Collect little, and make every item something a person can act on.

| Kind | Trigger | What is stored |
| --- | --- | --- |
| **Search miss** | "I could not find what I was looking for" on a results page | The query, date filter, top 20 result ids, optional note, optional "the document I expected" |
| **Wrong or missing treatment** | "This status looks wrong" on a judgment page | Document id, the treatment shown (or none), the user's note, optional citation of the treating case |
| **Attribution error** | "This is not the Court speaking" on an evidence span | Span id, role shown, role suggested |
| **Text or OCR fault** | "The text here is wrong" on a page | Document id, page, optional corrected words |
| **Provision version fault** | "This was not the law on that date" on a section page | Section id, date, note |
| **Missing source** | "A source is missing" anywhere | Free-text citation and why it matters |
| **Answer quality** (only where a research answer is shown) | Fixed choices: wrong; misses a contrary case; too hedged; unclear; useful | Answer hash, choice, note |
| **General** | Menu item | Free text |

Each record also stores: a local id, time, role (Admin or User, not a name unless the user chooses to give one), application build, corpus release id, and the screen it came from.

### What is deliberately not collected

- No passive logging of queries, clicks or reading time. Only what the user chooses to send by pressing a button.
- No text from working documents or Document Studio sessions. The feedback button on those screens captures the screen name and the user's note only.
- No personal identifiers unless typed by the user. The note field carries a standing reminder not to include names or case particulars of serving personnel.

## Data structure

```sql
create table feedback (
  feedback_id   uuid primary key,
  created_at    timestamptz not null,
  role          text not null check (role in ('ADMIN','USER')),
  contact       text null,                  -- optional, user-supplied
  kind          text not null check (kind in ('SEARCH_MISS','TREATMENT','ATTRIBUTION','TEXT_FAULT',
                                              'VERSION_FAULT','MISSING_SOURCE','ANSWER_QUALITY','GENERAL')),
  app_build     text not null,
  release_id    text not null,
  target_kind   text null,                  -- document, span, section, answer, query
  target_id     text null,
  payload       jsonb not null,             -- kind-specific fields above
  note          text null,
  state         text not null default 'NEW' check (state in ('NEW','TRIAGED','ACCEPTED','REJECTED','DUPLICATE','FIXED_IN')),
  state_note    text null,
  fixed_in_release text null
);
create table feedback_event (               -- append-only history of triage
  event_id bigserial primary key, feedback_id uuid references feedback,
  at timestamptz not null, actor_role text not null, from_state text, to_state text, note text
);
```

The application role may insert into `feedback` and read its own session's items. Only Admin reads all and changes state. `feedback_event` has no update or delete grant.

## The loop

```
User presses a feedback button
      │
      ▼
Stored locally (feedback, state NEW)
      │   Admin opens the Feedback Review screen
      ▼
Triage: duplicate? actionable? which queue?
      │
      ├─ Search miss ───────────▶ candidate for the retrieval REGRESSION set
      ├─ Treatment / attribution ▶ evidence review queue (research candidate; legal adviser decides)
      ├─ Text / version fault ───▶ corpus correction queue (non-destructive; original kept)
      ├─ Missing source ─────────▶ acquisition list (official sources only)
      └─ Answer quality ─────────▶ reasoning review; may seed a protected item (custodian only)
      │
      ▼
Admin exports a feedback bundle (manual, on demand)
      │   carried by hand to the build environment
      ▼
Build side: fixes, new regression queries, corrections logged in the knowledge log
      │
      ▼
Next signed release carries a "what changed because of your feedback" list
      │
      ▼
Application marks matching items FIXED_IN <release>; the user sees it on their item
```

### Rules that keep the loop safe

1. **A user's correction never changes what other users see.** It creates a review item. Only a new signed release changes content.
2. **Treatment and attribution feedback goes to the legal review queue**, never straight into the evidence layer. Accepted items enter as `AI_CANDIDATE` or reviewer-recorded states under the validation methodology.
3. **Search misses become tests.** An accepted search miss, with the document the user expected, is added to the developer-visible regression set. This is the main way that set grows.
4. **Protected evaluation stays protected.** Feedback is never used to reveal protected items, and an item seeded from feedback is written afresh by the custodian.
5. **Free text is untrusted input.** It is stored and shown as plain text, never interpreted, never placed into a model prompt as an instruction. If a model is used to cluster feedback on the build side, notes are passed as quoted data.

## Export bundle

Admin-initiated only. A single file the Admin can open and read before it leaves.

```
feedback-export-<release_id>-<yyyymmdd>/
  feedback.jsonl        one record per line, fields as above
  MANIFEST.json         counts by kind and state, app build, release id, export time
  SHA256SUMS
```

- The export screen shows the count and lets the Admin view every record and remove any before export.
- The `contact` field is excluded unless the Admin ticks to include it.
- The build side verifies checksums on import and records the bundle hash in Git. Feedback text itself stays out of Git unless reviewed as free of personal particulars.

## What users see

- Their own submitted items and each item's state.
- On each release: a short plain list of changes made because of feedback.
- No leaderboard, no counts of other users' activity.

## Measures (computed locally, shown to Admin)

| Measure | Use |
| --- | --- |
| Items by kind per release | Where the product hurts |
| Search misses per 100 searches where the user pressed the button | Only an indicator; most misses go unreported |
| Median time from NEW to triaged | Is anyone reading it |
| Accepted items fixed in the next release | Is the loop closing |
| Regression queries added from feedback | Is the test set growing from real use |

These are counts in a local screen. They are not transmitted.

## Acceptance tests

| # | Test | Pass condition |
| --- | --- | --- |
| F1 | Run the application with a network monitor for a full session including feedback | No outbound connection |
| F2 | Submit feedback from a Document Studio screen with a working file open | Stored record contains no text from the file |
| F3 | User A submits; User B browses | B sees no change in content and cannot read A's item |
| F4 | Submit a note containing markup and an instruction-like sentence | Displayed as plain text; unchanged in export; no effect anywhere |
| F5 | Admin export | Bundle verifies against `SHA256SUMS`; `contact` absent unless ticked |
| F6 | Attempt to update `feedback_event` as the application role | Permission denied |
| F7 | Install a release that lists a feedback id as fixed | The item shows `FIXED_IN` with the release id |
| F8 | Accepted search miss with an expected document | Appears in the regression query file in the next build, and the regression run reports it |
| F9 | Backup and restore | Feedback and its history survive |
| F10 | Treatment feedback accepted by Admin | Creates a review-queue item only; no proposition or treatment record changes state without the legal review path |

## Smallest useful first version

Three buttons and one screen: "Could not find it" on search results, "Something is wrong here" on document and section pages, and the Admin review screen with export. Everything else can follow. The first of these feeds the regression set, which is the improvement the retrieval work most needs.

## Open decisions for the owner

1. Whether users may attach their name. Default proposed: no, optional contact only.
2. Who triages treatment and attribution feedback before a Legal Reviewer exists. Proposed: Admin triages for duplicates only; legal items wait.
3. How long feedback is kept on the offline machine after export.
