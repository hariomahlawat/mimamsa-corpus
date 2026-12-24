# Proposal: bind the evaluated product into the signed release (contract 2.2)

**Status:** 24 December 2026. The owner authorised the engineering and its qualification (PD-BIND-01). Production signing stays on hold. Section 5 steps 1 to 5 are built. Step 6 shows equal replies, but the evaluated vectors fail their own check, so step 6 is not closed. Step 7 is open.
**Why:** an installed site refuses three things the evaluated candidate depends on. Until they are bound to a signed release, a pilot would run an older product than the one evaluated ([readiness register](RESEARCH_EDITION_READINESS.md), blockers 1 and 3).
**Extends:** [R11_SIGNED_MEANING_VECTORS_PROPOSAL.md](R11_SIGNED_MEANING_VECTORS_PROPOSAL.md), so that one contract revision covers everything.

## 1. The gap

| Input of the evaluated candidate | How it is trusted today | On a site with activation enabled |
| --- | --- | --- |
| Quotation register: which copies and pages may be quoted | SHA-256 in site configuration | Refused: `QUOTATION_POLICY_REFUSED` |
| Research profile and its two tables: how passages are chosen, notes, remedy links | Tracked profile, SHA-256 in site configuration | Refused: `AGENT_EXPERIMENT_REFUSED` |
| Provision-meaning vectors: search by meaning | SHA-256 in site configuration | Accepted on that pin alone, which does not authenticate them |
| Manual reader store, which the profile requires | Its own manifest, outside the release | Loads if configured. Not in scope here: see section 6 |

The refusals are right. Whoever can edit the configuration can change a file and its hash together.

## 2. Three new component kinds

| Kind | Holds | Authority | Folder | If it cannot be verified |
| --- | --- | --- | --- | --- |
| `QUOTATION_REGISTER` | the register | AUTHORITATIVE | `quotation-register/` | The release is refused |
| `RESEARCH_PROFILE` | one profile and the tables it names | AUTHORITATIVE | `research-profile/` | The release is refused |
| `PROVISION_MEANING_PACK` | the vector file and its parameters | ACCELERATOR | `accelerators/provision-meaning/` | Search by words only, with a visible state |

- **Why refuse, rather than fall back.** Without its register a site would quote by the older rules, and without its profile it would choose passages differently. Both would look normal to an officer. A failed vector file is different: the reduced state is already designed, and it is shown.
- **The signature envelope, keys, canonical form and algorithm do not change.** Only the closed list of component kinds grows.
- All three are optional in a release. A release without them behaves as `release/r1.1` does without a profile, and its accounting says `NOT_APPLICABLE`.

## 3. What activation checks before it accepts them

