# Disclosure assurance record: historical findings and their disposition (15 Dec 2026)

**Purpose.** This record closes the disclosure findings raised between 6 and 15 December 2026, and states the basis for
closing each one. The concerns that are still open are tracked in one current register,
[`DISCLOSURE_AND_EVALUATION_REGISTER.md`](DISCLOSURE_AND_EVALUATION_REGISTER.md). Release documentation and risk
registers point here and no longer repeat these warnings.

**Owner policy (15 Dec 2026).**
- The GitHub repository is public **on purpose** (first recorded 11 Dec 2026).
- The project's use of publicly available legal source material is **intentional**.
- A finding that arises **only** from that public availability is closed **where redistribution is permitted**. This
  covers official Acts, rules, notifications and court judgments obtained from official public sources.
- Findings about copyright, personal data, credentials, restricted material or protected evaluation integrity stay
  open until they are actually resolved.

**Evidence is unchanged.** Nothing in this record rewrites Git history, edits, moves or deletes hash-pinned assurance
evidence, or changes the frozen RC-3 trees. The original findings stay where they are, cited by path. Where a dated
record still contains an old warning, this record supersedes it.

## 1. Findings closed

| Ref | Finding (source) | Disposition | Basis |
| --- | --- | --- | --- |
| H-1 | The GitHub repository is public (closure register, 11 Dec; housekeeping §8 preamble) | **CLOSED: intentional** | Owner policy above |
| H-2 | The `raw-data` branch holds raw source files in a public repository, while earlier text called it private (housekeeping §8 P6, D7) | **CLOSED: intentional** | The branch holds official Acts, rules, notifications and court judgments (15,736 files). A check of its file names found no manual, restricted or marked item. The only matches were case titles containing "Secretary". The README text already states that it is public. Whether to keep the branch is now ordinary housekeeping, not a disclosure question |
| H-3 | An advocate's contact details appear inside the text of a public judgment (housekeeping §8 P3, second part) | **CLOSED: public source** | The text is part of an officially published judgment, reproduced unchanged |
| H-4 | Absolute local paths (`E:\Mimamsa-Data`, `E:\Dot Net Web Development`), the name of the protected-evaluation folder, and credential **file names** appear in tracked files (housekeeping §8 P4) | **CLOSED: not a disclosure of protected content** | No credential value, protected content or user-profile path is exposed. User-profile paths are already redacted to `<user>`. Hash-pinned evidence stays as it is. New records use the placeholders `<REPO>`, `<DATA>`, `<BUILD>`, `<SCRATCH>`, `<user>` as standing practice |
| H-5 | Credentials in tracked files (housekeeping §8 P5) | **CLOSED: none live** | Only throwaway CI, proof-of-concept and test passwords appear. No `.env`, key or credential store is tracked. The `.der`/`.pem` files are public certificates. `.gitignore` hardening continues as engineering item R1.1 HK-2 |
| H-6 | Evaluation ground truth and holdout sets are tracked in a public repository (housekeeping §8 P1; R1.1 HK-4) | **CLOSED: reclassified** | Every tracked set is now classed as a **development benchmark**, not a blind holdout. See the register, §2. HK-4 is complete |
| H-7 | The first narrow manual-wording scan counted public statute, rule-form and judgment text as "manual" wording (`V3-FABLE/M_manual/DISCLOSURE_FINDINGS.md` §2 and §4) | **CLOSED: superseded** | The wide scan (`DISCLOSURE_ASSESSMENT_WIDE.md`) explained these runs by held public texts. Public law printed in the manual is not manual material |
| H-8 | A "CONFIDENTIAL" marking was reported in the Manual of Military Law files (`ACCESS_MARKING_EVIDENCE.md` §1) | **CLOSED: not a classification marking** | The word is the heading of a specimen form prescribed by Army Rules Appendix III. No cover, header or footer marking exists in any of the eight files |
| H-9 | 82 rule-R2 runs of manual commentary in 14 tracked files (`V3-C4/MIML_REMEDIATION_RECORD_2026-12-09.md`) | **CLOSED in the current tree** | Remediated by additive commit `f848806c`: 195 segments replaced by locators. Earlier copies remain in history; see the register's retained item R-1 |
| H-10 | Manual-derived paraphrase in the custody-pilot candidates and review files (`DISCLOSURE_FINDINGS.md` §3) | **CLOSED in the current tree** | Moved to the private store. Only hashes, topic labels and locators remain in Git. History is covered by R-1 |
| H-11 | Supreme Court texts taken from third-party SCR reproductions could carry reporter headnotes (`REFERRAL_C4_2026-12-08.md` §1) | **CLOSED: controlled** | The headnotes are cut off before use, and each cut line is recorded. Only the court's record of judgment is kept |
| H-12 | No commit-time guard against manual wording (Q18) | **CLOSED: control in place** | `tools/legal_audit/miml_disclosure_check.py` fails on any run of 40 words or more, with 11 tests (`V3-C4/Q5_Q18_DISCLOSURE.md`). The release gate (`miml-release-gate-5`) applies the same rule to release builds |
| H-13 | Release media: residue and disclosure scanning of the RC-3 package (`R1-RC3-MEDIA-*`) | **CLOSED for media**, Codex `ccbe356c` | The ONNX model weights are covered by authenticated provenance. The scan result `NOT_SCANNED_TOO_LARGE` is kept as recorded, and is not a pass |

## 2. Findings retained

Only concerns in the five retained categories stay open. Each is tracked in
[`DISCLOSURE_AND_EVALUATION_REGISTER.md`](DISCLOSURE_AND_EVALUATION_REGISTER.md) §1:

| Retained item | Category | Source finding |
| --- | --- | --- |
| R-1 | Copyright and restricted material | Manual-derived wording in Git history, plus unresolved occurrences in tracked files (P2, `DISCLOSURE_FINDINGS.md` §6, C4 round 2) |
| R-2 | Personal data | The owner's personal email address as the crawler contact (housekeeping §8 P3, first part) |
| R-3 | Copyright / permitted reuse | Ten re-acquired Gazette and India Code instruments held `ON_HOLD` (closure register, P2 of 10 Dec) |
| R-4 | Protected evaluation integrity | A standing control, not a breach: the protected R1 holdout and the 50-question golden question set must stay out of Git |

## 3. Original evidence, unchanged and still authoritative for its own date

- `docs/repository/HOUSEKEEPING_2026-12-15.md` §8 (the table P1–P6 is replaced there by a pointer to this record)
- `legal_knowledge/audit_work/V3-FABLE/M_manual/DISCLOSURE_FINDINGS.md`, `DISCLOSURE_ASSESSMENT_WIDE.md`,
  `ACCESS_MARKING_EVIDENCE.md`, `access_dispositions.csv`
- `legal_knowledge/audit_work/V3-C4/Q5_Q18_DISCLOSURE.md`, `MIML_REFERRAL_DECISION_2026-12-09.md`,
  `MIML_REMEDIATION_RECORD_2026-12-09.md`
- `legal_knowledge/audit_work/V3-STREAM-A/MIML_DISCLOSURE/` and `CLOSURE_REGISTER.md`
- `legal_knowledge/audit_work/V3-INDEPENDENT-ASSURANCE/R1-RC3-*`
