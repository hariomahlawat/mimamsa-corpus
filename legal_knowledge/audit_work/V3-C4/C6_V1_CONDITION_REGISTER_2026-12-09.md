# C6-01 v1 addendum: condition register (r3, review F-09)

Date: 2026-12-09. Prepared by the V3-C4 checking session (an agent, not a person). This register records status and evidence; it
decides nothing. Every owner decision below is OPEN. AUTH-LEDGER stays at v0; no ledger version, D- or R- record or BIND line exists.

Draft lineage: v1 → r1 (e33b8530) → r2 (8b706f5b, LF blob `baa6c29b…`, re-confirmed by the owner as intent only at 475e9c77) →
**r3** (this commit, LF `37498904abbe02b1278a2deff2ad7ceca56cc6d179df5727cf9b8a966d0c12b0`). Entry numbers below are the
ledger-form ids AL-v0001-001..032 (r3 row order); the 8-character prefix is the copy sha256.

## 1. C6-01's own review conditions

| Item | Status | Evidence |
| --- | --- | --- |
| N-01..N-06, N-08 | FIXED | Fable re-review of 2964a477; C6-01-PROVENANCE/reports/D3_INDEPENDENT_VERIFICATION.md |
| N-07, N-09 | PARTLY (residual accepted in the C6-01 record) | same |
| M-01..M-04 | Corrected | same |
| F-26 | CLOSED for 634016ee | C6-01-PROVENANCE/review/f26_independent_git_verification_634016ee.md |
| F-07, F-08, F-09, F-16, F-22 (C6-01 Fable PARTLY) | PARTLY, carried in the C6-01 record; nothing in r3 changes them | D3_INDEPENDENT_VERIFICATION.md |
| **F-02** (affirmative-state L3 rule) | **OPEN — owner option** | D3; affects 3b753548 (003), 6b495f14 (005), 4acdb1a8 (011) |
| **F-10** (external image rows without a result field; anchor-creating entries) | **OPEN — owner option** | D3; affects the 7 anchor-creating court entries ed7cf31f (001), eb442080 (002), 3b753548 (003), 3056712c (004), 970b9680 (006), 4f7ea3a4 (008), 10e1954f (009) |
| **F-17** (URL normalisation in the contradiction test) | **OPEN — owner option** | D3; in this addendum only eb442080 (002) carries a `/judgment/judis/` locator variant; the other items recorded under both URL forms are outside these 32 entries |
| Final review R-01..R-12, RR-01..RR-05 | ACCEPT | C6-01 record |

## 2. Owner conditions on the v1 addendum (D4, D6, D8)

| Item | Status | Evidence |
| --- | --- | --- |
| D4 (uploader of archive.org rows) | DISCHARGED in r1; **corrected in r3** for 4acdb1a8 (review F-02: the ACQ-01 snapshot names an uploader account and file source 'original'); the other 14 ACQ-02-only rows re-checked, uploader unrecorded | r3 change log; C6_V1_CONDITIONS_DISCHARGE_2026-12-09.md |
| D6 (fresh identity check per entry) | DISCHARGED **by documentary record only**: C6V1PIC-01..31 (r1/r2) and the r3 re-read C6V1R3PIC-01..32 at ≥150 dpi exist and are cited, but the AUTH-LEDGER tool does not resolve them | C6_V1_IDENTITY_RECHECKS_R3_2026-12-09.csv; C6_V1_R3_TOOLS_CHANGE_PROPOSAL_2026-12-09.md |
| D8 (682afce5 not listed in later notes) | DISCHARGED in r1 in substance; **r3 records the R23 statement and that p.617 of 1d67bddd contradicts it**; whether this record is accepted in place of the condition the owner named is OPEN (decision F-06 below) | r3 682afce5 limitations |

## 3. Reviewer A (A1–A8) and reviewer B (F-01..F-20) on r2

