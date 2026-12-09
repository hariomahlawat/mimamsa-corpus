# Owner decision paper: authentication-ledger items A1–A7 (DRAFT)

Date: 2026-12-10. Prepared by an agent (Claude Opus 5.5, read-only analysis). **This paper decides nothing.** Every
"Recommendation" below is the preparer's view for the owner, not a decision, not authentication, and not legal approval.
AUTH-LEDGER stays at version 0. No file in the repository was edited to prepare it.

Owner direction (2026-12-10): "Keep AUTH-LEDGER at v0. Do not allow outstanding authentication-ledger decisions to block
unrelated engineering. Prepare a separate decision paper for A1–A7 … A8 remains a personal owner action."
(Recorded at `legal_knowledge/audit_work/V3-STREAM-A/CLOSURE_REGISTER.md:168-169`.)

## 0. Sources and citation key

Package: the C6-01 v1 addendum r3 at commit `a52369fc`, read-only checkout at `<SCRATCH>/c6r3-a52369fc`.
All paths below are repository-relative; `file:N` means line N of that file at `a52369fc` (or, for the V3-STREAM-A files,
in the current worktree).

| Abbrev. | Repository path |
| --- | --- |
| DIGEST | `legal_knowledge/audit_work/V3-STREAM-A/OWNER_DECISIONS_PENDING_2026-12-10.md` |
| CR | `legal_knowledge/audit_work/V3-C4/C6_V1_CONDITION_REGISTER_2026-12-09.md` |
| R3REC | `legal_knowledge/audit_work/V3-C4/C6_V1_R3_RECORD_2026-12-09.md` |
| R3 | `legal_knowledge/audit_work/V3-C4/C6_V1_ADDENDUM_R3_DRAFT_2026-12-09.csv` (row N = line N; one entry per line, lines 2-33) |
| LFN | `legal_knowledge/audit_work/V3-C4/C6_V1_R3_LEDGER_FORM_NOTES_2026-12-09.csv` |
| TCP | `legal_knowledge/audit_work/V3-C4/C6_V1_R3_TOOLS_CHANGE_PROPOSAL_2026-12-09.md` |
| OD | `legal_knowledge/audit_work/V3-C4/OWNER_DECISION_C6-01_V1_ADDENDUM_2026-12-09.md` |
| ORC | `legal_knowledge/audit_work/V3-C4/OWNER_RECONFIRMATION_C6-01_R2_2026-12-09.md` |
| CDIS | `legal_knowledge/audit_work/V3-C4/C6_V1_CONDITIONS_DISCHARGE_2026-12-09.md` |
| RDP | `legal_knowledge/audit_work/AUTH-LEDGER/RULE_DECISION_PACK.md` |
| RDPD | `legal_knowledge/audit_work/AUTH-LEDGER/RULE_DECISION_PACK_data.json` |
| PO | `legal_knowledge/audit_work/AUTH-LEDGER/POLICY_OPTIONS.md` |
| AC | `legal_knowledge/audit_work/AUTH-LEDGER/APPROVAL_CONTROLS.md` |
| DREC | `legal_knowledge/audit_work/AUTH-LEDGER/decisions/README.md` |
| TR | `legal_knowledge/audit_work/AUTH-LEDGER/tranches/README.md` |
| T1F | `legal_knowledge/audit_work/AUTH-LEDGER/tranches/T1-GAZETTE/TRANCHE1_FINDINGS.md` |
| T1SR | `legal_knowledge/audit_work/AUTH-LEDGER/tranches/T1-GAZETTE/tranche1_source_register.csv` |
| T2P | `legal_knowledge/audit_work/AUTH-LEDGER/tranches/T2-SUPREME-COURT/EVIDENCE_REVIEW_PLAN.md` |
| D3V | `legal_knowledge/audit_work/C6-01-PROVENANCE/reports/D3_INDEPENDENT_VERIFICATION.md` |
| FR1 | `legal_knowledge/audit_work/C6-01-PROVENANCE/review/fable_review_a165b0f3.md` |
| JCA | `legal_knowledge/audit_work/C8-EVIDENCE/SC-T2/JUDIS_CLASSIFICATION_ANALYSIS.md` |
| BDF | `legal_knowledge/audit_work/C8-EVIDENCE/GAZETTE-T1/BORN_DIGITAL_FINDINGS.md` |
| C9M | `legal_knowledge/audit_work/C9-LEGAL-EVIDENCE/DECISION_MATRIX_C9.md` |
| JPD | `legal_knowledge/audit_work/C9-EVIDENCE-CLEAN/SC-C9/JUDIS_POLICY_DECISION.md` |
| ES | `docs/legal-audit/EVIDENCE_STANDARD.md` |
| SAP | `docs/legal-audit/SOURCE_AUTHORITY_POLICY.md` |

### Status facts common to all seven items
- r3 is committed as `a52369fc`; its LF hash is `37498904abbe…0c12b0`; the ledger-form conversion is `1f26300d…b9b8`, with 32
  entries AL-v0001-001..032 and `owner_decision` empty (R3REC:10, 13, 38-48; DIGEST:13-16).
- The independent review of r2 (`baa6c29b…`) was ACCEPT_WITH_CONDITIONS, conditions **not** discharged (DIGEST:11; R3REC:3-4).
- Every class in r3 is as in r2; P-D2, P-D3, F-02, F-10, F-17, F-06 and F-19 are open (R3REC:103-104; CR:4, 56-91).
- The owner's intent records are pinned to v1 bytes `2e5779f0…` (OD:19) and r2 bytes `baa6c29b…` (ORC:21-27). "Any change to
  the file's bytes needs a fresh decision" (OD:25); "Changing entry bytes needs the owner to re-confirm the revised file by
  its sha256" (OD:49). No re-confirmation of the r3 bytes `37498904…` is recorded in the package or in DIGEST.
- Any adopted rule option is built as **rule version 2**, in its own PR with an independent review (RDP:3, 103; PO:3).
- Entry digests include `entry_id`; a split renumbers entries and changes every digest (R3REC:47-48; CR:89-91).
- D6 is documentary only: the ledger tool rejects both V3-C4 identity-check files and passes each entry on an older
  reference (TCP:9-17; LFN column `identity_refs_not_resolved_by_ledger_tool`).