**Register**
1. The file equals the signed inventory.
2. Every entry names a document of this generation by its copy hash. An entry for a copy the generation does not hold refuses the release.
3. Entries the application does not apply are counted by reason and recorded. The count must equal the one declared in the component. (Today 621 of 2,745 are refused because the copy's recorded permissions conflict; the declared figure makes a change visible.)
4. No entry may lift an exclusion, a restricted-register entry or an access marking.

**Profile**
1. The profile and both tables equal the signed inventory, and the tables equal the hashes inside the profile.
2. Every setting is a known one, within its limits. The candidate log and other diagnostics are never accepted.
3. Each provision a table names exists in this generation, and every quoted note is still found in its text. A table made for another library is therefore refused.
4. The profile's `requires` list is satisfied by the release and the site. Otherwise the release is refused with the name of the missing item.

**Vectors:** as in the earlier proposal: keys recomputed from the generation, source digest, result digest, and a seeded re-embedding of a sample with the installed model.

## 4. Where a site takes them from
- With activation enabled, only from the staged, verified release. The configuration keys stay refused, as now.
- They belong to the generation. A swap brings the new release's register and profile with it, and a rollback restores the old ones. Today the register is loaded once at start-up and re-applied to each generation, so this is a real change.
- The active register, profile and vector digests appear in `/health` for Admin and in the activation journal.
- Development sites keep the configuration keys, so evaluation work is unaffected.

## 5. Work, in order

| Step | Change | Proof |
| --- | --- | --- |
| 1 | **Drafted for review.** Contract 2.2: the three kinds in the manifest schema and rules (`rules.py`: namespace, accounting, authority) | Positive fixture; negative fixtures for wrong folder, missing table, undeclared refused entries, unknown setting |
| 2 | **Drafted for review.** Verification contract for the vectors, `SERVE_LEXICAL_ONLY` | As for the passage vectors |
| 3 | **Drafted for review.** Build: the three components from pinned inputs, by `mimamsa_kbuild.product_inputs` | Same inputs, same bytes, twice |
| 4 | Site staging and installer accept 2.2 | A 2.1 verifier refuses a 2.2 release; a 2.2 verifier accepts both |
| 5 | Loading from the staged release, per generation | Swap and rollback tests: replies change and return exactly |
| 6 | Equality with the evaluated candidate | The 104 development questions and 10 pension questions, reply for reply, against the development instance |
| 7 | R1.1 package with the development key | Installer journeys in CI, then DQ-1 on the second machine |

Steps 1 to 6 need no signing authority and no second machine. Step 1 should be reviewed by Codex before step 3 starts.

### Step 4 as built, and what the real files showed
A site imports a 2.2 release, receives its register and profile, and checks them in staging before the generation is installed (`ProductComponents`). The marker binds both files, so a later change makes the generation uninstalled. The checks were run on the real development register, profile, tables and vectors against the library they were evaluated with:
- the profile and both tables pass: every provision they name is held, and every quotation is found in its document;
- the register refuses to bind. **49 of its entries name judgments the library does not hold.** The application refuses 572 more for conflicting permissions. The figure of 621 given earlier was the two added together;
- the vectors cover all 15,476 provision texts, but the file also holds 46 vectors of an earlier build.

The checks stay strict. The register and vectors must be cut to the library before step 6: entries for documents that are not held, and vectors of texts that are not there, change no answer.

### Step 5 as built
Under activation the web service reads these files from the release it is about to serve, at start-up and before each swap (`ReleaseProduct`):
- a register, profile or table that is missing, changed or not covered by the staging marker is refused. The new release is then not served, and the one being served stays;
- a research setting of the site's own beside a release's profile is refused, as before;
- tables are kept per release. Until now they were read once per process, so a swapped-in release would have used the previous release's tables;
- vectors are used only when staging recorded them as verified and the installed model is the one they were made with. Otherwise provisions are found by words, and the reason is logged. The site configures the model alone; the vectors come with the release;
- the Admin overview shows the SHA-256 of the register, profile and vectors in use, and whether search by meaning is on.

`stage --meaning-model DIR` gives staging the installed model for the sampled re-embedding. The activation tool therefore ships with the ONNX runtime (41 MB published). The option itself has not been run on a real release; step 6 ran the same check with the same model.

The activation journey swaps to a release with a register and a profile and back again, and checks that each is applied, shown and gone after rollback. It has no vectors and does not compare replies. Reply-for-reply equality is step 6.

### Step 6: what the real library showed (24 December 2026)
`app/b1/build/c22_product_qualification.py` with `ProductServingQualificationTests` serves the present library in activation mode, on development trust and keys, from a release that carries its own files. The register was cut to the library with `tools/quotation/cut_register.py` (49 entries for judgments not held left out) and the vectors with `--cut-meaning` (46 left out).

| Check | Result |
| --- | --- |
| Register, profile and both tables against the library | Pass, no issue |
| 104 development questions against the evaluated candidate's stored replies | 104 equal |
| 10 pension questions against the development instance asked at the same time | 10 equal |
| Live swap to the same library without these files, 10 questions | All 10 replies change |
| Swap back | 10 equal to before the swap |
| Sampled re-embedding of the evaluated vectors | **Fail**: largest difference 0.029, tolerance 0.0001 |

Equal means every field except the call's id, its timings and the evidence pack reference. For this test alone the vectors were served although their check failed; the results file says so. A real site would refuse them and find provisions by words.

**Why the vectors fail.** They were embedded 16 texts at a time. The int8 model's result depends on which texts share a batch, so a site that re-embeds one text cannot reproduce them. The tolerance is not at fault and was not changed. Vectors made one at a time (`--build-meaning FILE --single`) pass with no difference at all, but they are another candidate: in the same 114 questions 149 of 933 main passages differ. An earlier library's set made this way gained 15 keyed provisions and lost 5 on 19 December, which failed the rule of no loss (PD-V1-01, open).

**The 572 refused register entries** have one cause. Each copy's identity record refuses quotation only because its completeness was not checked (`COMPLETENESS_NOT_CHECKED`). None records a defect. 479 are Guwahati Tribunal orders; nearly all the others are High Court judgments.

## 6. Not solved by this
- **Library with approved corrections.** 196 texts of the present library are marked `EXPERIMENT_UNVERIFIED`, and production loads never accept them. The register and tables must be rebuilt against the governed library, and step 6 repeated.
- **The Manual store.** The profile requires the Manual reader, and the provision-meaning texts include private Manual notes. The store is not in the release and must not be. A pilot site therefore needs a separate, checked way to receive it, or a profile evaluated without it.
- **Vectors made from Manual notes.** They cannot be treated as public data. The release medium must be handled as the Manual store is.
- **Memory on repeated library changes** (V3A-16) stays open. One change per service start remains the limit.

## 7. Decisions
The owner has authorised 1 for engineering and qualification. 2 and 3 are still needed before a pilot release, and 4 is for review.

1. **Owner:** may the quotation register be bound into a signed release? This confirms that quotation by default (17 December) replaces decision B8 (10 December) for copies with no demonstrated defect (PD-QP-01).
2. **Owner:** may WP7 be the profile of a pilot release? The exception of 24 December (PD-Y-02) made it a *development* candidate only, and it is not a pass.
3. **Owner:** may a pilot site hold the Manual store and vectors made from its notes?
4. **Owner, after an evaluation:** may vectors made one at a time replace the evaluated ones (PD-V1-01)? Without them, or another way to check batched vectors, a signed site has no search by meaning.
5. **Codex:** is refusing the release, rather than falling back, right for the register and the profile?

**Recommendation:** yes to 1 and 2 for a controlled pilot, after step 6 shows equality. For 3, decide before the governed library is built, because the answer changes the vectors.
