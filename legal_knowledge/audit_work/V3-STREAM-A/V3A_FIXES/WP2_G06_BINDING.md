# V3A-02 (P1): bind G06 to the derivative actually served (area WP2_G06_BINDING)

**Finding addressed:** V3A-02 only. This report records fixes and evidence. It does **not** close the finding: Codex owns
the rerun and the disposition. Nothing under `V3-INDEPENDENT-ASSURANCE/` was changed.

- **Branch:** `claude/v3a-02-g06-binding` (local only: no push, no PR, no merge)
- **Base:** `e99a368a` (`claude/v3-streamA-exec`), which already contains IR-1/IR-2 (`dfe9fae8`)
- **Commit:** see the coordinator report (the commit that adds this file)

## 1. Defect in one line

G06 verified one set of bytes (the native page-rederive text), while S4/S5, the text store, the index and the UI used
other bytes (page OCR) for all 113 WP-2 copies. Before this branch, only the importer (IR-1) compared the two.

## 2. What changed, layer by layer

Rule at every layer: a copy with an eligible effective admission is served only if the text the release selects for it
is exactly the `derivative_sha256` of its effective G06 receipt. The receipt itself is bound by the existing contract
rules to the identity's declared derivative, with its pipeline, methods and coverage (`receipts.py` DERIVATIVE_VERIFICATION
and `rules.py` G06 checks), and the site recomputes its unit hashes from the bytes.

| Layer | Before | Now |
|---|---|---|
| **S4 bundle** (`app/kbuild/mimamsa_kbuild/release.py`, `stages.py`) | declared every eligible copy served | `g06_binding()` joins v1 `derived_text` to the effective G06 receipt. An unbound copy is **declared quarantined**, reason `SERVED_TEXT_NOT_G06_BOUND` (new `g06_unbound` input to `source_accounting`). S4 writes `G06_BINDING.json` (audit record, not shipped) with counts and the unbound copies. S9 recomputes the same declaration from the signed bundle, so the byte-equality check on the register also covers the binding. |
| **S5 reference import** (`stages.py`) | trusted the importer's report | `site_g06_binding()` reads back the site's materialised generation. For every served C16 copy it checks: the servable derived_text record's hash; the `derived/<sha>.txt` file actually present; and the G06 derivative in the materialised `corpus-v2/admissions.jsonl`, after re-hashing that file against the generation's `c16.files` digest. Any mismatch, or a copy S4 found unbound that the site serves, **refuses S5** (`BUILD_G06_BINDING`). `REF_IMPORT.json` records the counts. |
| **Import** (`app/importer`) | IR-1 (`dfe9fae8`) | unchanged; it is now covered end to end through a signed bundle (tests below) |
| **Load / activation / S6** (`GenerationStore.cs`) | loaded any servable derivative that re-hashed | `GenerationStore.Load` recomputes the G06 binding of every served C16 copy from the digest-checked materialised admissions. This does not trust the importer's verdicts. A copy whose selected derivative is other bytes is **not loaded at all**: no document, text, passages, candidates or held copy. The issue is counted as `C16_SERVED_TEXT_NOT_G06_BOUND`. Absent or altered admissions mean no binding at all, counted `C16_ADMISSIONS_UNVERIFIED`. The filtered derivative set feeds the disk text store's source digest, so an earlier store cannot be adopted for it. A post-load pass covers both store paths again. The same `Load` serves the web start, the staged-generation verification before an activation switch (`GenerationStaging`, `Program.cs` swap) and KBuildAccel S6, so the index, graph and text store are built only from bound text. |
| **API projection** (`Models.cs`, `Api.cs`, `Api.Graph.cs`, `Api.Workspace.cs`) | `quoting_permitted` = producer flag | `DocumentRecord.TextBinding` (`G06_BOUND`, `NOT_C16_GOVERNED`, null when no text; `UNBOUND` is never served). `DocumentRecord.QuotableText` is now the single quotation gate: producer permission **and** a bound derivative. The document and text endpoints project `text_binding` and `quoting_permitted = QuotableText`, through the new `Api.DerivativeProjection`. Graph quotes and workspace excerpts and exports use `QuotableText`. |
| **Research UI** (`research.js`) | gated on `quoting_permitted` | `quotableText(doc)` additionally requires `text_binding` to be `G06_BOUND` or `NOT_C16_GOVERNED`, so a missing binding fails closed. The provenance panel says when the text is the receipt-verified derivative. |

