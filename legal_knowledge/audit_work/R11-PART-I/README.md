# Pension Regulations for the Army, Part I: proposed completeness entry

**State: proposed. Not in the register, not in any library. HOLD for Codex.** The reviewer's finding is final on the reviewer's side only
and does not replace Codex's acceptance. No person has checked the copy.

- `PART_I_COMPLETENESS_FINAL.md`: the reviewer's record, copied unchanged (branch claude/v3-fable-corpus-qualification, 856aafab).
- `evidence_row.jsonl`, `register_entry.proposed.json`: what goes into the completeness register once accepted, together with the
  specification of the next trial library (the register is pinned by hash, so changing it earlier would refuse the existing ones).

The entry alone makes nothing quotable: the copy's identity record must also say complete, in a successor of its corpus generation.
It names one copy by its SHA-256. The other registered copies whose completeness was not checked are a separate, open owner decision
(PD-QP-02) and are not touched.

## The successor generation (`build_successor.py`)

The corpus generation in use refuses quotation from this copy in its identity record. A producer generation is never edited, so
the change needs a successor. `build` makes one from the staged predecessor; `prove` compares the two without using anything the
build computed.

- One record of 2,383 changes, in nine named fields: completeness, its ground (the finding, word for word), "whole work", the
  eligibility state, its reason and its quoting flag, the text's reliability and quoting flag, and one more step in the history.
  Claims about the whole work and use as graph evidence stay off.
- Every receipt names its generation, and the G05 and G10 receipts seal the identity record. So these two are made anew for every
  copy; the other receipts repeat the predecessor's measurement of the same bytes under the new name. Nothing was measured again for
  them by this script. The contract's validator then recomputes seven of the ten kinds from the original files.
- No admission decision, eligibility, gate result or text changes. Of the copies refused only because completeness was not checked,
  one leaves the list (763 to 762; among the registered ones 621 to 620).

**"Reliable" text, and what stands behind it.** The contract allows quotation only from a text assessed as reliable. Known: every page
has a native text layer, all 145 pages are there in order, none is empty, no unreadable character. The application's own measure also
says reliable, but it looks for damaged Hindi script only and says little about an English book. The comparison with the page images is
the reviewer's, `PART_I_TEXT_COMPARISON.md` (25 December 2026): all pages by program, six pages by eye, no wrong, missing or added word
found on those six. **Limit:** in tables with wrapped cells the words of two columns mix in the running text, so such passages must be
read on the original page. No person has checked the text.

**Trial of 25 December 2026**, kept locally, not uploaded and not used by any build: `TRIAL_VALIDATION_2026-12-25.json` (strict valid,
no issue, all originals present). The final run follows Codex's acceptance of the evidence and names the commit that holds this script.

**The notice** (mark 6) needs no program change: the quotation settings already hold fixed notices for named pages of a named copy. All
145 pages get the reviewer's words in the trial library's settings: "This book states orders up to 30 June 2008. Later changes have not
been checked. Read tables on the original page."
