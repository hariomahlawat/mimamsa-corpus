# V3A-15: canonical tar envelope enforcement (corrective action, for Codex rerun)

- **Finding:** V3A-15 (P2), Codex `DEFECTS.md` at `97af4ec9`. Not marked closed here: closure is Codex's.
- **Branch:** `claude/v3a-15-tar-envelope`, from base `e99a368a`. Commit: see the branch tip (this file is in it).
- **No** HF writes, push, re-pin, or change to any existing pinned archive or plan.

## Finding

The S1 reader (`receipts_transport.read_archive`) relied on Python's `tarfile`. That reader is lenient. With a
matching sha256 pin, it accepted an archive that had:

- its end-of-archive blocks truncated;
- non-archive bytes after the terminator;
- a GNU-format header.

A pin therefore authorised bytes, but it did not establish the promised wire format.

## What changed

### `app/kbuild/mimamsa_kbuild/receipts_transport.py`

- **`tar_envelope_reason(archive)`** parses the raw 512-byte blocks itself. Every rule has its own reason code:

  | Reason | Rule |
  |---|---|
  | `TAR_ENVELOPE_SIZE` | the length is a multiple of 512 |
  | `TAR_ENVELOPE_MAGIC` | magic and version are `ustar\0` `00`, so GNU `ustar  \0` is refused |
  | `TAR_ENVELOPE_CHECKSUM` | the header checksum matches |
  | `TAR_ENVELOPE_EXTENSION` | no PAX (`x`/`g`), GNU long-name/long-link (`L`/`K`) or base-256 numeric extensions |
  | `TAR_ENVELOPE_LINK_OR_DEVICE` | no hard or symbolic links, devices or FIFOs |
  | `TAR_ENVELOPE_NON_REGULAR` | no other non-regular member, including the old-style `\0` type |
  | `TAR_ENVELOPE_UNSAFE_PATH` | no absolute path, no `..`, `.` or empty component, no backslash, no non-ASCII and no `prefix`-split name |
  | `TAR_ENVELOPE_DUPLICATE` | no member name appears twice |
  | `TAR_ENVELOPE_HEADER_FIELD` | no linkname, no non-octal size, no bytes after the ustar fields |
  | `TAR_ENVELOPE_TRUNCATED` | no header or data runs past the end |
  | `TAR_ENVELOPE_PADDING` | the data padding is zero |
  | `TAR_ENVELOPE_END_OF_ARCHIVE` | both zero end-of-archive blocks are present |
  | `TAR_ENVELOPE_TRAILING_BYTES` | the bytes after the terminator are zero and no longer than the record padding |
  | `TAR_ENVELOPE_RECORD_PADDING` | the archive ends exactly at the 10,240-byte record boundary |
  | `TAR_ENVELOPE_EMPTY` | the archive holds at least one member |
  | `TAR_ENVELOPE_NOT_CANONICAL` | the archive is byte-equal to `canonical_archive(members)`, the documented format (same as the producer's `build_archive`) |

  The final repack equality is the belt-and-braces check: it catches anything the structural rules miss, such as
  member metadata or numeric-field encoding.
- **`check_envelope`** raises `BuildRefused("BUILD_RECEIPTS_TRANSPORT", ..., details=[{"reason": TAR_ENVELOPE_*}])`.
- **`read_archive`** checks the pin, then the envelope, then the existing member checks.
  - It runs on every archive read.
  - So the first S1 that uses a new pin fails closed.
- **`admit_archive` plus CLI** is the explicit admission check for a new pin, to run before the pin goes into a fetch
  plan or is published. It is read-only and uses no network. It checks:
  - the manifest kind and the receipt-list sha256;
  - `archive_bytes`;
  - the receipt count;
  - the envelope;
  - the exact member set.

  Run it from `app/kbuild`. The package resolves from the working directory, which is why it runs without `-I`:

  ```
  python -m mimamsa_kbuild.receipts_transport admit --manifest <HF_TRANSPORT_x.json> --receipt-list <HF_TRANSPORT_RECEIPTS_x.tsv> --archive <tar>
  ```

  Exit codes: 0 = admitted; 2 = refused, with a JSON reason.

### `legal_knowledge/audit_work/V3-STREAM-A/P2/hf_receipts_transport.py` (producer)

- `read_archive` now ends with the same `tar_envelope_reason`, imported from kbuild.
  - Producer `build` calls it on what it built.
  - `verify` calls it on what was re-downloaded.
- It runs **after** the member checks, so the producer's existing member-level messages stay specific. All 45
  producer tests pass unchanged.

### Deliberately not changed

- `make_fetch_plan.py`: it works from git manifests only, with no archive bytes and no network.
- Any existing plan, spec, pin or archive.
- Codex's material.

## Tests

### Commands and results

| Suite | Command | Result |
|---|---|---|
| kbuild transport | `cd app/kbuild && python -I -m pytest tests/test_receipts_transport.py -q` | 18 passed with both local archive copies (`MIMAMSA_RECEIPTS_TAR_WP2` set); 17 passed, 1 skipped without the WP2 copy. Base: 12 tests |
| producer | `cd legal_knowledge/audit_work/V3-STREAM-A/P2 && python -I -m pytest test_hf_receipts_transport.py test_hf_wp2_batch.py -q` | 45 passed (unchanged) |
| full kbuild suite | `cd app/kbuild && python -I -m pytest tests -q --basetemp <SCRATCH>/pytest` | 198 passed, 0 failed (612 s). The suite was run before the last edit, which only changed the test file's local-copy lookup; that file was re-run afterwards. The earlier record shows 192 at the predecessor tip: 12 tests here became 18 |

### Negative tests

- **`test_codex_adverse_cases_refuse_with_a_matching_pin`** reproduces Codex's cases. Each uses one correctly named,
  correctly hashed member and its expected list:
  - truncated EOA (both blocks): `TAR_ENVELOPE_END_OF_ARCHIVE`;
  - truncated EOA (one block left): `TAR_ENVELOPE_END_OF_ARCHIVE`;
  - non-archive bytes after the terminator: `TAR_ENVELOPE_TRAILING_BYTES`;
  - GNU-format header: `TAR_ENVELOPE_MAGIC`.

  The test asserts that `tarfile` still yields exactly the listed receipt from each archive, then that the archive is
  refused, both directly with a matching pin and through S1 `_transported_receipts`.
- **`test_envelope_reason_codes`**: each of the 16 reason codes is reached by a crafted archive, and the test asserts
  that every code is exercised. It adds symlink, char/block device, FIFO and `../` cases.
- **`test_admit_archive_new_pin`**: the Codex cases are refused at admission, as are a size or count mismatch. The CLI
  exits 0 or 2.

### Base against the fix

`<SCRATCH>/v3a/V3A15_TAR_ENVELOPE/base_vs_fix.py` runs the Codex cases against the reader extracted from `e99a368a`
and against the fixed reader, with matching pins:

```
truncated_eoa              base: ACCEPTED   fix: refused TAR_ENVELOPE_END_OF_ARCHIVE
truncated_eoa_one_block    base: ACCEPTED   fix: refused TAR_ENVELOPE_END_OF_ARCHIVE
trailing_bytes             base: ACCEPTED   fix: refused TAR_ENVELOPE_TRAILING_BYTES
gnu_header                 base: ACCEPTED   fix: refused TAR_ENVELOPE_MAGIC
REPRODUCED_AND_FIXED
```

### Positive tests

- **`test_canonical_archive_passes_and_equals_the_producer_build`**:
  - synthetic canonical archives pass, including one member exactly 512 bytes long and one member larger than a
    record;
  - `canonical_archive` equals the producer's `build_archive` byte for byte;
  - the producer reader refuses the Codex cases.
- **`test_existing_pinned_archives_pass_admission[v3a|wp2]`** and the existing differential test. They are read-only
  and run on local copies when present.

## Existing pins and D-3 (read-only `admit` runs on local copies)

| Archive | sha256 | Bytes | Receipts | Result |
|---|---|---|---|---|
| v3a `CG-20261206-streama-c14-e4732b81` (pinned) | `701fa388…31d4` | 18,237,440 | 10,028 | admitted, CANONICAL_USTAR |
| wp2 `CG-20261207-streama-c14-95dfc4c6` (pinned) | `9fc8a8f8…5406` | 18,237,440 | 10,028 | admitted, CANONICAL_USTAR |
| **D-3 successor** `CG-20261208-streama-c14-ef6a2cc9` (new pin; branch `019c769c`, not published) | `ab6269ab…f4e8` | 18,483,200 | 10,141 | **admitted, CANONICAL_USTAR** |

- No existing pin fails.
- **The D-3 successor publication path does use a transport archive.**
  - `HF_UPLOAD_PLAN_d3_2026-12-08.json` has `receipts_via_transport: true`.
  - Its transport manifest and receipt list are `D3/HF_TRANSPORT_d3_2026-12-08.json` and its `.tsv` at `019c769c`.
  - The archive in the local plan folder passes admission.

## Residual limits and open items

- **The D-3 branch (`019c769c`) carries the base producer reader.**
  - Its publication and verify steps enforce the envelope only after this branch is merged into it, or into the
    integration line.
  - Until then, the coordinator should run `admit` (above) on the archive actually uploaded, and on the re-downloaded
    copy, before the D-3 pin enters a fetch plan.
- **`make_fetch_plan.py` has no archive bytes**, so plan creation does not itself run the envelope check.
  - Enforcement is at the producer (build and verify), at `admit`, and unconditionally at S1.
- **No corpus-scale or full build was run.** The real archives took a few seconds each, so there is no heavy
  verification left beyond Codex's own rerun.
- **Pre-existing failures on the base:** none seen in the suites run. The full kbuild suite and the producer tests pass
  with no failures.