### The 32 entries (identity as recorded in r3; class as drafted)
| AL id | sha8 | R3 line | Source id | Identity (title only) | Drafted class | Crosswalk effect alone |
| --- | --- | --- | --- | --- | --- | --- |
| 001 | ed7cf31f | 2 | C5-SRC-J-SC-1987-RANJIT-THAKUR | Ranjit Thakur v Union of India, SC 15-10-1987, JUDIS database print, 9 pp | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-1987-R01 → EXACT_ANCHOR |
| 002 | eb442080 | 3 | C5-SRC-J-SC-1990-SN-MUKHERJEE | S N Mukherjee v Union of India, SC 28-08-1990, JUDIS database print, 23 pp | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-1990-N02 → EXACT_ANCHOR |
| 003 | 3b753548 | 4 | C5-SRC-J-SC-2005-NAVJOT | State (NCT of Delhi) v Navjot Sandhu, Crl.A. 373-375/2004 etc., SC 04-08-2005, JUDIS database print, 107 pp | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-2005-L01 → EXACT_ANCHOR |
| 004 | 3056712c | 5 | C5-SRC-J-SC-2013-DHARAMVIR | Dharamvir Singh v Union of India, C.A. 4949/2013, SC 02-07-2013, court-layout copy | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-2013-N08 → EXACT_ANCHOR |
| 005 | 6b495f14 | 6 | C5-SRC-J-SC-2015-RAJBIR | Union of India v Rajbir Singh, C.A. 2904/2011 etc., SC 13-02-2015, plain-text rendition with ROP | NON_PRIMARY_OFFICIAL_COURT_RENDITION | none |
| 006 | 970b9680 | 7 | C5-SRC-J-SC-2015-RAJBIR | Union of India v Rajbir Singh, C.A. 2904/2011 with 2905/2011, SC 13-02-2015, court-layout copy | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-2015-N09 → EXACT_ANCHOR |
| 007 | 3c50cdb7 | 8 | C5-SRC-J-SC-2019-NS-YADAV | Ex Cfn Narsingh Yadav v Union of India, C.A. 7672/2019, SC 03-10-2019 | PRIMARY_OFFICIAL_COURT_COPY | none |
| 008 | 4f7ea3a4 | 9 | C5-SRC-J-SC-2026-GIRISH-FEB | Union of India v Sgt Girish Kumar, 2026 INSC 149, SC 12-02-2026 | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-2026-007 → EXACT_ANCHOR |
| 009 | 10e1954f | 10 | C5-SRC-J-SC-2026-MULLIKOTE | Union of India v Balakrishnan Mullikote, 2026 INSC 286 (marked CORRECTED), SC 24-03-2026 | PRIMARY_OFFICIAL_COURT_COPY | DCLR-SC-2026-N16 → EXACT_ANCHOR |
| 010 | b76bf4aa | 11 | C5-SRC-P0-AR-AMD-AR-007 | Army Rules amendment Gazette, S.R.O. 1 (1961-12-22), Pt II-S4, 06-01-1962 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 011 | 4acdb1a8 | 12 | C5-SRC-P0-AR-AMD-AR-008 | r.188(e) declaration Gazette, S.R.O. 34 (1963-01-05), Pt II-S4, 19-01-1963 (identity and amendment status UNVERIFIED/CONFLICT) | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 012 | cce0d06e | 13 | C5-SRC-P0-AR-AMD-AR-009 | S.R.O. 126 (1964-03-12), 28-03-1964 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 013 | 682afce5 | 14 | C5-SRC-P0-AR-AMD-AR-010 | S.R.O. 116 (1965-03-27), 10-04-1965 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 014 | be7fefc9 | 15 | C5-SRC-P0-AR-AMD-AR-011 | S.R.O. 215 (1965-06-17), 03-07-1965 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 015 | 5126efa2 | 16 | C5-SRC-P0-AR-AMD-AR-014 | S.R.O. 5 (1968-12-23), 11-01-1969 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 016 | 7edc4de1 | 17 | C5-SRC-P0-AR-AMD-AR-016 | S.R.O. 188 (1979-06-04), 28-07-1979 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 017 | d283767e | 18 | C5-SRC-P0-AR-AMD-AR-017 | S.R.O. 246 (1982-10-12), 13-11-1982 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 018 | dd6978db | 19 | C5-SRC-P0-AR-AMD-AR-018 | S.R.O. 44 (1985-01-24), 16-02-1985 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 019 | d8ce1958 | 20 | C5-SRC-P0-AR-AMD-AR-019 | S.R.O. 55 (1985-02-22), 09-03-1985 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 020 | 225f624b | 21 | C5-SRC-P0-AR-AMD-AR-020 | corrigendum S.R.O. 68 (1985-04-01), 20-04-1985 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 021 | 972e5aa1 | 22 | C5-SRC-P0-AR-AMD-AR-021 | S.R.O. 278 (1985-11-29), 28-12-1985 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 022 | eaa233f8 | 23 | C5-SRC-P0-AR-AMD-AR-022 | S.R.O. 169 (1987-05-15), 30-05-1987 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 023 | 4392f326 | 24 | C5-SRC-P0-AR-AMD-AR-023 | S.R.O. 302 (1987-09-18), 10-10-1987 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 024 | 1d67bddd | 25 | C5-SRC-P0-AR-AMD-AR-024 | S.R.O. 216 (1988-08-30), 17-09-1988 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 025 | 31fedb68 | 26 | C5-SRC-P0-AR-AMD-AR-025 | S.R.O. 332 (1989-09-26), 02-12-1989 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 026 | 0e4b8e47 | 27 | C5-SRC-P0-AR-AMD-AR-026+AR-027 | S.R.O. 44 (1991-02-01) and S.R.O. 61 (1991-02-07), 23-02-1991 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 027 | dc67b628 | 28 | C5-SRC-P0-AR-AMD-AR-028 | S.R.O. 235 (1991-10-01), 09-11-1991 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE | none |
| 028 | 7c12a7ec | 29 | C5-SRC-P0-AR-AMD-AR-033 | r.188(e) declaration Gazette, S.R.O. 2(E) (2018-02-20), Extraordinary No.02 (amendment status UNVERIFIED/CONFLICT) | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE (provisional) | none |
| 029 | 138c1da0 | 30 | C5-SRC-P0-AR-AMD-AR-034 | S.R.O. 17(E) (2019-12-28), Extraordinary No.13 | PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE (provisional) | none |
| 030 | 2bdab5b7 | 31 | C5-SRC-P0-AR-AMD-AR-035 | S.R.O. 6(E) (2022-06-06), Extraordinary No.06 (archive derivative) | NON_PRIMARY_OFFICIAL_PUBLICATION_COPY | none |
| 031 | be619533 | 32 | C5-SRC-P0-TRA-2026 | Tribunals Reforms Act, 2026 (No. 17 of 2026), Gazette Extraordinary Pt II s.1 No.31 | NON_PRIMARY_OFFICIAL_PUBLICATION_COPY | none |
| 032 | 29f6fa2c | 33 | C5-SRC-P1-ER-2023-HELD-13MB | MoD/DESW letter F.No.16(3)/2023/D(Pen/Pol)/Vol-II, 21.09.2023, with Entitlement Rules-2023 (held 13 MB copy) | NON_PRIMARY_OFFICIAL_PUBLICATION_COPY | none |

Classes, carriers and digests: R3REC:53-86. Crosswalk effects: R3 column `crosswalk_effect_this_entry_alone`. All Gazette
rows above are Army Rules instruments in Pt II-S4 (R3:11-30). The 7 anchor-creating entries are 001, 002, 003, 004, 006,
008, 009 (RDP:42; CR:20).

