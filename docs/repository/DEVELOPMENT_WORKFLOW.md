# Development workflow (proposed, 15 Dec 2026; branch structure per `BRANCH_RETIREMENT_R1.md`)

This is a proposal. It takes effect once the owner approves it. Until then, the restrictions below already apply,
and nothing here authorises a merge, a deletion or a change to a tag.

## 1. Branches

| Branch | Purpose | Who writes | Lifetime |
| --- | --- | --- | --- |
| `main` | The released, accepted line. Every commit on `main` is either a release merge or an accepted hotfix | Merge only, by pull request, after acceptance and owner authorisation | Permanent |
| `release/<version>` (e.g. `release/r1-integration`, then `release/r1.1`) | Integration and stabilisation of one release. Candidate builds are cut from here | Pull requests from topic branches; fixes found in acceptance | Until the release is merged to `main` and tagged; then kept read-only (or archive-tagged and deleted, with approval) |
| `release/r1` | **R1 maintenance** (created at the #102 merge). Fixes to the RC-3 line only | Pull requests after acceptance | Until R1 is retired |
| `release/r1.1` | **R1.1 development** (created at the #102 merge). Integration branch for `R1_1_IMPROVEMENT_REGISTER.md` | Pull requests from topic branches | Until R1.1 merges to `main` |
| `dev/<topic>` or `<agent>/<topic>` (e.g. `claude/r11-search-ranking`, `codex/r11-review`) | One change or one evaluation | One author | Short; merged into the release branch, then retired |
| `evidence/<cycle>/<topic>` | Records that must be preserved but will not be merged (independent reviews, run records) | The reviewer | Kept, or converted to an `archive/…` tag |
| `raw-data` | Secondary raw-file copy of official public sources | Checkpoint scripts | Keep or retire (D7) |

**Rules:**
- No direct pushes to `main` or to a frozen release branch.
- No force pushes to shared branches.
- A topic branch starts from the current release branch, not from another topic branch. This avoids the stacked
  pull-request chains (#8 → #17 → #23, #58 → #62, #82 → … → #101) that left 34 pull requests open in 2026-11/12.
- Each pull request targets the release branch. A pull request to `main` comes only from a release branch.
- Stacked pull requests are allowed only while the base is open. When the base merges, retarget the next one
  immediately.

## 2. Tags and versions

| Tag | Meaning |
| --- | --- |
| `r<N>-rc<M>-app`, `r<N>-rc<M>-corpus` | A frozen candidate: the application commit and the corpus-spec commit it was built from. The tag message records the package and its `SHA256SUMS` hash, and the generation id |
| `r<N>.<n>` (e.g. `r1.0`) | A released version on `main`. Tagged on the merge commit only after acceptance, owner authorisation and production signing |
| `archive/<branch-name>` | Preserves a retired branch's tip before the branch is deleted |

All tags are annotated. **Tags are never moved or deleted.** A replacement candidate gets a new tag (rc4, …).

The application, the corpus and the package each have their own identity:
- the application is the commit;
- the corpus is the generation id plus the hash of `documents.jsonl`;
- the package is its `SHA256SUMS` hash.

All three are recorded together in the RC record.

## 3. From change to release

1. **Develop** on a topic branch:
   - add tests beside the change;
   - keep the change narrow;
   - record significant items in the defect or improvement register (`docs/ops/r<N>/`).
2. **Review:**
   - open a pull request to `release/<version>`;
   - CI must pass (`app-ci`, `crawler-security-ci`, `legal-audit-kit-ci`, `hf-sync-guard-ci`);
   - an independent reviewer (Codex, or another agent or person who did not write the change) reviews it;
   - acceptance tests come from sources and are never adjusted to fit a result.
3. **Candidate:**
   - cut from the release branch;
   - build the package (`app/b1/build/r1_package.py build`) from a clean checkout with the recorded line-ending
     setting;
   - verify the package;
   - tag `r<N>-rc<M>-app` and `-corpus`;
   - write the RC record.
4. **Evaluate:**
   - product evaluation (for example Fable, on an isolated instance) and focused acceptance (Codex);
   - findings go into the register;
   - fixes give the next RC. **Earlier RC tags and packages stay untouched.**
5. **Release:**
   - after acceptance and owner authorisation, merge the release branch into `main` by pull request (no squash, so
     the frozen commits stay reachable);
   - production signing, and only on the owner's instruction;
   - tag `r<N>.<n>`.
6. **Retire:**
   - topic branches merged into the release are deleted after an `archive/…` tag;
   - evidence branches are kept or archive-tagged;
   - deletion is always a separately approved step.

## 4. Safeguards that do not change

- **Frozen material is immutable.** RC tags, package directories, generation records and evidence are never
  modified or deleted. Corrections are new artefacts.
- **The corpus is rebuilt only for a material defect**, never for housekeeping.
- **Hugging Face writes** follow ADR-0004: versioned, non-destructive, re-download verified, recorded with the HF
  commit id. Deletion, visibility and restricted publication need owner approval.
- **No secrets in git.** Credentials come from the environment or network secrets.
- **Protected evaluation and holdout material never enters this repository**, and neither do restricted documents.
- **Legal authority.** AUTH-LEDGER binds, legal approvals and production signing are owner-reserved. Model output,
  Admin publication and passing tests are not legal validation.
- **One generation change per service start** (V3A-16) until the process-retention defect is fixed.

## 5. Proposed repository settings (owner to apply)

These change GitHub settings, so they need the owner:
- protect `main` and `release/*`: no force push, no deletion, pull request required, CI required;
- require one approving review on pull requests to `main`;
- restrict who can create `r*` tags (tag protection rule);
- enable "Automatically delete head branches". **Only after** the retirement plan's archive tags exist.

## 6. Line endings and reproducibility

The R1 package hashes depend on the bytes of the web assets, which are served and compressed as they are. A
checkout with a different `core.autocrlf` setting produced different `app.css` and `*.js` bytes, and therefore a
different package (see the housekeeping record §6).

For R1.1, add a `.gitattributes` that fixes line endings for `app/b1/**` and the hash-pinned configuration. Then
record that setting in every RC record.

This changes checkout bytes, and so it changes the package identity. Do it in R1.1, **not** on the frozen RC-3.
