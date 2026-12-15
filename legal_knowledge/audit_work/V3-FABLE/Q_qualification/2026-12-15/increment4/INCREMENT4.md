# Increment 4: three statutes, provision-level records, statutory coverage

Date: 2026-12-15. Preliminary; read-only; nothing applied. AUTH-LEDGER unchanged (v0).

## 1. Three more copies, all preliminary

| Copy | Rule | Evidence | Weakness |
|---|---|---|---|
| `act-ipc-1860` (`fa8878e0…`, 119 pp) | SC-2b | Pages print 1..119; arrangement lists sections 1..511 without a gap; all 511 found in the body; section 511 begins on the final page, which is a short page | End anchor is weaker than a signature block |
| `act-evidence-1872` (`06729a1f…`, 61 pp) | SC-2b | Pages print 1..61; sections 1..167 in arrangement and body; the Schedule heading is alone on the final page | Same |
| `ca01-cda-army-pension-part-i` (`82717d4e…`, 145 pp) | Manual | Pension Regulations for the Army, Part I (2008). Contents lists regulations 1..196 and Appendices I..X; body pages print 1..135 consecutively; all 196 regulations found in order; the correction register closes the book | A missing trailing blank register form would not be detected |

Six headings were confirmed by inspection because a footnote mark or a missing full stop defeated the pattern
(IPC s.17; Evidence Act ss.145, 161; pension regulations 164, 168, 190). Each is recorded in the record.

Probe: every truncation and every single-page removal was tested on each copy. IPC and Evidence Act: none
accepted. Pension regulations: only removal of the final blank register page is accepted.

**These three should stay behind Codex review**, like SC-3. With them the pool would be 2,362; without them it
is 2,359. Records: `records/QUALIFIED_INCREMENT4_PRELIMINARY.jsonl`.

The IPC and the Evidence Act are repealed. They remain the governing text for conduct before 1 July 2024. A
qualified copy is quotable text, not a statement that the provision applies.

`act-crpc-1973-consolidated` still fails: its last section does not begin on the final page and nothing closes
the print. It is also not an India Code copy (see the coverage list).

## 2. Where automated qualification now stands

| Group | Held | Qualified | Why the rest are not |
|---|---|---|---|
| Supreme Court | 370 | 109 | 244 are OCR report scans and can never be quoted; 17 native copies lack evidence |
| AFT (Guwahati only) | 682 | 17 | 481 native copies print no total and carry no signature; 184 are scans |
| Military Acts | 5 | 5 | — |
| Rules and regulations | 20 | 0 (1 preliminary) | Scans, or no printed structure to test |

Two conclusions follow, and both are in `STATUTORY_COVERAGE.md`:

1. For Supreme Court judgments and the AFT rules, the obstacle is the copy held, not the method. Only a
   born-digital copy from the issuing body changes it.
2. For large statutory publications, whole-document completeness is the wrong unit.
   `PROVISION_LEVEL_PROPOSAL.md` sets out a provision-level alternative with 215 tested records for the Army Rules.

## 3. Files

| File | Content |
|---|---|
| `STATUTORY_COVERAGE.md` | What is missing or inadequately held, prioritised |
| `PROVISION_LEVEL_PROPOSAL.md` | Provision-level qualification: method, results, what the producer would do |
| `RESEARCH_INTELLIGENCE.md` | Findings on retrieval and synthesis, with changes the producer can make |
| `records/PROVISION_RECORDS_ARMY_RULES_1954.jsonl` | One record per rule: span, hashes, checks, state |
| `records/QUALIFIED_INCREMENT4_PRELIMINARY.jsonl` | The three copies above |
| `tools/` | `qualify_sc2b.py`, `qualify_provisions.py`, `lib.py` |