### Downstream items referred to below
- **R-v0001**: the addendum-specific independent review; it must name every entry as `entry_id=sha256:entry_digest` and,
  if ACCEPT_WITH_CONDITIONS, carry `conditions_status: DISCHARGED` (DREC:15-23, 25-27; AC:18). It therefore has to be issued
  against the final entry bytes and numbering.
- **D-v0001**: the owner decision record, written by a person (DREC:6-14; ORC:9).
- **BIND**: the line that activates a version after a reviewed two-parent merge; until then the version is
  `PENDING_REPOSITORY_BINDING` (AC:40-47). "Only the last line may be an unbound entry version" (AC:49), so versions are bound
  one after another.
- **C4 r4**: after the BIND line, an additive C4 r4 citing `C6-ADD-v1-31fedb68` and `C6-ADD-v1-be7fefc9`; projected effect
  VERIFIED matches 505→525, rows 51/94→64/81 (OD:53; ORC:42). Both entries are Gazette tranche 1A rows T1-16 and T1-05
  (T1SR rows T1-05, T1-16).

---

## A1. P-D3: are JUDIS database prints primary court copies?

**Question.** Should a JUDIS typed-text database rendition served from a Supreme Court host be classed as the court's own
judgment copy (primary), as a court-system rendition (non-primary), or as primary for identity only with anchors limited to
judgment text? (RDP:102; JPD:15.)

### Rule text alternatives
Option labels follow JPD:40-83 and C9M:24. Wording is drafted for this paper from those sources.

- **A1-a (as drafted in r3).**
  > "P-D3(a): A JUDIS typed-text database rendition served from an `api.sci.gov.in` `/jonew/judis/` or `/judgment/judis/`
  > path, with a recorded sha256 equal to the held bytes, is classed PRIMARY_OFFICIAL_COURT_COPY. Database matter
  > (CITATION, CITATOR INFO, ACT, HEADNOTE, cases referred) before the 'JUDGMENT:' marker is not judgment text and must be
  > excluded from pinpoints."
- **A1-b (conservative, fail-closed).**
  > "P-D3(b): A JUDIS typed-text database rendition is classed NON_PRIMARY_OFFICIAL_COURT_RENDITION (fidelity class
  > COURT_SYSTEM_RENDITION). It documents provenance and identity but creates no primary anchor. The rule applies to every
  > such rendition alike; re-classing an existing baseline row is a separate, reviewed ledger transaction taken only after
  > decision O-5."
- **A1-c (scoped primary; needs rule version 2).**
  > "P-D3(c): A JUDIS typed-text rendition is primary for identity only. Under rule version 2 its entry carries `anchor_scope`
  > and `excluded_ranges`; pinpoints inside excluded ranges are refused; no anchor is created where a later order in the same
  > case is known but not held; the case record must carry the printed date and case number; a per-copy defect register is
  > shown with any quotation; and the anchor-creating entry needs a CONFIRMED identity check under P-B. Until rule version 2
  > is bound, no JUDIS rendition is added or demoted."

### Affected source identities
- `ed7cf31f` (AL-001): Ranjit Thakur v Union of India, SC 15-10-1987, JUDIS print, 9 pp (R3:2).
- `eb442080` (AL-002): S N Mukherjee v Union of India, SC 28-08-1990, JUDIS print, 23 pp (R3:3).
- `3b753548` (AL-003): State (NCT of Delhi) v Navjot Sandhu, SC 04-08-2005, JUDIS print, 107 pp (R3:4).
- Outside the 32, but bound by the same principle: PPS Bedi (1982), `211dbaf4`, already PRIMARY_OFFICIAL_COURT_COPY in the
  frozen Cycle 4 register and one of the 6 exact anchors at v0 (JPD:10).
- Not affected: Dharamvir `3056712c` and Rajbir C1 `970b9680` are served from `/jonew/judis/` paths but are court-layout PDFs;
  P-D3 concerns only the typed-text profile (JCA:22-27; JPD:16).

Facts recorded: no signature block, no date block, database field labels, URL header, JUDIS watermark, re-keyed text;
headnote matter on pp.1-3 of the 1987 and 1990 files; Navjot has database fields but no headnote on p.1; continuous
law-report pagination in the 1987 and 1990 files (an inference of keying from a law report, not established) (JCA:8-20,
29-43). Rule 1 cannot tell the options apart: `strength.COURT_PATH` accepts both path shapes and `fidelity_issue` is skipped
for court copies (JCA:54; JPD:29-35).

### Implications
| | A1-a | A1-b | A1-c |
| --- | --- | --- | --- |
| Class change | none (stays PRIMARY_OFFICIAL_COURT_COPY) | 001, 002, 003 → NON_PRIMARY_OFFICIAL_COURT_RENDITION; alternative digests already computed: 001 `94fbd5ac…`, 002 `425e2239…`, 003 `a1c3c01f…`; both forms pass entry-level checks (CR:64-65; LFN:2-4) | none possible under rule 1 (JPD:67-68); entries not added until rule 2 |
| Anchors | DCLR-SC-1987-R01, -1990-N02, -2005-L01 become EXACT_ANCHOR; joint count 6 → 13 with all 8 SC candidates (JPD:41-45; JCA:49-50) | those 3 stay PARTIAL_MATCH; 6 → 9 with the other 5 SC candidates (JPD:57-60) | proxies 12 or 10 (JPD:69-71); in practice 0 new JUDIS anchors until rule 2 |
| Downstream | SC tranche can proceed after A4 is met; no rule-2 work | SC tranche can proceed for the 3 as non-primary; the 3 sources still show "provenance undocumented" (a `derive_holding` artefact, JPD:64); a consistent demotion of PPS Bedi can only record it as AUTHENTICATION_PENDING under rule 1 (JPD:61-63) | needs a rule-2 PR with 8 elements (JPD:72-83); the 3 entries are WITHHELD from any earlier version |
| Reversibility | an approved, bound primary can be undone only by a staged CORRECTION/WITHDRAW (AC:53); O-5 undecided | promotion later by a CORRECTION to a scoped class (JPD:103-106) | fully reversible until rule 2 is bound |
| Risk | headnote or editorial text quoted as judgment text; Ranjit anchor ignores a known later order of 10.8.88 that is not held; rendition defects ("3.?.1986", `\005`) carried into anchored text; Navjot anchor attaches to a citation lead without date or case number (JPD:46-50) | three historically important judgments have no primary anchor; asymmetry with PPS Bedi unless it is also demoted (JPD:65, 99) | delay; rule-2 build cost |

Effect on R-v0001 / D-v0001: the r2 review conditions include P-D3 as open (CR:60-65); R-v0001 cannot record
`conditions_status: DISCHARGED` for these three entries until a class is chosen. A1 does not affect the Gazette entries
or C4 r4.

