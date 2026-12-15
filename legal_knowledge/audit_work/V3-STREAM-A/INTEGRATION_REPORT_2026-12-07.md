# Mimamsa V3.0: consolidated integration report, 2026-12-07

Status: engineering report. T0_RESEARCH_ONLY. Nothing is released, promoted or activated. PR #101 is not merged.
AUTH-LEDGER stays at v0. No acceptance gate is self-certified; H-G1 and H-G2 are for Codex.

## 1. Immediate corpus blocker: resolved

- **The blocker.** HF batch 2 hit Hugging Face's limit of 10,000 files per folder; generation `e4732b81` has 10,028
  receipts.
- **The fix.** Under the owner's option 1, the receipts now travel as a deterministic archive, a transport adaptation
  only; contract 2.1 is unchanged (`P2/hf_receipts_transport.py`, 32 tests).
- **On the branch.** `stream-a-mkr2` is at `2a9eeef4` after 7 commits from `7575e44c`; main is unchanged at `f8a46dfa`.
- **Verification at `2a9eeef4`.**
  - Every physical file was re-downloaded and matches.
  - The tree delta is exactly the new paths plus the 628 listed v1 metadata corrections.
  - All 14,934 logical generation files were reconstructed fail-closed, including all 10,028 receipts.
  - The reconstruction's SHA256SUMS is byte-identical to the producer stage's.
  - On the reconstruction, the unchanged strict validation is clean, negatives are 19/19, and the v1 check is all_ok.
- **Build pin.** `P2/MKR2_BUILD_INPUTS.json` 1.1 pins `e4732b81` at `2a9eeef4`.
- **Evidence package for Codex.** `P2/HF_TRANSPORT_EVIDENCE.md`.

## 2. Corpus state (Stream A)

| Item | Figure |
|---|---|
| Route B eligible copies (generation `e4732b81`) | **1,069**: AFT 682, Delhi HC 202, P&H HC 168, Allahabad 11, J&K&L 3, SC 2, CDA 1 (was 628) |
| Route B held | relevance 442, OCR 10, identity 1; rejected as not relevant 861 |
| Route A records | 94: 88 ready, 6 held |
| v1 records on the branch | 1,157 (1,069 route B + 88 route A), all schema-valid |
| AFT image holds | 186 of 189 resolved; 3 held for low OCR confidence |
| Unreadable native text rectified by page OCR | 113 eligible copies |
| P2-7 borderline reassessment | 793 items: 196 relevant, 151 not relevant, 446 still borderline (queued) |
| Legacy path-only identities | 1,650 byte-verified (the handover said 1,631) |

**Outstanding review queues.** None of these are legal findings.
- 446 borderline relevance items.
- 20 image-OCR images in 7 copies with low-confidence text.
- 1,478 small images with no legible text (queued, not holding).
- 18 low-confidence page-OCR pages in 8 copies.
- Route A S.R.O. 8(E)/2003.
- 5 route A copies with no exact source URL. Finding sources for them would be new acquisition, which needs owner or
  Fable coordination.

## 3. Parallel V3 preparation (isolated branches, none merged, no corpus or HF writes)

| Item | Branch | Result |
|---|---|---|
| C1 Army Rules rule-level records | `claude/v3-c1-army-rules-2de9e7` (`d7889639`) | 215 records from 211 printed units; r25 and r172–r176 omitted as printed; 631 note items held outside rule text. Section schema bumped additively to 0.3.0, and all 2,998 existing records still validate. Records are held off-Git under `<DATA>` because the notes overlap the manual's (about 85%; roadmap M3). Instrument links to route A are proposed as review candidates only. |
| S1–S3 retrieval | `claude/v3-s1-retrieval-7beecd` (`a0c8df61`) | Baseline measured on development sets only. S2: all 8 name queries now rank 1 (Dharamvir Singh moved from 4 to 1); citation lookup 16 of 16. S3: all 84 provision lookups resolve to the record at rank 1; behind a flag, off by default. Situation queries remain weak at rank 1 (2 of 30), which is S4/H4 work. Figures are counts on small sets, not accuracy rates. |
| C2, K1, K2, E1 evidence states, quote verifier, candidate interfaces | `claude/v3-c2-evidence-state-128f01` (`017a13b3`) | Versioned evidence-state schema in which the 186 provisions come out as "not verifiable, record missing"; a quote verifier; and candidate interfaces that propose only into a review queue. 22 files. |
| C3 golden coverage | `claude/v3-c3-golden-coverage-cd1bb5` (`086409cc`) | Against MKR-1: 147 verified, 5 identity unchecked, 0 ambiguous, 70 missing. None of the 70 matches a Stream A candidate. The missing-source list goes to Fable for official-source acquisition. |
| C4/M1 manual private store | `claude/v3-c4-miml-store-1bf3aa` (`f4cc6905`) | Proposed private text store (ADR marked proposed), miml-1.0.0 metadata schema, and a leak guard; synthetic text only. |

The research reasoning engine and the custody timeline were not ported.

**Integration observations.**
1. C1's PDF-based rule cutting and S3's `ProvisionSegmenter` independently find the same Army Rules structure: 215
   units, with 25 and 172–176 omitted. Comparing the two record sets would be a useful automated cross-check before
   either is relied on.
2. S1 notes that SCC and AIR citations are not recorded in metadata. Exact citation matching therefore cannot cover
   them until the metadata carries them as printed on the judgment.
3. The C1 instrument links (S.R.O. 17(E)/1993, 188/1979, 116/1965) point at route A records now on the branch at
   `2a9eeef4`. They remain review candidates; no edge is created.
4. Merging and integration order, once reviewed: C2 schemas first (shared vocabulary), then C1 records and S3 index,
   then S2. C3 and C4 stay documentation and design until the owner decides.

## 4. Owner decisions needed

1. **M3.** Whether India Code explanatory notes, which overlap the manual, may be served. This gates C1 record storage
   in Git and HF, and the S3 notes field.
2. **C1 legal review.** r.16A notes (statutory or explanatory), and whether r.59A gets a gazette-sourced omitted
   record.
3. **Acquisition, coordinated with Fable.** The 70 golden sources missing from MKR-1, and the 5 route A copies with no
   exact URL.
4. **Optional.** Whether the 8,137 loose partial receipts on `stream-a-mkr2` should ever be removed. That would be a
   deletion, so it is not proposed.

## 5. Independent review (Codex)

- **H-G1/H-G2.** HF transport and batch-2 evidence (`P2/HF_TRANSPORT_EVIDENCE.md`); route B generation `e4732b81` and
  its v1 records; P2-7 reconciliation.
- The producer wrote the verifier, the validator run and the tests. An independent re-download and reconstruction is
  the meaningful check.

## 6. Resources

- **Disk.** E: reached its 10 GiB floor during the preparation sessions; it is back at about 11 GiB after a session
  removed its own regenerable build output. All transport work used C:, and preparation sessions now write scratch
  to C:.
- **Network.** HF 429 rate limits during verification were retried; no failures.

## 7. Next actions (Stream A, autonomous within scope)

1. Nomenclature validation against the e4732b81 records.
2. Build memory integration: streaming in the MKR-2 build path.
3. Capacity pilot: exclusive CPU window, scratch on C:.
4. MKR-2 construction from the 1.1 pin, where gates allow; reading the generation through the transport materialiser.
5. Complete the H-G1/H-G2 evidence packages for Codex.
