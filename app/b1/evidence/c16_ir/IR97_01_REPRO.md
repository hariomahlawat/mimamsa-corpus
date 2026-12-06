# C16-IR97-01: reproduction and closure evidence (development)

**Pre-fix reproduction.** The harness is `IR97_01_PreFixModelBindingRepro.cs.txt`. Its slot loader mirrors the pre-fix `Program.LoadSlot`: the slot is keyed by knowledge id and scored by `VerifiedVectors.Load` with the process-start embedder. It ran against `a6dba5e1` with the real activation engine, participant, GenerationHost and VerifiedVectors. The setup is three verified model releases over the real SYN generation: M1 and M1b share one model, and M2 is a different model.

| Transition (process embedder = M1's model) | Pre-fix result |
| --- | --- |
| MODELS M1 → M2 (another model) | **OPEN**; `pin.Models=M-ir-bind-2`, `pin.SemanticSearch=True`; **requests scored by: installed model M-ir-bind-1** |
| MODELS M1 → M1b (another release, same model) | **OPEN**; `pin.Models=M-ir-bind-1b`, `pin.SemanticSearch=True`; **requests scored by: installed model M-ir-bind-1** |

**Root cause.**
- `GenerationHost.AttachTo` discarded the model argument of PREPARE and OPEN, so slots were keyed by knowledge id only.
- `LoadSlot` used the process-start embedder.
- `VerifiedVectors.Load` took the first installed model whose sha matched that embedder, not the active or pinned model release.

**Correction.**
- New `SlotModelBinding.cs`; changes to `GenerationHost.cs`, `Program.cs`, `VerifiedVectors.cs` and `SiteInspector.cs`.
- Slots are keyed by (knowledge id, model release id). PREPARE and OPEN pass both, so a model-only transition loads and switches to a new slot.
- The scorer is built only from the vectors bound to that model release: `VerifiedVectors.Load(modelRelease:)`, path B restricted to `models/<release>`, path A only for that release's model.
- If a pair has semantic search enabled but its release's model is not this process's embedder, the slot fails with `MODEL_NOT_SERVABLE`:
  - PREPARE refuses the transition (`PARTICIPANT_NOT_PREPARED`), and the old pair keeps serving;
  - a restart onto such a head does not serve (fail closed).
- The start-up slot is bound to the start-up MODELS pointer.
- A request uses the semantic path only if its pin allows it and its slot carries a scorer bound to the pin's model.

**Regression tests** (`app/b1/tests/Mimamsa.Tests/C16IrModelBindingTests.cs`; all pass post-fix):
- `A_model_only_transition_to_another_model_is_refused_at_PREPARE_and_the_old_pair_keeps_serving`: an in-flight M1 request is unaffected.
- `A_model_only_transition_rebinds_the_slot_and_scorer_to_the_new_release_and_an_in_flight_request_keeps_its_own`: M1 → M1b, then rollback to M1. The scorer identity is checked on each slot, and the old slot is released after its last lease.
- `A_restart_onto_a_pair_this_process_cannot_score_does_not_serve_and_a_matching_process_serves_it_bound`.
- `The_scorer_of_a_pair_is_built_only_from_that_model_release`.

**Updated source-structure checks** (`C16S3bServingTests`): one loader path (Program → `SlotModelBinding.Scorer` → `VerifiedVectors.Load(modelRelease: bind)`); start-up and LoadSlot are both bound. The swap rig sets `ModelPart = _ => null`, matching a process without an embedder.

**Affected suites, local** (Windows, Debug, fixture site and private development PostgreSQL):
- C16S3*, C16S4*, Activation*, C16Ir* and Hybrid*: 192/193 pass.
- The one failure is the C16S3dSwapTests rollback GC/WeakReference assertion. It also fails on the untouched pre-fix code on this host in a Debug build, so it is not caused by this change. CI is authoritative.
- C16S3dWebTests (real web process, in-process swap, boundary on every surface): pass.

**Residual risk.**
- No web-process journey runs with hybrid and activation both enabled. `Program`'s wiring is covered by the binding tests above, the source-structure checks and the S3-D web swap journey.
- MKR-1 is lexical-only and is unaffected.
