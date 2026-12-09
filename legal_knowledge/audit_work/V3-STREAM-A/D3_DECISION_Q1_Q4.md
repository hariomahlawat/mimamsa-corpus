# D-3 successor: owner decisions Q1–Q4 (submitted 2026-12-09)

**Subject.** Prepared successor generation `CG-20261208-streama-c14-ef6a2cc9`.
- `GENERATION.json` sha256 `d8519308…`.
- Producer tool commit `169d43a7`.
- Branch `claude/v3-streamA-d3-successor`, tip `019c769c`.
- Predecessor `95dfc4c6` at HF `78d21136`.
- Full report: `D3/D3_SUCCESSOR_REPORT.md` on that branch, §11.

**What the successor does.** For the 113 WP-2 copies, G06 rule 2.0 binds the served page-OCR derivative. The native
derivative is retained, unserved, with its provenance. This addresses the producer side of Codex V3A-02.

**Consumer side (already on `claude/v3-streamA-exec`).** In the importer since `dfe9fae8`:
- IR-1 quarantines any served text that is not the effective G06 derivative.
- IR-2 scopes the image-OCR checks to eligible copies.

**Remaining V3A-02 work.** The binding checks at S4, S5, activation and the API are on branch
`claude/v3a-02-g06-binding`, which is in progress.

**What these decisions do not change.** None of them changes any text, admission or legal status. Page OCR stays:
- `text_reliability: not_assessed`;
- `quoting_permitted: false`;
- SEARCH_ONLY.

**Publication still needs:**
- these four answers;
- the HF write to branch `stream-a-mkr2` (never `main`), under the standing HF policy and verified by re-download;
- Codex's independent rerun.

## Q1. Revision scope: 113 or all 1,069 eligible copies?

Rule 2.0 G06 receipts were issued only where the binding changes (113). For the other 956 eligible copies, the rule
1.0 receipt already binds the derivative that rule 2.0 selects. `d3_successor_checks` verifies this for every eligible
copy.

| Option | Effect | Implications |
|---|---|---|
| **A. 113 only (as prepared)** | 113 revision-2 receipts. The 956 keep rule 1.0 receipts naming the same bytes. | No re-issue of unchanged decisions, consistent with D-4. A uniform guarantee does not rely on the rule label: IR-1 checks byte equality for every served copy, whatever the rule version. Readers see two rule versions. |
| B. All 1,069 | 956 more revision-2 receipts with identical bindings. | One rule label everywhere. It adds receipts and generation size, and re-runs WP-2-scale publication work for no change in served bytes. It also creates 956 "revisions" that change nothing, which weakens the meaning of a revision. |

**Recommendation: A.** The safety property Codex requires (the served bytes equal the G06-bound bytes) is enforced by
byte equality at the importer, and at further layers by the V3A-02 work, not by the rule label.

## Q2. Rule-set label

| Option | Implications |
|---|---|
| A. `c16-admission` 1.2 | Reads as a contract-wide C16 rule set. The contract code does not check it beyond the admission id, so the label would overstate contract ownership. |
| **B. A producer-scoped id** (e.g. `streama-route-b-admission` 1.2) | States truthfully that this is a Stream A producer rule set. No consumer change. Contract owners can later adopt it under a C16 name if they want. |

**Recommendation: B.** Contract owners should confirm, because the label is theirs to adopt.

## Q3. Contract minor for `predecessor_generations` / `producer_config`

`GENERATION.json` is a closed schema, so the D-4 predecessor pointer is held in the bound producer configuration.

| Option | Implications |
|---|---|
| A. No contract change | The pointer stays reachable only by fetching `producer_config/`. It works, but is less discoverable. |
| **B. Propose contract 2.2** (optional, additive fields; tracked with the R1 C canonical-pixel-hash proposal) | Backward compatible: 2.1 consumers ignore the fields. It needs a contract-owner decision and its own tests. It does not block D-3. |
| C. Change the closed 2.1 schema in place | Breaks the closed-schema guarantee and existing receipts. Not recommended. |

**Recommendation: B**, as a proposal only. D-3 publishes under 2.1 unchanged.

## Q4. Legal and technical review of rule 2.0

Rule 2.0 decides which derivative is served. It does not assert that the OCR text is accurate.

| Option | Implications |
|---|---|
| **A. Technical review now; legal review later** | Publish to the research branch with the existing fences: search-only, not quotable, `not_assessed`. Codex independently reruns the V3A-02 binding checks. Comprehensive acceptance stays withheld until Codex's disposition and a designated Legal Reviewer's review. Admin publication is not legal validation. |
| B. Hold publication until a legal reviewer is appointed | Safest on paper, but it leaves the served-derivative mismatch in the published predecessor (`95dfc4c6`), which V3A-02 says misleads. The Legal Reviewer designation is itself an open blocking decision. |

**Recommendation: A.** The successor fixes a binding defect. It does not widen what users may rely on.

## Owner answers (2026-12-09)

Q1 **A** (113 only) · Q2 **B** (`streama-route-b-admission` 1.2) · Q3 **B** (contract 2.2 proposal only; D-3
publishes under 2.1) · Q4 **A** (technical review now, legal later; research branch with search-only / not-quotable /
`not_assessed` fences).

Consequence: the prepared generation (`ef6a2cc9`, labelled `c16-admission` 1.2) is superseded before publication by a
regeneration under the producer-scoped label (`claude/v3-streamA-d3-successor-r2`). The HF write to `stream-a-mkr2`
follows its checks and the V3A-15 envelope pre-condition if a transport archive is used.

## Requested answers

Q1: A / B · Q2: A / B (and the exact id) · Q3: A / B / C · Q4: A / B.

On the answers, the coordinating session will:
- write the D-3 generation to HF `stream-a-mkr2`, verified by re-download at the pinned commit;
- record the HF commit in git;
- hand the exact pins to Codex.
