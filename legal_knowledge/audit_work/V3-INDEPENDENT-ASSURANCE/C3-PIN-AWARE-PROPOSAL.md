# C3 pin-aware regression proposal

**Proposal only.** Keep the original C3 snapshot, its historical digest and the recorded cross-pin assertion failure.

The C3 frozen snapshot is byte-identical at corrective pin `81837328` and signing pin `773a689f`. All ten frozen input hashes match at the corrective pin. At the signing pin, only the current `config/sources.yaml` hash differs. Two later commits changed acquisition item scopes and added an allowed hostname. The C3 historical freeze references the older bytes. The signed build's S0, S2 and S8 consistently reference the newer bytes, and the S2 and S8 reports are byte-identical. The observed assertion failure reflects the checkout assumption, with no observed release binding inconsistency.

## Proposed test split

1. Historic snapshot integrity. Resolve the snapshot's immutable originating Git commit independently of the checkout, verify its artifact digest and all ten committed inputs at that commit with the existing LF policy, and regenerate dispositions from that frozen evidence. Refuse a missing object, path, or digest mismatch explicitly.
2. Current signing binding. Verify the active `sources.yaml` at the exact candidate pin against S0 and the S2/S8 provenance revision fields. Check the reconciliation reports and signing binding against the same basis.
3. Adverse cases. Preserve a historical object with altered bytes, an incorrect historical pin, and current-basis inconsistency as distinct failures. Add a valid test in which the historical config stays frozen while the current config is independently bound to later bytes.

The expected historical hash stays unchanged. This proposal makes no product or test changes. It does not dispose of the original metadata, identity or authority discrepancies.
