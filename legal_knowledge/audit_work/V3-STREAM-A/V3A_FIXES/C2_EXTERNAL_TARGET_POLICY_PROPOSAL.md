# Proposal (not implemented): external targets for C2 treatment edges

**Status:** proposal for owner and Codex review only. Nothing here is implemented. The V3A-04 gate holds every edge whose target document is not in the same pinned verified release (`TARGET_NOT_IN_RELEASE`), and that stays the rule unless this is approved.

**Why it might be needed.** A treatment edge can point at a decision that is not in the release, for example an older judgment held elsewhere, or one cited but never acquired. In the pinned input, 15 of the 49 formerly fed edges name only a `to_case` (no held proposition) and are already held as `TARGET_UNRESOLVED`. Showing such edges would require trusting a target nobody has verified in this release.

**What independent verification would have to exist before any exception:**
1. **Separate pinned target release.** The target document is held in a second release whose manifest hash is independently pinned. That release is verified by the same authority and process as the main one, not by the binder.
2. **Byte binding.** The binding names that release and the target's SHA-256. The bytes are re-hashed at export, and the target proposition's quote is verified verbatim at its line and offsets in those bytes.
3. **Identity check.** The target's case identity (court, case numbers, date, parties) is cross-checked against an independent register entry, never inferred from the filename or the citing judgment's wording.
4. **Visible downgrade.** The exported item carries a distinct qualifier, for example "target verified in a separate release". Edges whose target is unverified, or exists only as a `to_case` citation, are never exported. They stay research leads in the review queue.
5. **Approval and tests.** The owner approves the policy, and Codex reviews the adverse tests first. The tests must cover a target in an unpinned release, wrong bytes, an identity mismatch and an unverified quote.

Until then, there is no exception: a target outside the same verified release fails closed.