### Recommendation (not a decision)
**A1-c as the end state; in the interim, WITHHOLD (not reject) `ed7cf31f`, `eb442080` and `3b753548` from the first ledger
version, and keep PPS Bedi unchanged with a recorded limitation.** This matches the C9 preparer's recommendation (JPD:85-108;
C9M:24). Reasons:
- ES "Authority and identity" item 2 (ES:13) calls for "official signed/issued full decision PDFs or reliable official
  archives"; these files are not the signed layout and their fidelity is unmeasured (JCA:31-42).
- SAP "Governing distinction" (SAP:5-12): legal authority is not the hosting website; the court host proves dissemination,
  not fidelity (JPD:21-23).
- SAP "Conflict resolution checklist" item 7 (SAP:52) and ES "Explicit blockers" (ES:23): incomplete evidence stays
  unresolved rather than promoted.
- A1-a is not recommended (JPD:108). If the owner prefers a decision that lets the SC tranche move without rule 2, **A1-b**
  is the fail-closed choice; take any PPS Bedi demotion only after O-5 (JPD:102-106).

Evidence that would change this: a registry statement or JUDIS documentation; a certified or court-layout copy of any of the
four; for Navjot, a VERIFIED retrieval record and corrected case record (JCA:56-61; JPD:110-114).

---

## A2. P-D2: are born-digital signed e-Gazettes primary?

**Question.** Should a born-digital e-Gazette file held from archive.org, whose embedded signature byte range spans the file
but whose signature is not validated, be classed as a primary Gazette copy? (RDP:101; PO:52, 62.)

