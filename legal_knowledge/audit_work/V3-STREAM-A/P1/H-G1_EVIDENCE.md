# H-G1 evidence: P1 definitive inventory (Stream A, after WP-0 acceptance)

Prepared 2026-12-06 on `claude/v3-streamA-exec`. Authority:
- the owner's WP-0 acceptance and Stream A execution direction (2026-12-06);
- Codex's final independent verification (`ada59274`), conditions 7 and 8.

**Gate status: evidence submitted.** Independent review of merges and non-merges (Codex) is still open. No admission, reprocessing, OCR or HF write took place. The only network use was one pinned, read-only integrity read of our own private dataset (§4).

## 1. Files

| File | Content |
| --- | --- |
| `build_p1_inventory.py` | The deterministic builder. `--check` rebuilds in memory and compares bytes (governance rule 4) |
| `BINARY_REGISTER.jsonl` | 8,476 rows, one per unique binary: memberships, custody, P1 outcome, reason, target release |
| `OBSERVATION_REGISTER.jsonl` | 8,477 physical observations: 8,422 handover observations and 55 SA-F1 observations, each with its register and pinned locator |
| `LOCAL_DISPOSITION_RECONCILIATION.jsonl` | 1,965 local rows for SA-F2: both generations, the r2 access overlay, reason codes and the item-level review |
| `P1_INVENTORY_SUMMARY.json` | Input digests, output digests, balance checks, cross-tabs and named exceptions |
| `p1_pinned_read.py`, `P1_PINNED_READ.json` | The pinned read and byte verification of the HF-held additions |

Local items are identified only by digest and opaque inventory id. No local path, file name, title or text is committed.

## 2. Balance

| Check | Result |
| --- | --- |
| Handover identities + new SA-F1 binaries = unique binaries | 8,422 + 54 = 8,476 ✔ |
| SA-F1 physical observations | 55. The one C5 binary already in the union (a local exact copy, SA-F6) is linked, not double-counted ✔ |
| Every binary has exactly one P1 outcome | ✔ |
| Every binary has at least one observation | ✔ |
| Builder `--check` (byte reproducibility) | OK ✔ |

**Binaries by outcome:**

| Outcome | Binaries | Next step |
| --- | ---: | --- |
| MKR1_SERVED | 3,990 | Carried into the MKR-2 FULL state |
| MKR1_SERVED_NO_LEXICAL_PASSAGES | 5 | The Hindi Acts. Diagnosis and rectification in P2 |
| MKR1_EXCLUDED_SOURCE_DEFECT | 12 | Truncated DHC originals. MKR-3 (re-acquisition approved) |
| **MKR2_ADMISSION_CANDIDATE** | **2,477** | P2 / H-G2. Made up of C14 2,387, C13 60 and the C5 statutory subset 30 |
| HELD_ACCESS_MARKING_REVIEW | 3 | C13 items whose marking terms were found. Human check |
| HELD_PENDING_HOLD_REASON_REVIEW | 1 | C5 Entitlement Rules 2023. Kept held |
| PENDING_IDENTITY_RELEVANCE_RENDITION_LINK | 17 | The other C5 items, including the RA 1987 Ch. V extract. Reconciliation plan |
| RELEVANCE_REVIEW_REQUIRED | 7 | C12 Supreme Court items. Relevance is not inferred from file names or T1 signals |
| LOCAL_* | 1,964 | Local custody only (MKR-4+): 143 held, 932 new document, 698 identity unresolved, 159 non-relevant, 32 relevance unresolved |

**The C5 MKR-2 subset (30).** It is selected by source id:
- the primary Army Rules 1954 Gazette (42 knowledge-base anchors);
- the Army Rules amendment S.R.O.s;
- Army Act amendment Acts 19/1955, 13/1975 and 37/1992 (three binaries).

The Regulations for the Army Ch. V extract and the other C5 material stay in the reconciliation plan, as directed.

## 3. SA-F2 (Codex rule, condition 8)

| Item | Result |
| --- | --- |
| Identity set | The same 1,965 identities in all three inputs (27 Nov, 28 Nov and r2) |
| Baseline | 28 Nov LEGAL_IDENTITY_ASSESSMENT. Access status is overlaid from r2 |
| Generation differences | 301 |
| Held under r2 (kept) | **79**: 1 access marking, 71 + 7 unreadable or processing error. No review is applied to them |
| r2-cleared restoration candidates | **222**: 87 NEW, 123 NON_RELEVANT and 12 RELEVANCE_UNRESOLVED |
| Item-level review | Every one of the 222 was checked against five criteria and the result recorded per item: (R1) r2 screened with no marking and no hold reasons; (R2) the only flag added on 28 Nov is `ACCESS_SCREENING_INCOMPLETE`; (R3) no other evidence field changed; (R4) the 27 Nov record was processed without error; (R5) not marked restricted |
| Decisions | **222 RESTORE_27NOV_DISPOSITION, 0 kept.** No criterion failed |
| Reconciled local dispositions | IDENTITY_UNRESOLVED 840, NEW_DOCUMENT 932, NON_RELEVANT 159, RELEVANCE_UNRESOLVED 32, ACCESS_RESTRICTED 1, EXACT_DUPLICATE 1. Holds under r2: 143 |

The decisions are recorded engineering reviews (`RECORDED_ENGINEERING_REVIEW_NOT_ADMISSION`). They restore a disposition label only. They do not admit, transfer or publish anything. Local items remain local custody, and none is in MKR-2. Codex or the owner may countersign the item rows.

## 4. Pinned read (SA-F4)

See `P1_PINNED_READ.json`. Every HF-held addition was read at `f8a46dfa` into a new cache on the C: scratch allocation: originals, text and sidecars for the 2,505 binaries under MKR-2, hold or review outcomes. Each file was verified against its size and the pinned tree's object id. Each original was also verified against the sha256 in its content-addressed path. That byte-proves the 1,692 git-blob originals that were previously identified by path only.

## 5. Named exceptions

| Code | Count | Handling |
| --- | ---: | --- |
| C13_DOWNLOAD_PIN_MISMATCH | 2 | Two Army Rules post-2022 amendment downloads (`C13-G1-AR-POST2022-241268`, `-236757`) whose bytes differ from the locator's md5/size pin. Identity check at P2 before admission |
| LOCAL_COPY_OF_HF_HELD_BINARY | 1 | SA-F6. The C5 binary rule applies; the local copy is an alternate copy observation |

## 6. Still open for H-G1 closure

- Codex's independent review of merges and non-merges (the directive's H-G1 review).
- The 1,631 legacy path-only identities. They lie outside the binary population, have no trusted hash, and are reported in the handover. Their reconciliation is a P2 parallel task.
