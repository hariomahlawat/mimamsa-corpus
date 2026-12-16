# Post-acceptance notice to Codex: R1-D020, an untrue statement in RC-3 (16 Dec 2026)

RC-3 was accepted with conditions on 15 December 2026 (`R1_RC3_ACCEPTANCE_RECORD.md`). This defect was found afterwards.
Nothing in RC-3, its tags or its package has been changed, and no change to RC-3 is proposed here.

**Severity (producer's view): S1.** The application states something untrue about its own library.

## What RC-3 says

| Where | Exact text | Source at `r1-rc3-app` |
| --- | --- | --- |
| Reader, section "Commencement, repeal and savings" of the BNS, BNSS and BSA, with a "Not held" chip | "No commencement notification for this code is identified in this library. The date is therefore not established from primary text here." | `app/b1/src/Mimamsa.Core/Statutes/StatuteRelations.cs:98` |
| Reasoning findings on those codes | "{code}: no commencement notification is held; the commencement date is not established from primary text." | `app/b1/src/Mimamsa.Core/Reasoning/EvidenceAssessor.cs:128` |
| Reasoning finding comparing a conduct date | "That date is not established from a held commencement notification." | `app/b1/src/Mimamsa.Core/Reasoning/EvidenceAssessor.cs:143` |

## What the accepted generation holds

`R16-mkr2g-0be2b74d-20261215-21b41146` contains all three notifications, each printing 23 February 2024:

| doc_id | Number | Appoints | Exception printed |
| --- | --- | --- | --- |
| c13-g1-bns-comm-252353 | S.O. 850(E) | 1 July 2024 (BNS) | sub-section (2) of section 106 |
| c13-g1-bnss-comm-252354 | S.O. 848(E) | 1 July 2024 (BNSS) | First Schedule entry relating to BNS section 106(2) |
| c13-g1-bsa-comm-252352 | S.O. 849(E) | 1 July 2024 (BSA) | none |

## Cause and effect

The first sentence is added unconditionally; the library is never searched. The records of the three notifications also have
no number or date, so nothing signalled the conflict. The effect is understatement: a user is told that primary text is
missing when it is held. No wrong date is asserted. The three documents can still be found by search.

## R1.1

Fixed on the development branch `claude/r11-miml-fusion` (not yet pushed or reviewed): number, date and exceptions are read
from the notification's text, and the display says so. Focused tests pass; it has not yet been run on the full library.

## Requested

1. Record R1-D020 against the RC-3 acceptance record.
2. State whether the conditional acceptance stands, stands with an added limitation, or is affected.

Whether RC-3 is kept with a stated limitation or replaced is the owner's decision.