| Item | r3 disposition |
| --- | --- |
| F-01 / A1 / A2 ledger form | Converted with `build_tranche1.to_entry()` (unmodified): C6_V1_R3_LEDGER_FORM_PROPOSED_2026-12-09.csv, notes file with carriers, basis, digests and entry-level check results. Proposal only |
| F-02 | Corrected (section 2) |
| F-03 (JUDIS blocks) | Stated per JUDIS entry |
| F-04 / F-05 | 4acdb1a8 and 7c12a7ec identities neutral; "(not an amendment)" UNVERIFIED/CONFLICT with cross-references |
| F-06 | Recorded; owner acceptance OPEN |
| F-07 | Rajbir copies have separate identities |
| F-08 / A5 | Re-read at ≥150 dpi with reader, date, re-hash, regions and PNG hashes; renders **not preserved**, regenerable with c6_v1_r3_render.py |
| F-09 | This register |
| F-10 / A6 / A7 | Case numbers, dates, signature appearances (with dates) and file-name-only numbers carried into the entries |
| F-11 | Provenance-only limitation on all 9 court entries; treatment pointers for Navjot and Dharamvir |
| F-12 | Four-byte prefixes recorded for 5 entries |
| F-13 | 138c1da0 justification corrected; born-digital note on 138c1da0 and 7c12a7ec |
| F-14 | 7c12a7ec sibling uploader note |
| F-15 / A4 | be619533 fresh check; "scan" contradiction and unchecked commencement recorded |
| F-16 | 29f6fa2c structure, spelling, completeness pointer and October 2026 upload recorded (pp.32-35 are Annexure-III) |
| F-17 (HF name match) | Correction note in the r3 record: the copy register has no HF path for any of the 10 HF-fetched entries; identity rests on the sha256 match |
| F-18 / A8 | CONFIRMED_WITH_DISCREPANCY used; 0e4b8e47 identity gives pp.214, 217; single-page scope stated where it applies |
| F-19 | OPEN owner decision (below) |
| F-20 | Stated: the reviewer and the checker are agents of the same family; all evidence here is agent-produced |

## 4. Owner decisions — affected entries and what each option does

Nothing below is chosen. Digests are the `L.entry_digest` value with owner_decision empty / APPROVED; they cover entry_id.

### P-D3 — are JUDIS database prints primary court copies?
Affects 001 ed7cf31f, 002 eb442080, 003 3b753548.
- **Keep PRIMARY_OFFICIAL_COURT_COPY** (as drafted): entries count as documented primary copies; the database blocks
  (CITATION/CITATOR/HEADNOTE on 001, 002) must be excluded from pinpoints.
- **NON_PRIMARY_OFFICIAL_COURT_RENDITION**: entries stay provenance-documented but do not create primary anchors.
  Alternative digests (owner empty): 001 `94fbd5ac…`, 002 `425e2239…`, 003 `a1c3c01f…`; both forms pass the entry-level checks.

### P-D2 — born-digital signed Gazette files
Affects 028 7c12a7ec, 029 138c1da0.
- **Keep PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE** (provisional): treats a typeset e-Gazette file held by an archive as a facsimile.
- **NON_PRIMARY_OFFICIAL_PUBLICATION_COPY**: no primary anchor until an official-host copy is obtained. Alternative digests:
  028 `8ea5fe42…`, 029 `5f7ffb2d…`; both forms pass.

### F-02 (C6-01) — affirmative-state L3 rule
Affects 003, 005, 011. Accepting the rule as drafted keeps these entries' first-class records as they are; tightening it would
demote the dependent records to leads and could move the entries to PARTIALLY_DOCUMENTED.

### F-10 (C6-01) — external image rows without a result field
Affects 001, 002, 003, 004, 006, 008, 009. Accepting keeps the anchors; requiring a result field would hold these anchors until
result-bearing checks are registered (see the tools-change proposal).

### F-17 (C6-01) — URL normalisation
Affects 002 here. Accepting treats the `/judgment/judis/` and other URL form as one locator; not accepting holds the entry for a
contradiction check.

### F-06 — substitute record for the 682afce5 condition
Affects 013 682afce5 (and the D8 status). Accepting the substitution closes D8 on the recorded contradiction; not accepting
leaves D8 open until the 1993 and 2003 notes are checked.

### F-19 — one version or split tranches
Affects all 32. **One version**: Gazette and Supreme Court entries proceed together (ids as here). **Split**: separate PRs,
entries renumbered per tranche, so **every entry_digest here changes** and must be recomputed.

## 5. Not done here
No ledger version, D-/R- record, manifest line or BIND line; no class changed; no AUTH-LEDGER tool modified; no HF write.
