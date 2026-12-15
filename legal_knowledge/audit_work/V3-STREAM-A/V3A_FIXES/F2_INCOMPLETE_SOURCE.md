# V3A fix area F2_INCOMPLETE_SOURCE: V3A-03 (P1) and V3A-07 (P2)

Date: 2026-12-09. Branch `claude/v3a-03-incomplete-source`, base `e99a368a` (`claude/v3-streamA-exec`).
Commit: see the coordinator report (this file is part of that commit). Status of both findings: **fix and evidence
supplied; closure is Codex's disposition, not claimed here.** Nothing under `V3-INDEPENDENT-ASSURANCE/` was touched.

## 1. What changed

### V3A-03: incomplete sources are discovery-only on every surface

One decision, in the core model, read by every surface (`app/b1/src/Mimamsa.Core/Generation/SourceCompleteness.cs`,
`Models.cs`):

- `DocumentRecord.SourceIncomplete` is true when `source_copy.completeness` is `TRUNCATED_AT_SOURCE`, `UNOPENABLE` or
  any unrecognised value (fail closed), or the `source_integrity` axis is `TRUNCATED_AT_SOURCE` or `MISMATCH`.
  `NOT_CHECKED` and `COMPLETE` keep today's behaviour (neither is a legal-completeness claim).
- `QuotingPermitted` is no longer the stored derivative flag. It is `DerivativeQuotingPermitted && !SourceIncomplete`
  and has no setter. The 22 build-flagged copies carry `quoting_permitted=true` on their derivative; they are now
  refused whatever the derivative says. Every existing quoting gate therefore fails closed for them without per-route
  code: Studio quote and export, Commander excerpts, graph edge and assessment quotations, the text route, the detail
  route and the research UI copy gates.
- `WholeWorkInferencePermitted` is `!SourceIncomplete`. `QuoteRefusal` names the reason (`SOURCE_INCOMPLETE` or
  `OCR_TEXT`), so the OCR and incompleteness notices are no longer conflated.

Per surface (`app/b1/src/Mimamsa.Web/Api*.cs`, `wwwroot/assets/js/research.js`, `workspace.js`):

| Surface | Before | After |
| --- | --- | --- |
| Search snippet (`/api/search` passages and document summaries) | no completeness; `quoting_permitted` absent | passage `quotable=false`, `discovery_only=true`, `source_notice`; summary `source_completeness`, `quoting_permitted=false`, outcomes count withheld; UI chip "Discovery only" / "Incomplete at source" |
| Detail (`/api/documents/{id}`) | `quoting_permitted=true`; banner keyed on a raw field | `quoting_permitted=false`; `source_completeness` {state `INCOMPLETE_AT_SOURCE`, use `DISCOVERY_ONLY`, `quotation_permitted`, `whole_work_inference_permitted`, `quote_refusal`, notice, `complete_copies`}; candidate **outcomes withheld** (`outcomes=[]`, `outcomes_withheld`, notice); extractor quotations from incomplete source copies removed from candidate anchors (also on incoming edges); citation qualified |
| Text (`/api/documents/{id}/text`) | `derivative.quoting_permitted=true` | `false`, plus `source_completeness`; UI notice names the reason; text copied from the text view of an incomplete copy is suffixed with a discovery-only label |
| Citation (`/api/documents/{id}/citation`) | plain legal citation | legal text carries the qualifier ` [held copy incomplete at source: discovery only]` in the copied string itself; `quotation_permitted`, `completeness_note`, `source_completeness` |
| Cite resolution (`/api/cite`) | no quotation decision | `quotation_permitted` and `source_completeness` for the current copy (an earlier edition's completeness is not recorded, so `quotation_permitted=false` there) |
| Studio blocks and export (html, md) | quote of truncated text exported | quote refused with the incompleteness notice; citation qualified; `completeness_notice` rendered in both exports; complete copies unchanged |
| Commander (`/api/commander/domains/{id}`) | excerpt from truncated statute shown | excerpt withheld with the incompleteness notice; form search hits labelled `discovery_only` |
| Statutes relations | evidence quote not gated at all | gated on `QuotingPermitted`; `source_completeness` on the response; statute list carries `source_incomplete` |
| Graph edges / assessments | quote gated on OCR only | quote gate now includes incompleteness; `EvidenceAssessor.QualifyIncompleteSources` makes any finding resting on an incomplete copy, or an absence-based finding about an incomplete subject copy, `INSUFFICIENT_INFORMATION` with the reason, removes its quotations and adds a blocker |

Build side (`app/kbuild/mimamsa_kbuild/real_corpus.py`): a copy flagged `TRUNCATED` now also gets derivative
`quoting_permitted=false`, so newly built bundles no longer state the opposite of the app's decision. Existing bundles
(including `corrected-r3`) are corrected at serving time by the core rule above; they were not rebuilt.

**Copy links (linked, never merged).** The nine recovery links (`82ab8465`, `321810e0`, `684ca4cb`; HF `fc51640c` on
`stream-a-mkr2`) are not in this base and are not shipped in any bundle. Decision for how the app may surface them:

1. Transport: a signed `research/*copy_links.jsonl` report file in the release bundle. The importer already copies
   signed `research/*.jsonl` verbatim after its register check (`importer._research_files`), so no importer change is
   needed; the build has to add the file (open item below).
2. Admission (`GenerationStore.AttachCopyLink`): accepted only when the kind, relation `COMPLETE_COPY_OF_SAME_WORK` and
   automated verification `EXTRACTED_BYTE_AND_IDENTITY_CHECKED` are the known ones; `link_id` equals
   `<truncated sha>-><complete sha>`; the named truncated doc is loaded with that sha and is itself incomplete; the
   recorded byte-prefix and re-hash evidence is true and the complete copy's F-2 class `COMPLETE_TAIL`; and each target
   doc_id is loaded with the complete copy's sha, is not itself incomplete, and carries the identity basis (case number
   from text and date from metadata). Anything else is counted `COPY_LINK_REJECTED` and ignored.
