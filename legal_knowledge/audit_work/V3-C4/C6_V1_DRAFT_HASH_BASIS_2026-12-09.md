# C6-01 v1 addendum drafts: hash basis (2026-12-09)

**Status:** additive note. No existing file is edited. Not a ledger, review or decision record.

Every value below was computed from the git blobs (`git cat-file blob <commit>:<path>`), not from working-tree files. The CRLF value is the sha256 of the same blob with each LF replaced by CRLF. That is the form a Windows checkout with `core.autocrlf` writes to disk. None of the three blobs contains a CR.

| Draft | Path | Commit | Bytes (LF) | sha256 of committed LF blob (canonical) | sha256 of CRLF rendering |
|---|---|---|---|---|---|
| v1 | `C6-01-PROVENANCE/addendum/authentication_addendum_v1_draft.csv` | `2964a477` | 46588 | `6fee799a4460dae88872896381ab76bf0f886318cbd3ee44d5e15562c55ef3f8` | `2e5779f0df990a14fee97f363ed8246570f88dae7bb9c476fd15570688ab8f4c` |
| r1 | `V3-C4/C6_V1_ADDENDUM_R1_DRAFT_2026-12-09.csv` | `e33b8530` | 57901 | `3a34f41e035270dbab8f65e2df7059bc25415fdbb473074568ea4ca85c978059` | `3f299e56a98850f65613f78d87ff60bba5319150a85fba0ba4e27e99a8757f3b` |
| r2 | `V3-C4/C6_V1_ADDENDUM_R2_DRAFT_2026-12-09.csv` | `8b706f5b` | 61775 | `baa6c29b1a2d146d6cee8ac2986459bbd086ac2f31be85e555db4661bc911120` | `44e17fe98424e477b2bb5014d09b4a0af50cb1f5a980f50d2ee7f5f4f4fa9920` |

Paths are relative to `legal_knowledge/audit_work/`. At `8b706f5b`, all three blobs are still identical to the commits listed.

## Statements

1. **The owner's v1 pin is the CRLF value.** `OWNER_DECISION_C6-01_V1_ADDENDUM_2026-12-09.md` pins v1 at `2e5779f0…`, which is the CRLF rendering. The committed LF blob of the same content is `6fee799a…`. Both values identify the same content.
2. **r1 and r2 were reported by their LF values.** The hashes reported for them (`3a34f41e…` and `baa6c29b…`) are LF-blob values, because the builders hash the LF text they generate.
3. **Future re-confirmation should use the LF value.** When re-confirming any of these drafts, name the sha256 of the committed LF blob as the canonical value. The CRLF value may be quoted alongside it, labelled as such.

## Known limitation

`c4_referral_tools/c6_v1_discharge.py` checks v1 before building, using the CRLF value `2e5779f0…` read from the working tree. On a checkout without CRLF conversion that check would fail even though the content is unchanged. The tool is not edited here. A later revision should check the LF blob value `6fee799a…`, after normalising line endings.
