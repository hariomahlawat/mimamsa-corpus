# Proposal: let the AUTH-LEDGER tool resolve the V3-C4 identity checks (separate from r3)

Status: PROPOSAL ONLY. Nothing in AUTH-LEDGER/tools or AUTH-LEDGER/tranches/tools is changed by this commit. AUTH-LEDGER stays at v0.

## Why
The C6-01 v1 r3 draft cites two V3-C4 check files in `identity_refs`:
`V3-C4/C6_V1_IDENTITY_CHECKS_2026-12-09.csv` (C6V1PIC-nn, the D6 discharge) and
`V3-C4/C6_V1_IDENTITY_RECHECKS_R3_2026-12-09.csv` (C6V1R3PIC-nn, the r3 re-read).
The ledger tool's `strength.identity_ok` does not accept either: `strength.resolve` knows only the pinned identity inputs
(`pins.EVIDENCE_INPUTS`), and the two files use different column names from the image-check registers it reads.
`C6_V1_R3_LEDGER_FORM_NOTES_2026-12-09.csv` shows, per entry, which identity references the tool resolved (the older
PIC/WSA-PIC/AR/C5 rows) and which it rejected (both V3-C4 files, every entry).

`identity_ok` returns at the first reference it accepts. Every converted entry still passes the entry-level checks, because an
older accepted reference comes first. So the tool's result does not depend on the V3-C4 checks at all, and **D6 is discharged
by documentary record only**: the checks exist, are committed and are cited, but the ledger tool neither reads them nor would
notice if they said NOT_CONFIRMED.

## What would change (for a separate review and owner decision)
1. Add both files to `pins.EVIDENCE_INPUTS` with pinned sha256 values, so a later edit to them breaks the pin.
2. Give `strength.resolve` a column mapping for them: key `check_id`; sha column `sha256`; result column
   `result` (C6V1PIC) or `result_vs_r3_identity` (C6V1R3PIC); accept only `CONFIRMED`.
3. Make identity checking order-independent: evaluate every identity reference and fail if any cited check for the entry's
   sha256 says anything other than CONFIRMED, instead of returning at the first accepted one.
4. Add tests: a NOT_CONFIRMED V3-C4 row must fail the entry; a row for a different sha256 must not resolve; a reordered
   `identity_refs` must give the same result.
5. Re-run the tranche-1 simulation and the C6-01 tests; the pins change the frozen-input hash, which itself needs the normal
   review gate.

## What this does not do
It does not authenticate any copy, add a ledger version, write D- or R- records or BIND lines, or change any class. Until it is
reviewed, approved and merged, the conversion stays a proposal and D6 stays documentary-only.