3. Presentation: only inside the incomplete copy's `source_completeness.complete_copies`, and only when the target is
   visible to the request (eligible, not withdrawn, not boundary-excluded): "A complete copy of the same work is held:
   <title> (copy <sha12>)", with an "Open complete copy" button and the label that the link rests on automated byte and
   identity checks, not legal review.
4. Non-transfer: a link never changes either record. The incomplete copy keeps `quotation_permitted=false`,
   `whole_work_inference_permitted=false`, its own citation qualifier and withheld outcomes; the user quotes and cites
   the complete copy by opening it, under that copy's own decisions.

### V3A-07: the completeness classifier is conservative

`app/kbuild/mimamsa_kbuild/pdf_completeness.py` (rule text in the module docstring and `RULE`):

- A **revision end** is `startxref <offset> %%EOF`. A `%%EOF` without a preceding `startxref <n>` (for example inside an
  unterminated literal) is not a revision end. The tail is read after the last revision end, with whitespace **and PDF
  comments** skipped.
- New class `UNDETERMINED` for tails or files that cannot be classified either way: `%%EOF` markers but no revision end;
  a stray `%%EOF`; a keyword that does not continue as PDF syntax (`xref` followed by prose); or an empty tail whose
  final revision does not verify.
- `COMPLETE_TAIL` now needs: an empty tail; the final `startxref` offset pointing at an `xref` table whose subsections
  and in-use entries parse and point to the matching `<n> <g> obj` headers, followed by a trailer with `/Root` (or at an
  `/Type /XRef` stream object); every signature `/ByteRange` ending at a revision end; and MuPDF (accepted runtime only,
  PyMuPDF 1.26.6 / MuPDF 1.26.11, the producer's pin) opening without xref repair, with at least one page, loading every
  page and content stream. Another runtime or no MuPDF gives `UNDETERMINED`. A `/ByteRange` that runs past the file is
  `TRUNCATED`.
- It is documented in the module as deterministic for given bytes and runtime and **not** a legal-completeness oracle:
  `COMPLETE_TAIL` never sets v1 `COMPLETE` (records keep `NOT_CHECKED`).
- `real_corpus.convert_canonical` reports `UNDETERMINED` copies in `pdf_completeness_undetermined_not_flagged` without
  changing their records.

Deliberately **not** changed: the v1 contract enums and rules (no `UNDETERMINED` completeness value; no new contract
error for a truncated document with a quotable derivative, because existing signed bundles would then be refused at
import); the importer; the copy-link schema and generator (not in this base); `NOT_CHECKED` copies stay quotable;
browser-native selection in the PDF viewer text layer is not intercepted (as for OCR text; the banner labels it).

## 2. Tests

Commands (Python `<DATA>\venv\Scripts\python.exe -I`; .NET Release; SYN fixture site built by
`app/b1/build/build_fixture_site.py --out <DATA>/v3a-f2-syn`; this area's own disposable databases on the local test
cluster, created and dropped by `<SCRATCH>/run_dotnet.ps1`):

```
python -I -m pytest app/kbuild/tests/test_f2_truncation.py app/kbuild/tests/test_v3_sg1_alignment.py -q -p no:cacheprovider --basetemp <DATA>/v3a-f2-pytest/x
python -I -m pytest app/contract/tests -q -p no:cacheprovider --basetemp <DATA>/v3a-f2-pytest/c
dotnet test app/b1/tests/Mimamsa.Tests -c Release   # MIMAMSA_TEST_SITE, MIMAMSA_TEST_MAP, MIMAMSA_TEST_DB, MIMAMSA_TEST_PG_ADMIN, MIMAMSA_PG_BIN set
```

| Suite | Base `e99a368a` | This branch |
| --- | --- | --- |
| `test_f2_truncation.py` | 10 passed | 23 passed (13 new; 1 expectation changed, see below) |
| `test_f2_truncation.py` + `test_v3_sg1_alignment.py` | - | 30 passed |
| `app/contract/tests` (code unchanged) | 540 passed, 8 failed | 540 passed, 8 failed (same 8) |
| .NET `Mimamsa.Tests` (Release, with DB) | 644 passed, 2 failed of 646 | 675 passed, 2 failed of 677 (31 new tests, all pass) |

.NET detail on this branch: the full run was made twice. Run 1 had 10 failures and run 2 had 2. All were database
timeouts (`Npgsql ... The operation has timed out`) or timing assertions in activation and site-operation race tests.
The local test cluster is shared, so other sessions' load can cause these. Each failed test was re-run alone (filtered,
same build), and all passed: 43 of 43 after run 1 (with the 31 V3A-03 tests), and 20 of 20 after run 2
(`WorkspaceStudioTests`, `A_prune_racing_an_import_publish...` and `RR03`). None of the failing tests exercises the
changed code except the Studio notes route. That test (`AllNotesUpToTheCapAreListed`) failed only with an Npgsql
timeout and passed on re-run.