Both read-backs (S5 and GenerationStore) accept the contract's file names `admissions.jsonl` and shards
`admissions.NNNN.jsonl`. Every listed admissions file must re-hash to the generation's `c16.files` digest. A
generation that serves no C16 copy needs none.

### Design decisions

- **Binding at load is recomputed from signed, materialised exchange bytes, not from a new generation.json field.**
  - No importer output format changed, so the committed `c16_b01` fixture site and older generations stay valid.
  - Older generations are re-checked when loaded, not trusted.
- **S4 narrows rather than refuses.** A build pinning `95dfc4c6` still completes. It declares the 113 copies
  quarantined, and the site's recomputation then equals the declaration, which the test checks.
- **Pipeline names are not compared.** On the corrected MKR-2 S4 tree, the v1 `pipeline` name/version differs from the
  identity derivative's `pipeline_name/version` for **all** 1,069 eligible copies, bound ones included. Comparing them
  would refuse every copy, so the binding is by hash; the receipt binds the identity derivative and its processing
  chain.

### Deliberately not changed

- The importer (IR-1/IR-2 are already in the base), the contract, schemas, receipts and producer tools.
- The D-3 successor generation and its publication.
- No corpus rebuild.
- **Open item, owner decision needed:** see section 5 (item 1) on the quoting flags.

## 3. Tests

### Negative (must fail closed)

| Test | Layer | Adverse case |
|---|---|---|
| `app/importer/tests/test_v3a02_g06_binding.py::test_signed_bundle_with_substituted_ocr_selection_is_quarantined` | import | A correctly signed bundle: valid exchange and receipts, and the G06-verified bytes are shipped and verified. Its v1 layer selects another, OCR-style text. Result: imported, but the copy is QUARANTINED with `C16_SERVED_TEXT_NOT_G06_BOUND`. The document is not servable; it is listed in `denied` and not in `served_copies`; it is not a held copy; and the substituted hash appears nowhere in `servable`/`item_document`. The site register narrows it (`SITE_QUARANTINED`). |
| `…::test_substituted_selection_with_other_page_layout_is_never_served[2]` | import | A dropped page leads to quarantine. An extra page is refused at v1 text verification. In neither case is the substituted text served. |
| `app/kbuild/tests/test_v3a02_g06_binding.py::test_g06_binding_unit` | S4 | Other text selected; two texts selected; G06 naming nothing; a superseding revision; ineligible and ungoverned copies. |
| `…::test_s4_declaration_quarantines_the_unbound_copy_and_the_site_agrees` | S4 + import | The build declares the copy quarantined, the signed bundle imports, and the site's recomputed counts equal the declaration (`compare_declared` is clean). Without the check, the build would declare it served. |
| `…::test_s5_read_back_refuses_a_substituted_selection` | S5 | The importer is bypassed and the on-disk selection is replaced by re-hashed OCR text. Refused. |
| `…::test_s5_read_back_refuses_rewritten_admissions` | S5 | The materialised G06 receipt is rewritten to match the substitution. The digest breaks and the stage is refused. |
| `…::test_s5_read_back_refuses_a_swapped_derived_file` | S5 | The file under the bound name holds other bytes. Refused. |
| `C16V3a02G06BindingTests.ASubstitutedOcrSelectionIsRefusedAtLoad(memory, disk)` | load / activation | The served C16 copy's derivative is substituted with a well-formed OCR-style text. Its record is re-hashed, so every older B1 check passes. Result: the document is absent in both text stores and in staged-generation verification; it is not a held copy; and the rest of the generation still loads. |
| `…RewritingTheMaterialisedAdmissionToMatchTheSubstitutionIsRefused` | load | `C16_ADMISSIONS_UNVERIFIED`; the copy is absent |
| `…AMissingMaterialisedAdmissionsFileFailsClosed` | load | the same |
| `…TheProjectionOfAnUnverifiedDerivativeIsNeverQuotable` (5 cases) | API projection | `UNBOUND` or no binding never gives `quoting_permitted=true`, even when the producer flag is true |

### Positive

- `test_positive_the_bound_selection_is_served`: the bound selection is served, and its file hashes to the G06 derivative.
- `test_s5_read_back_passes_a_bound_site`.
- `C16V3a02G06BindingTests.BoundCopiesStillServeWithTheirBindingProjected`: G06_BOUND, 2 pages, projection `text_binding`.
- The existing `C16ImporterSiteTests` and `TextStoreTests` are unchanged and pass.

