# Exception accounting: federated view and reconciliation (proposal, 2026-12-14)

**What this is.** A proposal under the owner's progressive-release policy and Codex's "minimal exception accounting"
outline (`90a003d7`). It enforces nothing.

**What it does not change.** No register, gate, build or release. The signing HOLD stands.

## Tool

`exception_view/exception_view.py <build_dir> <private_out.json>` is read-only and uses no network. For one finished
build it:
1. builds one row per effective exclusion, from the build's own enforcing records:
   - S2 held copies;
   - the S2 MIML reconcile's restricted and ineligible sets;
   - aggregate-only counts where the build records no identities (S1 restricted-skipped, S5 G06 not-served);
2. cross-checks the records against each other:
   - `CONVERTED.held` equals `VALIDATION.held`;
   - the S8 signing reconcile equals S2;
3. reconciles every row against the delivered S7 surfaces:
   - `data/documents.jsonl`;
   - `corpus-v2/identities.jsonl`;
   - `corpus-v2/admissions.jsonl` (by `subject.doc_id`);
   - `originals/<sha256>`;
   - for the 9 held copies with complete copies elsewhere, that the complete copy is present.

The private view (identifiers, hashes and reason codes only, no wording) stays out of git. Its sha256 is printed with
the aggregate, so a release record can bind it.

**Two kinds of row.**
- **Release exclusions** (held copies, restricted items) must be absent from every serving surface. Otherwise the
  result is FAIL.
- **Public-comparison ineligibility** (`miml_public_eligibility`) decides whether a document may act as a public
  witness in the disclosure comparison set. That is not, by that rule alone, a release exclusion. These rows are
  reported as INFORMATIONAL with their served status and admission decisions.

## Result on the accepted Stage 1 build `B-20261210-mkr2e-0be2b74d` (read-only)

- **Release exclusions: 24 of 24 reconciled. Result PASS.** Private view sha256 `dd3753af…`.
  - 23 held copies: all held bytes are absent from `originals/`, and all 9 complete copies are present.
  - 1 restricted document: not served.
- **Public-comparison-ineligible: 35.**

  | Reason | Documents | Served |
  |---|---|---|
  | `access_marking` | 3 | **none** |
  | `c5_provenance_undocumented` | 31 | **all 31**, in `data/documents.jsonl`; no corpus-v2 admission record |
  | `host_not_allow_listed` | 1 | **yes**; corpus-v2 decisions `ADMITTED_AS_PRIMARY` and `HELD_RELEVANCE_UNRESOLVED` |

- **Aggregates.**
  - S1: 2 restricted items skipped before download among the reconcile inputs; 0 in the main layout.
  - S5: 0 G06 declared-unbound not served.

**For owner and Codex decision (not decided here).** Do the 31 served documents whose source copy is a C5
undocumented-provenance copy, and the one admitted document from a host not on the allow-list, fall under the
policy's "unverified" material to be isolated? Or are they acceptable as served with their limitation recorded?

**Related state, unchanged here.**
- The C6-01 provenance package and the P2 re-acquisition (byte-identical copies, ON_HOLD for reuse) bear on the 31.
- The Guwahati allow-listing confirmation bears on host eligibility.

## Proposed use (for review)

1. Run the tool on every candidate release and bind `private_view_sha256` and the aggregate into release evidence.
2. Leave any FAIL unresolved until it is resolved or formally withheld through an existing mechanism.
3. Review the INFORMATIONAL classes against the prior release.

**Limits.**
- Identities are reconciled by `doc_id` and source sha256 on the listed surfaces only.
- It does not scan derived text, the search index or graph surfaces for content. That stays with the Gate 5
  disclosure scan.
- The restricted-skipped counts at S1 have no identities in the build record.

## Owner decision (2026-12-14)

The question above, whether the 32 served public-comparison-ineligible documents stay served, was put to the owner.
The answer, in chat: **"Keep, note the limit"**.

**What the decision covers.**
- **Kept served, with the limitation recorded on each row:**
  - the 31 documents whose source copy is a C5 copy of undocumented provenance;
  - the 1 document from a host not on the allow-list.
- **The recorded limitation:** these documents cannot act as public comparison witnesses, and their source provenance or
  host eligibility is unresolved.
- **Not covered:** access-marked documents. The 3 in this build are not served.

**What it does not change.**
- the C6-01 provenance package;
- the P2 reuse decision;
- the Guwahati allow-listing;
- any register, gate, build, release, or the signing HOLD.

Resolving the provenance or allow-listing later would remove the limitation through the normal incremental route.

**The tool now encodes the decision.**
- **Served under a decided reason:** `SERVED_WITH_RECORDED_LIMITATION`, with the limitation text.
- **Served under any other reason:** `SERVED_WITHOUT_DECISION`, which fails the result.
- **Otherwise:** `NOT_SERVED`.

**Re-run on the Stage 1 build:**
- release exclusions: 24/24 reconciled;
- public comparison: 32 `SERVED_WITH_RECORDED_LIMITATION` and 3 `NOT_SERVED`;
- result: **PASS**;
- private view sha256: `243305e7…`.
