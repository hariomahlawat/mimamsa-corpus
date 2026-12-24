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
