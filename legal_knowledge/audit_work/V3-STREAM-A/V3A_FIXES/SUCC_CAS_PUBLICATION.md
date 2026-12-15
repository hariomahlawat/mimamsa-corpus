# V3 successor: S1 CAS publication and fetch-cache ownership

**Producer record** (static analysis, producer diagnostics, producer regression). Independent assurance remains with
Codex.

- **Code:** `app/kbuild/mimamsa_kbuild/hf_fetch.py`
  - commits 6d9110cd (correction) and 4b22e3ba (ownership tests) on `claude/v3-successor`
- **Tests:** `app/kbuild/tests/test_cas_publication.py` (18 cases)
- **Build-input impact:** `hf_fetch.py` is in the S1 build-input inventory (`code:kbuild`), so a new candidate pin and a
  rebuild from S1 are required.

## 1. Defect (Stage 2, 12 Dec 2026)

The fresh-cache reproduction at 773a689f crashed in S1 with `PermissionError: [WinError 5]` at `os.replace(tmp, dst)`.
This happened after 12,360 files had been fetched.

**Cause.** Three byte-identical corpus files went to the same content-addressed object `cas/<sha[:2]>/<sha>` through two
fetch workers. The existence check and the rename ran without a lock, so both workers could pass the check (TOCTOU).
On Windows, a rename onto an existing file that another handle has open fails. The corpus has 23 duplicate-content groups
(88 paths).

**Latent defects found by the new tests:**
- an existing object was indexed without size or SHA-256 verification;
- nothing stopped two processes from writing the same cache, and the index/tree temporary files have fixed names.

The original failure evidence is preserved locally under `<SCRATCH>/stage2-producer/repro-evidence/crash1/`
(SHA256SUMS).

## 2. Contract (now in the module docstring)

**One writer process per cache.**
- A process's first write (listing save, download or publication) takes an OS lock on `<cache>/.kbuild-cache.lock`,
  using the existing build-lock mechanism. The lock is non-blocking, the OS releases it when the holder exits however it
  exits, and the previous holder is recorded.
- The writer keeps the lock for the life of the process.
- Another writer is refused with `BUILD_CACHE_LOCKED` before anything is downloaded or written.
- The lock is a property of the cache, not of the build's output root or of the path text. Relative paths, `..` paths,
  letter case and directory junctions are all tested.

**Any number of readers.**
- A process whose requested paths are all indexed takes no lock, and it re-hashes every object it uses.
- If a reader holds an index file open, a writer's atomic save can fail with an OS error. The writer then stops. It never
  leaves a partial file.

**Inside the writer:**
- identical content is published once, under a per-hash lock;
- different content still transfers in parallel, with worker count unchanged;
- an existing object is accepted only at the exact size and SHA-256. Otherwise the build refuses with
  `BUILD_CACHE_CORRUPT` and leaves the object as found, without repairing it;
- any filesystem error during publication refuses with `BUILD_CACHE_PUBLISH_FAILED`. It is not retried, not suppressed,
  and not turned into success. `PermissionError` is never ignored because the destination exists;
- the published object is re-verified before its path is indexed, so the on-disk index lists only verified objects;
- the per-download temporary file is always removed, and a stale `.partial` from an interrupted run is overwritten,
  never published.

## 3. Evidence (local, `<SCRATCH>/cas-fix-evidence/`, SHA256SUMS)

Differential results, new tests on 773a689f against the correction:
- r1: 8 fail / 2 pass on 773a689f; 10/10 with the correction;
- r2: 10 fail / 3 pass on 773a689f; 13/13 with the correction;
- repeated 25 times: 325/325;
- the existing fetch tests, 14/14, and build-lock tests, 5/5, pass unchanged.

Natural race probe (no test hooks, duplicate-content repository, real threads): **111/200 runs crashed on 773a689f; 0/200
with the correction.**

Current suite: 18/18, including:
- a real second process holding the cache;
- a killed holder, after which the next writer acquires and records the dead previous holder;
- a fully cached reader that needs no lock;
- the four path-spelling cases.

## 4. Mapping to the assurance findings (Codex dispositions at 61917672)

| Finding | Relevance | Producer position |
|---|---|---|
| V3A-11 (binary pinning; identity, omission and collision conditions) | Content-addressed identity: two paths with one digest are a legitimate collision that must yield one verified object; a wrong-content object at a digest's path must never be accepted as that digest | Collision of identical content is now coordinated and verified; a mismatching object is refused (`BUILD_CACHE_CORRUPT`), never indexed. Omission: a failed sibling never indexes unpublished paths. Evidence above; independent re-verification needed |
| V3A-12 (exact input lineage; portable enforcement) | Lineage depends on cache objects being the exact bytes indexed; portability depends on Windows rename semantics | Every reused or published object is re-hashed before indexing; Windows rename semantics are emulated in tests and exercised by the natural race probe; enforcement is in the build tool, not the environment |

## 5. What this does not show

- It does not show a successful **uninterrupted** fresh-cache build at 773a689f, which crashed.
- It does not show the successor's uninterrupted build. That build runs on the committed successor pin and is recorded
  separately.
- The cache-history field `corpus_tree_sha256` (resumed-reproduction finding, Stage 2 record §4.6) is unchanged here. It
  is listed for Codex's disposition.