### Rule text alternatives
- **A2-a (as drafted; the pack's recommendation).** Wording from PO:52, 62 and RDP:89, 101:
  > "P-D2(a): A born-digital e-Gazette file whose embedded signature byte range spans the file except /Contents
  > (BORN_DIGITAL_SIGNED_RANGE_SPANS_FILE) stays PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE provisionally, without cryptographic
  > validation, with the limitation 'signature not validated' on every such entry, until offline signature validation with
  > trust evidence is available."
- **A2-b (conservative, fail-closed).**
  > "P-D2(b): A born-digital e-Gazette file held from a non-official host is NON_PRIMARY_OFFICIAL_PUBLICATION_COPY. It
  > documents provenance and identity but creates no primary anchor until a copy from the official host (egazette.gov.in) is
  > obtained with a retrieval record, or its signature is validated offline against a pinned trust anchor with a reviewed
  > validator. Promotion is by a reviewed CORRECTION."
- **A2-c (split by signature result; C9 P-D2/P-D2a).** Wording from C9M:21-22 and BDF:59-78:
  > "P-D2(c): (i) A spanning-range born-digital file whose CMS integrity check passes is primary provisionally, with the
  > limitation 'CMS integrity only; certificate chain, trust anchor, signing-time and revocation not validated'. (ii) A file
  > whose embedded signature value fails the CMS check (BORN_DIGITAL_SIGNATURE_FAILS) is non-primary and is not approved
  > until an independent copy or issuer evidence explains the failure, or the owner explicitly accepts the failure as a
  > recorded limitation."

### Affected source identities
- `7c12a7ec` (AL-028; tranche T1-19, sub-tranche 1B-FIDELITY): r.188(e) declaration Gazette, S.R.O. 2(E) of 20-02-2018,
  Gazette Pt II-S4 Extraordinary No.02 (R3:29; T1SR row T1-19). CMS integrity check **passes** with the embedded certificate;
  chain, trust anchor and revocation not validated (BDF:39-43, 49-56). Uploader not recorded (R3:29 limitations).
- `138c1da0` (AL-029; T1-20, 1B-FIDELITY): S.R.O. 17(E) of 28-12-2019, Pt II-S4 Extraordinary No.13; the file holds five
  instruments (S.R.O. 17(E) to 21(E)/2019) (R3:30; BDF:35). Its CMS signature value **fails** ("invalid padding");
  messageDigest matches; cause UNCERTAIN; recorded as C8-CR-03 (OPEN) (BDF:44-48). The archive.org uploader field names a
  commercial legal publisher's account (R3:30 limitations).

### Implications
| | A2-a | A2-b | A2-c |
| --- | --- | --- | --- |
| Class change | none | 028, 029 → NON_PRIMARY_OFFICIAL_PUBLICATION_COPY; alternative digests 028 `8ea5fe42…`, 029 `5f7ffb2d…`; both pass (CR:67-71; LFN:29-30) | 028 stays primary (provisional); 029 → non-primary or WITHHELD |
| Anchors / coverage | no crosswalk row changes for either (R3:29-30) | same | same |
| Downstream | tranche 1B can join the Gazette version | 1B can join as non-primary; no hold | 028 can join; 029 waits or joins as non-primary |
| Reversibility | demotion later is a staged CORRECTION (AC:53) | promotion later is a staged CORRECTION | as for a/b per entry |
| Risk | a file with a **failed** signature (029) would be recorded as a primary facsimile; P-D2 as drafted does not address a signature that is checked and fails (BDF:74) | none material; documented-primary count is 2 lower | low; requires the owner to accept a class distinction rule 1 does not model |

**Gap found in r3:** the r3 limitations for `138c1da0` (R3:30) record "any embedded signature is not validated" but do not
record the C8 finding that its signature value **fails** the CMS check (C8-CR-03, BDF:44-48). A search of R3, the ledger-form
file, LFN and CR finds no "C8-CR-03". Under any option this should be added before approval (an r4 byte change needing owner
re-confirmation, OD:49).

### Recommendation (not a decision)
**A2-b for both entries now**, with promotion of `7c12a7ec` by a later reviewed CORRECTION once an official-host copy or an
offline chain validation exists; and the C8-CR-03 limitation added to `138c1da0` in any case. Reasons:
- SAP "Archival reproduction of a Government Gazette" (SAP:27-42) grants a facsimile the authority of its underlying document
  "once identity/fidelity are established" (SAP:23) and forbids labelling an archive copy as original "without documentary
  support" (SAP:38). These files are not scans; fidelity rests on an unvalidated (028) or failing (029) signature, and the
  uploader is unrecorded (028) or a commercial account (029).
- ES "Authority and identity" item 3 (ES:14): a hash is byte integrity only.
- Neither entry changes any crosswalk row (R3:29-30), so the fail-closed choice costs no coverage and blocks nothing
  downstream, including C4 r4.
- This departs from the C9 preparer's recommendation for T1-19 (C9M:21, provisionally primary) only in timing; for T1-20 it
  agrees with C9M:22 and C8 (`legal_knowledge/audit_work/C8-EVIDENCE/GAZETTE-T1/APPROVAL_PACKAGE.md:30`, "recommended: no").
  If the owner prefers C9's view, **A2-c** is the next safest; A2-a is not recommended because of 029.

---

## A3. F-02 (P-A): first-class record standard

**Question.** Must a retrieval record carry an affirmative verification state (SOURCE_VERIFIED) to serve as an entry's
first-class FULL record, or may a SOURCE_LOCATED record serve for retrieval provenance with content identity proved
separately? (FR1:21; D3V:125, 182; RDP:7-28; PO:5-13.)

### Rule text alternatives
- **A3-a: keep rule 1 (deny-list).** Wording from RDP:8-13 and PO:6:
  > "A retrieval record (kind RET) is first-class at FULL strength unless it disclaims authenticity (`UNCONFIRMED`), reports
  > `NOT_FOUND` or `CONFLICTING`, or its authenticity value is not on the allow-list. `SOURCE_LOCATED` and `SOURCE_VERIFIED`
  > count the same."
- **A3-b: require SOURCE_VERIFIED (conservative, fail-closed; pack option A2).** Wording from RDP:23 and FR1:21:
  > "A retrieval record counts as a first-class FULL record only if its `verification_state` is `SOURCE_VERIFIED`. Any other
  > state makes it a lead. An entry may be re-pointed to another FULL record keyed by its own sha256."
- **A3-c: separate provenance from content (pack option A3; recommended there only with B2).** Wording from PO:13 and
  RDP:24, 28:
  > "Rule version 2: each entry carries `retrieval_verification_state`, copied from its first-class record and never typed.
  > A `SOURCE_LOCATED` record proves retrieval provenance (URL plus the record's own sha256) but not content verification;
  > content identity must come from an identity check; the entry's limitations must say 'retrieval record SOURCE_LOCATED:
  > content verified by the identity check only'. This option is adopted only together with P-B option B2."

### Affected source identities
Of the 32, 13 use a RET first-class record: 10 SOURCE_VERIFIED, 3 SOURCE_LOCATED (RDP:15-18; RDPD `A.retrieval_verification_states`).
The three:
- `3b753548` (AL-003): Navjot Sandhu, SC 04-08-2005 (first-class `PILOT-01/sources/independent-reviewer-B.json#S-REVB-012`, R3:4).
- `6b495f14` (AL-005): Rajbir Singh plain-text rendition, SC 13-02-2015 (`PILOT-01/sources/judgment-auditor.json#S-JUD-005`, R3:6).
- `4acdb1a8` (AL-011): S.R.O. 34 Gazette of 19-01-1963 (`R23-VERIFY-01/sources/independent-reviewer-D.json#S-REVD-002`, R3:12).

### Implications
| | A3-a | A3-b | A3-c |
| --- | --- | --- | --- |
| Class / state change | none | 003 and 005 newly ineligible (PARTIALLY_DOCUMENTED until a VERIFIED record exists); 011 stays eligible only if re-pointed to `ACQ-02/supplement_inventory.csv#ACQ02-03` (RDP:23; RDPD `A.A2_require_SOURCE_VERIFIED`) | none; 3 entries need limitation text (RDPD `A.A3_split_provenance_and_content`) |
| Anchors | 003 still creates DCLR-SC-2005-L01 on a located-but-unverified record plus a text-layer match (RDP:28) | 003's anchor lost | 003's anchor depends on B2 (RDP:28) |
| Entry bytes | unchanged | 011 first_class_record_ref changes → new digest, owner re-confirmation (OD:49) | limitations of 003, 005, 011 change (r4) → new digests, re-confirmation; rule-2 column needs a rule-2 PR |
| Downstream | none | blocks 003 (already held under A1 recommendation) and 005 (non-primary, no anchor); 011 in Gazette 1A continues after re-pointing | Gazette 1A continues; SC tranche waits for B2 anyway |
| Reversibility | — | rule 2 can later be relaxed by a rule-3 transition; history keeps rule 1 (RDP:3) | same |
| Risk | located-but-unverified record counts as FULL (RDP:22) | demotes records whose bytes are hash-proven (RDP:26) | low; identity is already mandatory (RDP:24) |

None of the three is a C4 r4 dependency (31fedb68 and be7fefc9 are not among them).

### Recommendation (not a decision)
**A3-c, adopted only together with A4 option B2** (as in RDP:97 and C9M:17). Until rule 2 exists, carry the A3-c limitation
sentence on `3b753548`, `6b495f14` and `4acdb1a8` in the next draft revision. If the owner does not adopt B2, choose
**A3-b** (fail-closed), with `4acdb1a8` re-pointed. Reasons:
- SAP "Governing distinction" (SAP:5-12) requires carrier/copy provenance and document identity to be kept as separate
  dimensions; A3-c does exactly that.
- ES "Finding taxonomy" (ES:26) ties `SOURCE_VERIFIED` to inspected supporting passages; a SOURCE_LOCATED record does not
  meet it, so the entry must say where content identity comes from.
- `4acdb1a8` additionally carries "no amendment-chain inference may rest on this copy" (R3:12), consistent with ES
  "Explicit blockers" (ES:22-23).

---

## A4. F-10 (P-B): legacy image rows without a result field

**Question.** May legacy identity evidence without an `identity_result` field (older image-check rows, chain-register rows,
the court page-1 text rule) support approval, and must anchor-creating entries have a fresh CONFIRMED identity check?
(FR1:33; D3V:133, 182; RDP:30-50; PO:15-22.)

### Rule text alternatives
- **B1: keep rule 1.** Wording from RDP:31-36 and PO:16:
  > "An older image-check row naming the sha256 with a 64-hex render hash, an ARMY-RULES-CHAIN-01 register row at
  > `IMAGE_CHECKED`, or, for a court copy only, the page-1 text rule counts as identity evidence. Only C6 checks carry
  > `identity_result`, and only CONFIRMED counts."
- **B2: fresh check where an anchor is created.** Wording from PO:21 and RDP:47, plus an independence clause drafted for
  this paper (see the recommendation):
  > "For court and Gazette entries whose approval would create an EXACT_ANCHOR, the decision record must cite either a
  > C6-style check with `identity_result=CONFIRMED` or a reviewer statement that the legacy reading names the identity
  > elements. Entries without crosswalk effect may rely on legacy rows with a stated limitation. Anchors are computed by the
  > reader, never typed. [Independence clause:] The cited check or statement must be made by a reader independent of the
  > preparer of the entry and be resolvable by the ledger tool."
- **B3: fresh check for all legacy evidence (conservative, fail-closed).** Wording from RDP:48 and PO:22:
  > "Every entry whose identity rests only on legacy rows or on the page-1 text rule needs a CONFIRMED identity check before
  > approval."

### Affected source identities
The 7 anchor-creating court entries, all resting on the page-1 text rule (RDP:42; CR:20; T2P:29-32):
- `ed7cf31f` Ranjit Thakur (1987), `eb442080` S N Mukherjee (1990), `3b753548` Navjot Sandhu (2005), `3056712c` Dharamvir
  Singh (2013), `970b9680` Rajbir Singh C1 (2015), `4f7ea3a4` Girish Kumar (2026 INSC 149), `10e1954f` Mullikote (2026 INSC 286).
Under B3 also: the 20 Gazette entries, 2 non-primary publications and `3c50cdb7` (31 in all; RDP:39-41, 48).

State of the evidence: r3 cites agent-produced checks C6V1PIC-nn and C6V1R3PIC-nn (CONFIRMED against the r3 identity) for all
32 (R3REC:19-31), but the ledger tool rejects both files and does not depend on them; D6 is "documentary record only"
(TCP:9-17; CR:29). The reviewers and the checker are agents of the same model family (CR:54; R3REC:101).

### Implications
| | B1 | B2 | B3 |
| --- | --- | --- | --- |
| Newly ineligible until new evidence | 0 | the 7 court entries (RDP:47) | 31 (RDP:48) |
| Anchors | 7 anchors rest on text-layer identity only | 7 anchors wait for an attested CONFIRMED check that the tool resolves | as B2 |
| Gazette entries / C4 r4 | proceed | proceed with a limitation (no crosswalk effect) | wait for fresh checks; **C4 r4 (31fedb68, be7fefc9) is blocked** until those are attested |
| Tools | none | TCP items 1-5 (pin both V3-C4 files, column mapping, order-independent `identity_ok`, tests) in a separate reviewed PR | same |
| Reversibility | — | rule-2 transition; history keeps rule 1 | same |
| Risk | an old row that read something else still counts (RDP:46) | low where it matters (RDP:47) | high false-negative: 22 entries without coverage effect wait (RDP:48-50) |

### Recommendation (not a decision)
**B2, with the independence clause**, enforced through the TCP tools change rather than by documentary record. Reasons:
- ES "Review gates" (ES:28-34) and the SAP conflict checklist item 3, "independent second reading on consequential
  negations/numbers" (SAP:48), make the risk greatest where a new anchor is created; B2 targets exactly those 7.
- **Source neutrality.** ES (ES:3) and SAP (SAP:80) require that data be classified "not by whether a human or AI created
  it". The C9 wording of P-B, "AI readings are supporting evidence only" (C9M:18), conditions acceptance on authorship and
  conflicts with that rule. The independence clause above reaches the real concern (the preparer, reviewers and checker are
  one model family, CR:54) without an authorship test. This is a point for the owner's attention.
- B2 does not block the Gazette version or C4 r4; B3 would.

---

## A5. F-17 (P-C): locator form

**Question.** How should locators be compared when looking for contradictions (the same locator recorded with different
sha256 values): exact strings, RFC-safe normalisation with a decision-referenced alias table, or broad normalisation?
(FR1:40; D3V:140, 182; RDP:52-81; PO:24-35.)

### Rule text alternatives
- **C1: keep rule 1 (exact string).** Wording from RDP:53:
  > "A locator is compared, as an exact string, with every committed (URL, sha256) pair."
  For `eb442080` the conservative, fail-closed form is CR:82-83: "not accepting holds the entry for a contradiction check".
- **C2: RFC-safe normalisation plus a decision-referenced alias table.** Wording from RDP:78, PO:29-35 and C9M:19:
  > "Rule version 2 compares locators after RFC 3986-safe normalisation only (lower-case scheme and host; drop a default
  > port; drop a fragment), together with a pinned, versioned alias table in which every row cites a decision record. The
  > first row is the archive.org item alias `/details/<item>` ↔ `/download/<item>/<file>` (item identity plus hash
  > agreement). A court-path alias (`/jonew/judis/` ↔ `/judgment/judis/`) is added only on byte-identity evidence. A match
  > is reported as a contradiction candidate for review, never merged and never ignored. Trailing-slash stripping,
  > http→https and query dropping are not applied."
- **C3: broad normalisation** (trailing slash, http→https, query drop). Not recommended by the pack: it merges distinct
  resources (RDP:79; PO:30-33).

### Affected source identities
- `eb442080` (AL-002, S N Mukherjee 1990): locator `/judgment/judis/7439.pdf`, unlike the `/jonew/judis/` form of the other
  JUDIS rows; locator consistency NOT_CHECKED in V7-S10 (R3:3 limitations; JCA:10).
- The 10 archive.org items recorded under both `/details/` and `/download/` forms (RDP:73; RDPD `C.archive_items_recorded_under_details_and_download`).
  **Seven of them are the items of addendum entries** (matched by item identifier in R3 `evidence_refs`):
  `in.gazette.central.w.1963-01-19.84713` (`4acdb1a8`, R3:12), `w.1965-04-10.81813` (`682afce5`, R3:14),
  `w.1965-07-03.79361` (`be7fefc9`, R3:15), `w.1979-07-28.46533` (`7edc4de1`, R3:17), `w.1988-09-17.28081`
  (`1d67bddd`, R3:25), `e.2019-12-28.214956` (`138c1da0`, R3:30), `e.2022-06-06.236353` (`2bdab5b7`, R3:31).
  Three are outside the 32: `e.1993-12-06.16490`, `e.2003-06-24.153`, `w.1954-11-27.103686`.
  **Discrepancy:** CR:21 says "the other items recorded under both URL forms are outside these 32 entries". By item
  identifier, seven are not. No item shows differing sha256 values under the two forms
  (RDPD `C.archive_items_details_download_with_differing_sha256` is empty), so no outcome changes; the CR statement should be
  corrected in the next revision.

### Implications
| | C1 | C2 | C3 |
| --- | --- | --- | --- |
| Outcomes on current data | none; one existing contradiction (India Code bitstream `7a05a1f5-…/content`, the TRA 2026 case) | none; no committed URL changes; the same single contradiction; no new one under any option (RDP:69-73; RDPD `C`) | unpredictable (RDP:79) |
| `eb442080` | stays held for a contradiction check if F-17 is not accepted (CR:82-83) | keeps its limitation; no court alias without byte-identity evidence (JCA:60) | false identity risk |
| 7 Gazette items above | an aliased URL can escape matching (RDP:77) | aliases become matchable candidates | — |
| Downstream | — | rule-2 PR with tests (RDP:78) | not recommended |
| Reversibility | — | alias rows are decision-referenced, versioned inputs | poor |

### Recommendation (not a decision)
**C2**, with the archive.org item alias as its first table row and **no** court-path alias for `eb442080` until
`/judgment/judis/7439.pdf` and `/jonew/judis/7439.pdf` are shown to serve the same bytes. Reasons: it is
equivalence-preserving only (PO:29), changes no outcome now, and reports rather than merges, consistent with the SAP
"Conflict resolution checklist" item 1, "log all sources … not a majority vote" (SAP:46), and SAP "Governing distinction"
(identity is not inferred from domain or path) (SAP:5-12). `eb442080` is also held under the A1 recommendation, so C2 does
not change its present status.

---

## A6. Substitute record for the `682afce5` D8 condition (F-06)

**Question.** Does the owner accept, in place of the D8 limitation he named ("`682afce5`: absent from later Government NOTE
lists"), a record that the held NOTE lists contradict that statement and that the 1993 and 2003 notes are unchecked?
(OD:43; CR:30, 85-87; R3:14.)

### Rule text alternatives
The D8 condition required a limitation text on the entry (OD:43; review D8 at
`legal_knowledge/audit_work/V3-C4/C5_PROVENANCE_PROPOSAL_REVIEW_2026-12-09.md:48`).
- **A6-a: accept the substitution** (limitation text drafted for this paper from CDIS:38-49 and R3:14):
  > "D8 (substituted, owner-accepted): review D8 stated that S.R.O. 116 of 1965 is absent from later Government NOTE lists.
  > The NOTE lists of the held Gazettes of 1982 (p.413), 1985 (pp.60, 97, 531), 1987 (pp.197, 367), 1988 (p.617),
  > 1989 (p.736) and 1991 (pp.214, 217, 614) list 'SRO 116 dated 27 March 1965'. The 1993 and 2003 notes are not held here
  > and are unchecked. No inference about the later status of S.R.O. 116 of 1965 may rest on this entry."
- **A6-b: do not accept (conservative, fail-closed).**
  > "D8 for `682afce5` remains OPEN. The entry is WITHHELD from any ledger version until the NOTE lists of the 1993 and
  > 2003 notifications are checked from held page images and the result is recorded on the entry."
- **A6-c (not recommended): apply the D8 text as originally worded.** It would record a statement that the held page
  images contradict (CDIS:40-47).

### Affected source identity
- `682afce5` (AL-013; tranche T1-04, 1A-READY): Army Rules amendment Gazette, S.R.O. 116 of 27-03-1965, Gazette Pt II-S4
  No.15, 10-04-1965, pp.96-97 (R3:14; T1SR row T1-04). No crosswalk effect (R3:14). Only the first printed page of the S.R.O.
  was re-read in r3 (R3REC:29-30).
- Context, not affected by the choice: `1d67bddd` (S.R.O. 216/1988) p.617 is the page that contradicts the R23 statement
  (CR:30; R3:14).

### Implications
| | A6-a | A6-b | A6-c |
| --- | --- | --- | --- |
| Class | unchanged (primary Gazette facsimile) | unchanged, but entry withheld | unchanged |
| D8 / R-v0001 | D8 closed on the recorded contradiction (CR:86); one fewer open condition | D8 open; R-v0001 cannot record DISCHARGED for this entry; it must be withheld from the version | records a contradicted statement |
| Gazette 1A / C4 r4 | not affected (682afce5 is not a C4 r4 dependency) | 1A can proceed with 17 entries; not a C4 r4 dependency | — |
| Entry bytes | limitation changes (r4) → re-confirmation (OD:49) | none until checked | limitation changes |
| Reversibility | the limitation can be extended by a later CORRECTION when the 1993/2003 notes are checked | fully reversible | — |
| Risk | low: entry is copy provenance only; the open part is stated | delay only | false statement in the record (ES:15, item 4) |

### Recommendation (not a decision)
**A6-a.** The D8 condition asked for a limitation, not a further check; the statement it named is contradicted by ten held
NOTE-list pages, and recording a contradicted statement would breach ES "Authority and identity" item 4 (ES:15, "No invented
citations or reconstructed quotes") and the SAP conflict checklist item 1 (SAP:46, log all sources). The substitute states the
unchecked 1993/2003 part openly and bars inference, consistent with ES "Explicit blockers" (ES:23). The acceptance must be the
owner's own; it has not been given on his behalf (DIGEST:27).

---

## A7. One ledger version, or separate Gazette and Supreme Court versions (F-19)

**Question.** Should the 32 entries enter AUTH-LEDGER as one version, or as separate versions following the tranche plan
(Gazette tranche 1, Supreme Court tranche 2)? (CR:89-91; DIGEST:28.)

### Rule text alternatives
- **A7-a: one version.**
  > "Ledger version 0001 contains all 32 entries AL-v0001-001..032 in the r3 order (as revised for the decisions on A1–A6),
  > with one D-v0001 (plus D-v0001-WITHHELD / -REJECTED where used), one R-v0001, one reviewed PR and one BIND line."
- **A7-b: split by tranche (follows the tranche plan, TR:3; T2P:3).**
  > "Each tranche is its own ledger version with its own D- and R- records, reviewed PR and BIND line, bound in sequence:
  > version 0001 = Gazette tranche 1A (18 entries, T1-01..T1-18) plus the non-primary statutory publications `2bdab5b7`,
  > `be619533` and `29f6fa2c`; version 0002 = Gazette tranche 1B (`7c12a7ec`, `138c1da0`) after A2; version 0003 =
  > Supreme Court tranche 2 (the 8 court copies) plus the non-primary rendition `6b495f14`, after A1 and A4. Entries are
  > renumbered per version and every entry_digest is recomputed."
  (The placement of the four non-primary entries is this paper's proposal: the tranche plan covers only the 20 Gazette and
  8 SC primary candidates (TR:7-8), and states that `6b495f14` "is not part of tranche 2" (T2P:19).)
- **A7-c (most conservative): no version until all of A1–A6 are decided and the tools change (TCP) is merged.** Timing-wise
  this behaves like A7-a.

### Affected source identities
All 32 (table in section 0). Grouping under A7-b, from T1SR and T2P:6-19:
- Gazette 1A (18): `b76bf4aa`, `4acdb1a8`, `cce0d06e`, `682afce5`, `be7fefc9`, `5126efa2`, `7edc4de1`, `d283767e`, `dd6978db`,
  `d8ce1958`, `225f624b`, `972e5aa1`, `eaa233f8`, `4392f326`, `1d67bddd`, `31fedb68`, `0e4b8e47`, `dc67b628`.
- Gazette 1B (2): `7c12a7ec`, `138c1da0`.
- SC tranche 2 (8): `ed7cf31f`, `eb442080`, `3b753548`, `3056712c`, `970b9680`, `3c50cdb7`, `4f7ea3a4`, `10e1954f`.
- Non-primary (4): `6b495f14`, `2bdab5b7`, `be619533`, `29f6fa2c`.

### Implications
| | A7-a (one version) | A7-b (split) | A7-c |
| --- | --- | --- | --- |
| Digests | the r3 digests hold for this numbering (R3REC:47-48), but A1–A6 r4 changes will alter some anyway | every digest changes and must be recomputed (CR:91); conversion tool exists (R3REC:38-45) | as a |
| R-v0001 | one review over 32 entries; cannot be DISCHARGED until every open item (A1–A6, D6) is resolved | R-v0001 covers the Gazette version only; its open items are A3 (`4acdb1a8`) and A6 (`682afce5`), or those two are withheld | as a |
| C4 r4 (51/94 → 64/81) | waits for all SC decisions (A1, A4 incl. the B2 checks and tools change) | `31fedb68` (T1-16) and `be7fefc9` (T1-05) are in 1A, so C4 r4 can follow the first BIND (OD:53) | waits longest |
| Owner direction "do not block unrelated engineering" | SC policy questions hold up the Gazette results | Gazette work unblocked; SC waits only for SC questions | most blocking |
| Sequencing | one BIND | versions bound one after another (AC:49) | — |
| Reversibility | before any version is written, everything is reversible; after BIND, only staged CORRECTION/WITHDRAW (AC:53) | same, per version | same |
| Risk | one defect blocks 32; larger review | more PRs and records; renumbering errors (mitigated: the independent check re-implemented `to_entry` and the digests, R3REC:106-111) | delay |

### Recommendation (not a decision)
**A7-b.** It follows the tranche plan already recorded (TR:3; T2P:3), applies the owner's direction that open questions must
not block unrelated work, and isolates the policy questions that concern court renditions (A1, A4) from the Gazette results
that C4 r4 needs. It is consistent with ES "Review gates" (ES:28-34): each tranche is reviewed against its own risk. The
first version needs A3 and A6 decided (or `4acdb1a8` and `682afce5` withheld from it).

---

## A8. D-v0001 is a personal owner action

A8 is not analysed for options: only the owner can write D-v0001 (DIGEST:29; ORC:9; OD:31). An agent may not write it or type
the owner's name (ORC:38). Preconditions recorded in the package (with A7-b, read "v0001" as the first tranche version):
1. **Decisions A1–A7 taken**, and the resulting draft revision (r4) re-confirmed by the owner by its sha256 (OD:25, 49). The
   r2 re-confirmation covers only `baa6c29b…` (ORC:27-30); no r3 re-confirmation is recorded.
2. **R-v0001 exists**: separate file, different person/name from the decision record; lines `review_id`, `verdict: ACCEPT`
   or `ACCEPT_WITH_CONDITIONS` with **`conditions_status: DISCHARGED`**, `ledger_version`, `entries:
   <entry_id>=<sha256>:<entry_digest>;…`, `reviewer`, `date`, `scope: TECHNICAL_AND_EVIDENCE_REVIEW`,
   `legal_approval: NOT_GIVEN` (DREC:5, 15-23; AC:13, 18). The r2 review's conditions are not yet discharged (DIGEST:11).
3. **D-v0001 content**: `decision_id`, `decision: APPROVED|WITHHELD|REJECTED` (separate `D-v0001-<decision>.md` files for
   WITHHELD or REJECTED entries), `ledger_version`, `entries`, `decided_by` (a person; an AI model or agent name is rejected),
   `date` (not earlier than the review's date, not later than the manifest line's date),
   `scope: AUTHENTICATION_PROVENANCE_ONLY`, `legal_approval: NOT_GIVEN` (DREC:6-14; AC:13).
4. **Same reviewed PR**: the ledger version file, D- and R- records are added in one reviewed PR and pinned by sha256 in the
   manifest line; every pinned record is cited by an entry (DREC:5, 27; AC:16-17).
5. **Reviewed PR merged before BIND**: an ordinary two-parent merge whose second parent is the reviewed head; the package tree
   identical at reviewed head and merge (AC:42-46). The version stays `PENDING_REPOSITORY_BINDING` until a **later** PR adds a
   BIND line verified offline by `tools/binding.py` (AC:40; DREC:29). CI full history (O-3) is already discharged (AC:85).
6. If D6 is to be relied on by the tool rather than documentarily, the TCP tools change must be reviewed and merged first
   (TCP:30-32).
7. **C4 r4** may cite `C6-ADD-v1-31fedb68` and `C6-ADD-v1-be7fefc9` only after the BIND line (OD:53; ORC:42).

---

## Summary of recommendations (none is a decision)

| Item | Question | Fail-closed option | Recommended (preparer) | Entries | Blocks / unblocks |
| --- | --- | --- | --- | --- | --- |
| A1 | P-D3 JUDIS prints | A1-b non-primary rendition | **A1-c end state; interim WITHHOLD** the 3 drafts; PPS Bedi unchanged with limitation | ed7cf31f, eb442080, 3b753548 (+ PPS Bedi 211dbaf4 outside the 32) | holds 3 SC anchors; nothing in Gazette or C4 r4 |
| A2 | P-D2 born-digital e-Gazettes | A2-b non-primary | **A2-b both now**; add C8-CR-03 to 138c1da0; promote 7c12a7ec later by CORRECTION | 7c12a7ec, 138c1da0 | no crosswalk effect; 1B unblocked as non-primary |
| A3 | F-02 / P-A first-class standard | A3-b require SOURCE_VERIFIED | **A3-c (only with B2)**; A3-b if B2 not adopted | 3b753548, 6b495f14, 4acdb1a8 | no C4 r4 effect; limitation text in r4 |
| A4 | F-10 / P-B legacy image rows | B3 all legacy | **B2 with an independence (not authorship) clause**, enforced via the TCP tools change | ed7cf31f, eb442080, 3b753548, 3056712c, 970b9680, 4f7ea3a4, 10e1954f | holds 7 SC anchors; Gazette and C4 r4 proceed (B3 would block C4 r4) |
| A5 | F-17 / P-C locator form | C1 exact; hold eb442080 | **C2** with archive.org alias; no court alias for eb442080 without byte evidence | eb442080; archive items of 4acdb1a8, 682afce5, be7fefc9, 7edc4de1, 1d67bddd, 138c1da0, 2bdab5b7 | no outcome change now |
| A6 | 682afce5 D8 substitution | A6-b keep D8 open; withhold | **A6-a accept the substitution** with the stated limitation | 682afce5 | closes D8; not a C4 r4 dependency |
| A7 | one version or split | A7-c no version until all decided | **A7-b split** (Gazette 1A first) | all 32 | unblocks C4 r4 after the first BIND; all digests recomputed |

## Facts not established
- The text of the independent review of r2 (`rv0001/A`, `rv0001/B`, verdict ACCEPT_WITH_CONDITIONS) is not in the package at
  `a52369fc`; its findings are known here only through the dispositions in CR:32-54 and R3REC:3-4.
- Whether the 1993 and 2003 Government NOTE lists (S.R.O. 17(E)/1993 and 8(E)/2003, CDIS:49; R3:14) are held anywhere. The
  package records archive.org items `in.gazette.central.e.1993-12-06.16490` and `e.2003-06-24.153` in committed URL pairs
  (RDPD `C`), but that these are those notifications, or that their bytes are held, was not established.
- Which tranche the four non-primary entries belong to: the tranche plan does not assign them (TR:7-8; T2P:19). The grouping
  in A7-b is a proposal.
- Whether the owner has re-confirmed the r3 bytes `37498904…`: no record found in the package or in DIGEST.
- No hash was re-computed and no tool was run for this paper; digests and counts are quoted from the package files cited.