Pre-existing on the base (same command, base tree extracted with `git archive e99a368a`): the 8 contract failures are
Windows path-hazard and symlink tests in `test_bundle.py` (`OSError` creating such names on NTFS); the 2 .NET failures
are `C16IrSiteOperationTests.RR03_an_activation_pointer_switch_waits_while_an_import_publishes` (timing assertion) and
`SiteDatabaseInstallTests.Db_setup_hardening_probe_matrix_and_the_clone_only_copy_and_verify_migration` (Npgsql
timeout). Without the database variables the base run gives 557 passed, 89 failed (86 need `MIMAMSA_TEST_DB`).

**V3A-03 negative tests** (`app/b1/tests/Mimamsa.Tests/V3a03IncompleteSourceTests.cs`; SYN `J-REJECT-SHORT` is the
truncated copy, its derivative says `quoting_permitted=true`):

- Core: truncated copy not quotable / no whole-work inference although the derivative permits quoting; incompleteness
  rule theory (8 cases including unknown value and integrity-axis-only); citation qualifier; 13 rejected copy-link
  variants (relation, verification, kind, link id, sha, byte prefix, complete-copy class, missing text or date identity,
  target sha, target itself truncated, target not held, link from a complete copy); assessments resting on the
  incomplete copy become `INSUFFICIENT_INFORMATION` with quotations removed; absence findings on an incomplete subject
  are blocked.
- HTTP: snippet (`quotable=false`, `discovery_only`), document summary, detail (`quoting_permitted=false`,
  `DISCOVERY_ONLY`, outcomes empty, qualified citation), text route, citation route, cite resolution, Studio quote
  refused and citation qualified, html and md exports carry no incomplete text and carry the qualifier.

**Positive tests:** the complete copy `J-REJECT` stays quotable with an unqualified citation and inference permitted;
the complete `J-ALLOW` still shows its candidate outcomes; a verified copy link attaches, names the complete copy and
transfers nothing; complete copies' quotations are exported; OCR refusal is reported separately.