### Suite results (same machine; before = base `e99a368a` code in this worktree)

| Suite | Command | Before | After |
|---|---|---|---|
| importer | `cd app/importer && python -m pytest -q -p no:cacheprovider tests --basetemp <SCRATCH>/…` | 355 passed | 359 passed (+4 new) |
| contract | `cd app/contract && python -m pytest -q -p no:cacheprovider tests --basetemp …` | 539 passed, 9 failed | 539 passed, 9 failed (same 9) |
| kbuild | `cd app/kbuild && python -m pytest -q -p no:cacheprovider tests --basetemp …` | 192 passed | 198 passed (+6 new) |
| .NET (Release) | `MIMAMSA_TEST_SITE=<DATA>/ir-syn/site MIMAMSA_TEST_MAP=<DATA>/ir-syn/fixture_map.json dotnet test app/b1/tests/Mimamsa.Tests -c Release` | 557 passed, 89 failed (646) | 567 passed, 89 failed (656) |
| .NET focused | the same with `--filter "FullyQualifiedName~C16V3a02G06BindingTests\|FullyQualifiedName~C16ImporterSiteTests\|FullyQualifiedName~TextStoreTests"` | n/a | 40 passed |

**Pre-existing failures, identical before and after:**
- **Contract:** the 9 `test_bundle` Windows path-hazard and symlink tests. They are recorded as pre-existing in `dfe9fae8`.
- **.NET:** 89 failures, and the list is identical byte for byte before and after.
  - 88 are `MIMAMSA_TEST_DB is required`. The private PostgreSQL cluster was not running, and this agent did not start it.
  - 1 is `MidTransferWithdrawalTests`, which needs the `_xfer` database.
- Because of the missing database, the HTTP-level API tests did not run (HttpTests, WorkspaceStudioTests, SafetyHttpTests). The projection is covered instead by `Api.DerivativeProjection` and `DocumentRecord.QuotableText` unit tests. A DB-backed rerun remains open (section 5).
- `research.js` passes `node --check`. There is no JS unit harness for the research UI.

## 4. Codex's adverse case reproduced against the fix (read-only)

`legal_knowledge/audit_work/V3-STREAM-A/V3A_FIXES/wp2_g06_binding_repro.py --build <BUILD> --inventory
legal_knowledge/audit_work/V3-STREAM-A/WP2/WP2_INVENTORY.jsonl --site-readback`, on the corrected MKR-2 build
`B-20261208-mkr2c-78d21136` (copy at `<SCRATCH>/v3int/s5s9/out/build/…`, only read):

| Check | Result |
|---|---|
| S4 `g06_binding` over `S4/tree` | 1,069 eligible copies serve text: **956 bound, 113 unbound**; unbound set **equals** the 113-copy WP-2 inventory |
| S5 `site_g06_binding` over that build's reference site, imported before IR-1 | 1,068 served C16 texts checked; **113 issues `BUILD_G06_BINDING`**; flagged doc ids **equal** the WP-2 inventory. A rebuild with this branch would therefore declare the 113 quarantined at S4 and refuse S5 if any were still served. |

## 5. Residual limits and open items

1. **Quoting-flag disagreement (owner decision; not changed).**
   - On the same S4 tree, the bound identity derivative declares `quoting_permitted=false` for all 956 bound copies.
   - The v1 `derived_text` says `true` for 763 of them.
   - The gate here keeps the v1 flag and adds the binding requirement. Making identity quoting permission also
     control quotation would withdraw quotation from 763 copies. That is a policy change, and it overlaps V3A-03.
2. **113 copies are unserved until the D-3 successor (`ef6a2cc9`) is published and built.** This is the intended
   fail-closed state.
3. **Heavy verification still to do, with the coordinator's go-ahead:**
   - an S0–S9 build on the successor generation, expecting 1,069 bound, 0 unbound and S5 checked 1,069;
   - a build on `95dfc4c6`, expecting 113 declared quarantined and S5 passing;
   - a GenerationStore load of the resulting site.
   - Estimated cost: one corrected MKR-2 build window, about the earlier S0–S9 time and E: footprint.
4. A DB-backed .NET rerun (private cluster, `c16_ir_dbtests.ps1 -Configuration Release`) for the HTTP projection paths.
5. `GenerationStore` reads the materialised `corpus-v2/admissions.jsonl` once per load. That is small for the real
   corpus (3,748 admissions) and was not measured at scale.
