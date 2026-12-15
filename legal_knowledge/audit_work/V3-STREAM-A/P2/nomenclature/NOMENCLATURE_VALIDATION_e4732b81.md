# Nomenclature validation against generation `CG-20261206-streama-c14-e4732b81` (2026-12-07)

Figures: [NOMENCLATURE_VALIDATION_e4732b81.json](NOMENCLATURE_VALIDATION_e4732b81.json). Script:
[validate_against_generation.py](validate_against_generation.py). Inputs: the generation as reconstructed from HF revision
`2a9eeef4`, and its 1,069 eligible v1 records as re-downloaded at that revision.

| Check | Result |
|---|---|
| Reproducibility: `build_nomenclature.py --check` against the live local collection, the generation-v5 inventory and taxonomy-v2 | **OK**: every committed and local output is byte-identical |
| Local outputs against their SHA256SUMS | all 5 match |
| Generation identities that are byte copies of a nomenclature file | **0 of 2,383** |
| Work-level candidates (same case number, or same printed date plus first-party agreement, courts compatible) | **0** |
| Filename dates that coincide with an eligible record's date | 35, none with party agreement |
| Party-token overlaps without date or number agreement (not candidates) | 961 (common names; recorded, not used) |

**Reading.** The embedded legal intelligence is intact and reproducible. It describes the owner's local collection:
1,965 files, mostly older Supreme Court and AFT judgments filed by provision. Route B generation `e4732b81` holds the
HF corpus's own downloaded AFT and High Court copies from 2015 to 2026. The two populations share no bytes, and on
these rule-parsed fields they share no work either. No nomenclature association is therefore lost or misapplied in
`e4732b81`.

The associations stay attached to the local-collection copies they were derived from, the C16 local route, until
those copies enter a generation. At that point this validation runs again against that generation.

Nothing here infers identity from filenames. A candidate would be a review item only.

**One gap found and fixed in this validator:** it did not read hyphenated years such as "OA 665-2020". The
nomenclature parser had already extracted that number (it is one of the 33). The result is unchanged after the fix.
