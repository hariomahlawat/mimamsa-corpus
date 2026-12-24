# MIMAMSA Research Edition: minimum scope

**Status:** proposed scope for internal user evaluation, 24 December 2026, prepared on the owner's product consolidation
direction of that date. It is not a release, a legal validation or an approval for operational use.

**What it is.** An offline research tool. An officer describes a problem in ordinary words and gets exact passages from
held sources, notes on whom and when a provision covers, and links to the original pages. It does not write legal advice.

**Two stages, which must not be confused**

| Stage | What runs | Target (planning only) |
| --- | --- | --- |
| **Internal evaluation candidate** | A development instance built from a clean checkout, on the owner's machine, loopback only | 31 December 2026 |
| **Controlled pilot** | An installed, signed site on a separate offline host | readiness by 26 January 2027 |

The first does not need the installer, signing or a second machine. The second needs all three: see
[RESEARCH_EDITION_READINESS.md](../release/RESEARCH_EDITION_READINESS.md).

## Features

**Functional** means it works in the application and has regression tests. It says nothing about legal correctness.

| Feature | State | In the internal candidate | Notes |
| --- | --- | --- | --- |
| Question in ordinary words, answered with exact passages | Functional | Yes | Written AI answers stay off (PD-AI-02) |
| WP7 answer layout: whole provisions, "Further provisions", remedy links | Experimental | Yes, by the pinned profile | Development candidate by owner exception (PD-Y-02), not a pass |
| Notes on whom and when a provision covers | Experimental | Yes, with WP7 | Built from the provision's own words |
| Search across the library | Functional | Yes | |
| Reading originals and text side by side, with page notices | Functional | Yes | |
| Provision pages: text, amendment history, judgments citing it, related provisions | Functional | Yes | Links are extracted, not legally verified. Each quoted provision in an answer links to its page |
| Notice that an official document exists but may not be quoted | Functional | Yes | Names it and links to the page |
| Quotation by default, with recorded restrictions | Experimental | Yes | Development instances only: an installed site refuses it today |
| 2008 Entitlement Rules quoted | Experimental | Yes | Only from the pinned corrected text, with a notice on pages 21 to 23 |
| Admin upload, staging and publishing | Functional | Yes, Admin only | |
| Two roles, Admin and User | Functional | Yes | |
| Optional question on the stage of the case | Experimental | Off | Kept for stronger evidence |
| Splitting a long story into separate searches | Experimental, did not pass | Off | |
| Everyday descriptions of provisions | Experimental, did not pass | Not included | Preserved outside the product |
| Commander page: provisions by task, safeguards, questions for legal review | Functional | Yes | A navigation aid |
| Three subject frameworks on it: facts to settle, steps, role of each provision | Experimental | Yes, unless its reading shows no benefit | AI-prepared, not legally reviewed. See [ISSUE_FRAMEWORKS.md](../architecture/ISSUE_FRAMEWORKS.md) |
| Situation guidance and checklists for a particular case | Incomplete | No | The frameworks are general, not tailored to the case |
| Document Studio | Incomplete | Shown as it is | Verified official forms are still few; export is limited |
| 2023 Entitlement Rules and 17 pension letters quoted | Deferred | Named and linked, not quoted | Owner decision |
| Legal review and approval of any content | Deferred | No | No Legal Reviewer is appointed |
| Air Force and Navy depth | Deferred | Searchable | Army first |

## Rules for the candidate
1. It is built from a tagged commit in a clean checkout. No file from an experimental worktree is needed.
2. Settings come from one pinned profile. A changed setting makes a different candidate, with its own record.
3. An unresolved experiment never blocks an unrelated product change.
4. Every screen keeps its present statement that the content is a research aid and not legal advice.
5. **Rollback:** the same build without the profile behaves as `release/r1.1` does.

## Known limits an evaluator must be told
- On 104 development problems, AI readers judged that an officer could act correctly from the reply on 23, had a sound start
  with a material gap on 46, and could not act on 35. That was measured on the version before WP7.
- More than half of the passages shown do not apply to the problem asked.
- Nothing has been checked by a legally qualified person.