**V3A-07 tests** (`test_f2_truncation.py`): Codex's three cases on Codex's valid-PDF construction (comment then cut update
-> `TRUNCATED`; `%%EOF` inside an unterminated literal -> `TRUNCATED`, never `COMPLETE_TAIL`; `xref` followed by prose ->
`UNDETERMINED`); all three still open in PDFium; Codex's valid file -> `COMPLETE_TAIL`; `%%EOF` without `startxref`,
stray `%%EOF`, keyword tails; final xref that does not verify (bad startxref offset, entry not at its object, trailer
without `/Root`); `/ByteRange` beyond the file (`TRUNCATED`) or not at a revision end (`UNDETERMINED`); MuPDF runtime
outside the pin; a single-byte mutation sweep in which `COMPLETE_TAIL` only appears with verified structure; the
build's truncated derivative is not quotable. Changed expectation: padding that pushes `startxref` beyond the 1,024-byte
window (4,096 NULs; 2,400 whitespace bytes) was `COMPLETE_TAIL`; MuPDF has to repair such a file, so it is now
`UNDETERMINED` (padding within the window stays `COMPLETE_TAIL`).

## 3. Codex's adverse cases reproduced

`V3A_FIXES/F2_INCOMPLETE_SOURCE/codex_f2_cases.py <pdf_completeness.py>` rebuilds the cases dict of `codex_pdf_assurance_verify.py synthetic()` (read-only use of its
case bytes) and opens each with Poppler `pdfinfo`:

| Case | Base classifier | This branch | Poppler opens |
| --- | --- | --- | --- |
| valid | COMPLETE_TAIL | COMPLETE_TAIL | yes |
| truncated update | TRUNCATED | TRUNCATED | yes |
| truncated update after comment | **TRAILING_DATA** | TRUNCATED (INDIRECT_OBJECT 6 0) | yes |
| marker inside unterminated literal | **COMPLETE_TAIL** | TRUNCATED (INDIRECT_OBJECT 6 0) | yes |
| trailing ordinary data beginning `xref` | **TRUNCATED** | UNDETERMINED (XREF_KEYWORD_NOT_PDF_SYNTAX) | yes |

Focused real-file check (`V3A_FIXES/F2_INCOMPLETE_SOURCE/focused_real.py <base rule> <fixed rule> <S1 cache> <copy-link jsonl>`; read-only, 11 files from a local S1 cache, classes only printed): the nine linked truncated
originals stay `TRUNCATED` (same `follows`) and both complete copies (`ce55eaab`, `e1eafb46`) stay `COMPLETE_TAIL` with
the structural and MuPDF checks passing.

The V3A-03 adverse condition (truncated copy served with passages and quotable) is reproduced on the SYN fixture rather
than on the 22 real copies: the HTTP tests above exercise the same path (`TRUNCATED_AT_SOURCE` record, derivative
`quoting_permitted=true`).

## 4. Residual limits and open items

- **Corpus-scale effect of V3A-07 not measured.** Stricter `COMPLETE_TAIL` (xref entry offsets, `/Root`, MuPDF repair)
  will move some real PDFs that readers tolerate (slightly wrong xref offsets, 19-byte xref entries, padding) to
  `UNDETERMINED`. That only adds report rows; records are unchanged. Measuring it needs an S2 re-run over the selection
  (the MKR-1 full build's S2 converted 4,302 PDFs, 84,769 pages, about 1.96 GB of originals; one extra MuPDF open and
  content-stream read per PDF, estimated well under an hour of CPU on the build host, no extra disk beyond the report)
  and the coordinator's go-ahead.
- **Rule hash consumers.** `build_recovery_register.py` and `build_copy_links.py` record `rule_module_sha256`; a re-run
  with this module records a new hash, so `build_copy_links.py --check` will not reproduce the committed nine records
  byte for byte until they are regenerated. The copy-link schema's `f2.class` enum has no `UNDETERMINED`; the nine
  links' copies do not hit it, but the enum should be widened before the generator meets such a copy.
- **Copy links are not shipped.** No bundle contains `research/*copy_links.jsonl` yet; the app side is implemented and
  tested with a synthetic link. The build must add the signed file (and its restricted-register check passes through the
  importer) before users see any link. The app trusts the link file's recorded byte-prefix evidence (re-verified by the
  generator from bytes) and re-checks identities against its own verified records; it does not re-read both originals.
- **Fail-closed scope.** Only known-incomplete copies are refused. `NOT_CHECKED` (most of the corpus) and `UNDETERMINED`
  copies stay quotable: there is no evidence they are incomplete, and the v1 vocabulary has no value for "tail
  undetermined". Whether `UNDETERMINED` should also become discovery-only is an owner decision.
- **Native browser selection** in the PDF text layer is not intercepted; the text view adds a discovery-only label to
  copied text, and the banner states the rule.
- The `/api/cite` decision for an earlier edition's copy is `quotation_permitted=false` because its completeness is not
  recorded in the active generation.
- No full S0-S9 build, no HF write, no AUTH-LEDGER operation and no legal-authority change was made.
