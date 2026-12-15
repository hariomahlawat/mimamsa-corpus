# R2-B10: narrow correction of the V3A-05 `CommittedPin` false positive

**Owner decision B10 (2026-12-10):** "Correct the CommittedPin false positive through a narrowly scoped change that
preserves private-path and disclosure safeguards. Obtain Codex's independent verification."

Branch `claude/v3-r2-b10-committedpin`, base `305d045b` (replacement r1). Only `tests/test_miml_release_gate.py`
changes. No tool, pin, store or Codex oracle is changed.

## Defect

`CommittedPin.test_committed_pin_file_is_well_formed_and_holds_no_paths` refused the configured private store's
folder name as a bare substring anywhere in `config/miml/index_pins.json`. The local store folder name also occurs in
ordinary words in that file (the format id `miml-index-pins-1` and tool names such as `miml_index_pin.py`), so the
test failed whenever the real store was configured, and passed when it was not.

## Change

One helper, `pin_file_leaks(raw, store)`, used by the test; a second test drives the same helper with synthetic
inputs. Rules:

| Check | Before | After |
|---|---|---|
| `:\`, `:/`, `Users` anywhere | refused | refused (unchanged) |
| full store path (both separator styles, JSON-escaped) anywhere | not checked separately | refused (new) |
| any ancestor folder name of the store as a standalone word anywhere | not checked | refused (new, stricter) |
| store folder name as a whole token next to `/` or `\` in any JSON key or string | refused (as substring) | refused |
| store folder name inside an ordinary word (`miml-index-pins-1`, `miml_index_pin.py`) | refused (false positive) | allowed |

So the only relaxation is the last row; every location form is still refused, and two forms are newly refused.

## Evidence

- Without the store configured: 5 passed. With the real store configured: 5 passed (before: the `CommittedPin`
  test failed).
- Mutation run on the real pin file with the real store configured (note field appended, file restored after each):
  `..\<store>\x` FAILED, the store's parent folder name FAILED, `store <store>/fingerprints` FAILED, `plain <store>
  words` passed, `run miml_index_pin.py` passed.
- The synthetic test covers 11 leak forms (full path in both styles, parent/child forms, relative path, separator on
  either side, a JSON key, the parent name alone, `Users`, a drive path) and two clean forms.

## For Codex

Independent verification requested (owner direction). Assumption recorded: a bare occurrence of the store's own
folder name, not adjacent to a path separator, is not a disclosure of the store's location; ancestor names remain
refused even as bare words.
