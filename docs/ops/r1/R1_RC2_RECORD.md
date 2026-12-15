# Release 1 candidate record (RC-2, 15 Dec 2026): development-signed, not a production release

RC-2 = the frozen RC-1 baseline (tags `r1-rc1-app`, `r1-rc1-corpus`) + the corrective engineering cycle that followed
Fable's browser product evaluation. **The corpus is unchanged**: it is the same generation, not rebuilt. Production signing
is on HOLD. The package identity is recorded outside the package (`<SCRATCH>\r1-rc\RC2_PACKAGE.json`).

## 1. Components

| Component | Identity |
| --- | --- |
| Corpus generation | `R16-mkr2g-0be2b74d-20261215-21b41146`, unchanged from RC-1 (S9 VERIFIED; import 5,138 verified, refused []) |
| Application | `claude/r1-ai-research`, the commit that contains this file (RC-1 was acdc424e) |
| Local model | Qwen3 1.7B ONNX CPU int4, unchanged |

## 2. Changes since RC-1

All entries are in `R1_DEFECT_REGISTER.md`, with evidence.

**Search**
- "Army Rule N" resolves to the Army Rules (PE-01).
- AFT orders are no longer statutes (PE-28).
- Internal labels are removed from titles; the untitled-record fallback is fixed (PE-09).
- The example in the search box is a held case (PE-02).

**Ask**
- When no instrument is named, statute provisions and plain results alternate, and service law comes before the general
  criminal codes. Service and procedure cues are added (PE-11, PE-12, PE-13, R1-D006).
- A visible notice appears when the model did not rank the passages.
- Instruments named but not held are reported (PE-14).
- Esc cancels a running question (PE-18).

**Statutes**
- A Rule is labelled "Rule"; the notes are folded.
- The rule text is on the first screen at 1366 and 1024 px (PE-24, PE-29, PE-31).

**Other screens**
- Search filter panel: it no longer covers the results (PE-10).
- Commander: discovery excerpts appear under the Ask rule (PE-33).
- Studio: fixes to dates and the empty-title message (PE-34).
- Wording: a pass over all screens (PE-30).

## 3. Verification for RC-2

| Check | Result |
| --- | --- |
| Focused unit tests: ResearchAgent, Provision, SearchService, Statute, Identifier, Core, Site, C14Search, Commander, R1Evaluation | 239 of 239 (the fixture site is built from the dev fixture, not a holdout) |
| Search API on the candidate corpus | the PE-01 and PE-02 queries resolve; the Statutes list shows 108 instruments, none of them tribunal orders or carrying internal codes |
| Ask API on the candidate corpus (3 of Fable's failing questions, each run once) | the AFT writ question returns Maj Gen Shri Kant Sharma, the AFT Act and Balwant Singh v AFT; the red-ink question returns the Army Act, Amarendra Kumar Pandey and Narain Singh; the Coast Guard question gives "Not in this library: Coast Guard Act" |
| Browser on the head build (1366 and 1024 px) | rule 180 is on the first screen; the filter column no longer covers results; Commander shows discovery excerpts; the Studio empty-title message appears |
| Package | built and verified (see RC2_PACKAGE.json) |
| Fable's re-test of the corrected workflows | see the register addendum |
| Restore, rollback and backup journey | not re-run: RC-2 changes no storage, import or restore code (RC-1: 133 of 133) |

## 4. Not verified, and open decisions

Unchanged from RC-1, with one exception: the install rehearsal is now **DQ-1**, an outstanding deployment qualification
by owner decision, because no separate host exists. Production signing remains on HOLD.

## RC-3 (supersedes RC-2 as the current candidate, 15 Dec 2026)

- **What it is:** RC-2 plus the corrections from Fable's RC-2 re-test. The register's "Fable RC-2 re-test and RC-3
  corrections" section lists them with evidence.
- **Build:** app `13767a33`, package `pkg-13767a33` (339 files, SHA256SUMS
  `410dd38d6db66add755608c2703076aa23b5680919cc720e3ca8178b68531178`, verify ok).
- **Corpus:** unchanged.
- **Tests:** 239 of 239 focused tests.
- **Real-corpus checks** (API and browser, on the RC-3 package):
  - Q08 now leads with the AFT Act and Maj Gen Shri Kant Sharma, with no BNSS;
  - a question that names a criminal code keeps the code material;
  - PE-25 no longer overlaps at 1366 px with the search column open.

Later commits change documentation only.
