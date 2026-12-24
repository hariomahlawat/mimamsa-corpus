# Can the evaluated search vectors be verified by recomputing whole batches? (25 December 2026)
The engineer's claim: the evaluated vectors (73cc8289) can be reproduced exactly from a list of batches, so a site could verify them without new search data. The reviewer was asked to break this. Own program (Python, ONNX Runtime 1.32.0; the engineer's uses 1.31.1), same computer.

**The claim holds on this computer.** Four batches drawn at random (64 texts): own result equals the stored vectors to six decimals. The rows are not equal bit for bit, unlike the engineer's 640 of 640; the tolerance of 1e-4 is met with a wide margin. All 15,521 keys in the list follow from their texts.

| Attack | Result |
| --- | --- |
| Two vectors swapped, or one put under another text | Caught, if every vector is compared under the key the site computes itself: no two of the 15,522 vectors have a cosine above 0.9995, and none lie within 1e-4 of each other |
| Badly chosen companions, so that a poor vector still "verifies" | Limited. Three texts, six kinds of companions (library texts, long texts, one letter repeated, signs, Chinese, emoji): cosine to the stored vector 0.979 to 0.989, the same as with ordinary companions. Two further kinds not finished. Three texts are few |
| A few wrong vectors among many | **Not caught by a sample.** A sample of 64 texts meets one given wrong vector in about 0.4% of cases. All batches have to be recomputed: about one hour at 3.6 s a batch |

**What must be fixed before it can be used**
1. The site takes the texts from its own verified library and computes the keys itself; the list gives only order and keys, and is signed. Every library text occurs in exactly one compared row, or the check fails.
2. **One library text is not in the list** (key 3e8366d2…): the text computed alone. The list must name it.
3. **The 45 texts no longer held are old scanner readings of the 2023 Entitlement Rules.** They touch 42 of 971 batches. They would travel with the release only as input for the check: stored apart, never searchable or shown, bound by hash.
4. **The number of such texts grows with every correction**, and an excluded document's text would have to stay on the site so that its batch can be recomputed. That conflicts with exclusion. Rule needed: when a text is excluded, its batch is embedded again without it, and those vectors are new and unevaluated.
5. **A different processor is not tested.** The 8-bit arithmetic can differ between processors with and without VNNI instructions; this one has none. The second computer decides, for vectors made one at a time just as much.

**Assessment.** The best route for the present, frozen library: it keeps the evaluated search data, as the owner decided, and leaves the tolerance alone. It is not a lasting method: for each new library the vectors should be made one at a time and evaluated once, with the usual marks. The unit of the check changes from one text to one batch, which is a change to the verification contract and goes to the owner with the production decisions. Nothing is adopted here.

## PR 211 at 5ce7f090 (source, tool and tests read; the tool run with invented texts)
**A wrong vector:** none gets past a group that is repeated. Every vector of the site in the group is compared under the key made from the site's own text; a text in no group or in two, a foreign key, a damaged value and an embedder that cannot repeat a group are all refused. The file is in the signed inventory and its hash is checked before it is read. The missing text is now in the list (972 groups).

**Not agreed yet, two points:**
1. **Text of a withdrawn document travels on.** The tool puts every text the library no longer holds into `others`, without naming its document and without a warning. Test: 400 library texts, 12 of a withdrawn document; all 12 were written into the new file (limit: 20). A document removed because it is restricted would be delivered again this way. Wanted: each further text with its document and the reason it left; the tool stops if the document is excluded, withdrawn or not named as allowed; the site refuses a further text of an excluded document.
2. **The sample.** A sample of 20 compares 319 of 15,476 vectors (2.1%), so one wrong vector is missed in 97.9% of cases. Recommendation for production: all groups. At the measured 8 seconds a group, with other work running, that is about 2.2 hours, once per installation; about one hour on an idle computer (estimate).

The sample size is a calibration value and is for the owner; point 1 is a condition for agreement.

## PR 211 at 1b0bfc8f: agreed by reading and by the tool test
The case above was run again. Withdrawn text stops the tool when no document is named, when it is not allowed, when it is allowed by mistake, and when the text also stood in a document that is gone; no file is written. Only an earlier text of a document the site still holds goes in, with document and reason. The site refuses any other.
**CI is not green:** the memory-plateau test (V3A-16) failed in both runs of this commit, and in one of the calibration branch. Last window 34.7 and 40.3 MB above the first, limit 24. The limit stays; merge only when green and after Codex. The application tests were not run by the reviewer.

**Later the same night** (the CI remark here is corrected in CLEAN_COPY_R4_CANDIDATE: the failure is older and not tied to this change)**:** the engineer repeated all 971 groups and the single text: identical to the last bit (his figures). PR 211 at 7ddd0e48 differs from 1b0bfc8f by one corrected sentence; the agreement carries over. The CI failures of 1b0bfc8f (two) and 71646293 (one) were real test failures, 26 to 40 MB against 24, not cancelled runs; 5ce7f090 passed twice.
