# Offline AI-assisted research, increment 1: deterministic claim/anchor verifier v0 (development branch, 2026-12-14)

**Status.** Branch `claude/ai-claim-verifier` (base candidate 1e6b88dd). Not wired into serving; no model, no network,
no protected evaluation material, no legal-authority promotion. Not merged. Owner directive Priority 4.

**Why this first.** A survey of the existing work found no generative model or synthesis in `app/b1`; hybrid ONNX
retrieval exists (off by default); the development evaluation sets are spent and the protected set must not be used.
The INT-F02 final-claim contract (`docs/architecture/intelligence/FINAL_CLAIM_VERIFICATION_CONTRACT.md`) requires a
deterministic barrier before any generated research output. v0 implements the source-only fallback: only verbatim,
anchored, servable, quotable passages survive; every generated claim is withheld. An LLM proof of concept needs owner
approval (model download and licence) and would sit behind this barrier.

## Review

**Fable adversarial review of c44b76bd**: 2 BLOCKING, 5 MATERIAL, 4 MINOR. Verdict: sound conservative scaffolding,
"not yet a faithful partial implementation of INT-F02". Fixed in r2 (see branch head):

| Item | Severity | Disposition |
| --- | --- | --- |
| 1 span splicing builds sentences the source never says | BLOCKING | Fixed: word boundaries, ≥ 3 words, overlap merge from source, fixed OMISSION marker between non-contiguous spans, unit and length caps |
| 2 CLAIM-03 test proved the opposite | BLOCKING | Fixed: renamed; v0 states CLAIM-01/03 and INT-12 are NOT met; always-present STATUS_EXCERPT_LIMITS; per-excerpt mid-sentence flags + STATUS_PARTIAL_SENTENCE |
| 3 owner/session/response/class proposer-supplied | MATERIAL | Fixed: server-built RequestContext; empty values refused |
| 4 Verify returned the pack | MATERIAL | Fixed: Verify returns reference + digest only; Deliver (digest required) is the sole accessor |
| 5 delivery re-check span-only | MATERIAL | Fixed: whole-page digest, title, quality flag, identity, quotable re-checked |
| 6 policy check vacuous | MATERIAL | Fixed: injected policy id + vocabulary digest; cross-version test |
| 7 registry not the contract's authorisation table | MATERIAL | Partly: bounded, random references, no empty packs; no expiry/revocation/durability — disclosed in the header, required before wiring |
| 8 vocabulary mutable by downcast | MINOR | Fixed: FrozenDictionary. Mixed-state reads across pages: accepted for v0 (no source snapshot API) |
| 9 surrogate split / digest collision | MINOR | Fixed: spans and titles must be well-formed UTF-16. Bidi/zero-width neutralisation is a renderer duty (not built) |
| 10 untyped exceptions | MINOR | Fixed: MALFORMED_PROPOSAL, SOURCE_ERROR, fail closed |
| 11 unit ids echoed | MINOR | Documented as untrusted proposer text |

**Verification.** 27 verifier tests; mutation checks (case-insensitive match, span text re-check, word boundary,
page digest, omission marker) each fail at least one test. Full suite at c44b76bd 911/911; at r2: see ledger.

**Before any wiring (not done):** durable authorisation table with expiry/revocation; renderer neutralising
bidi/zero-width characters; independent source-derived oracles for CLAIM-01/03 and INT-12; Fable differential
re-review of r2; owner approval for any model.

## Differential re-review of r2 (Fable) and r3

r2 (355780e6): full suite 917/917. Re-review: no BLOCKING; original items closed. Findings fixed in **r3 (8cbc4760)**:
- **R1** (MATERIAL) hyphen and number cuts. Spans may no longer cut inside a token: "bailable" taken from
  "non-bailable", or "000" from "1,000". Tested.
- **R2** (MATERIAL) mid-sentence flags. These are now conservative: `;` and `:` are not sentence ends, a single
  line break counts as a wrap, abbreviations and page edges are flagged, and the pack discloses that an unflagged
  excerpt may still be incomplete. Tested.
- **R3** an omission marker now separates any two excerpts.
- **R4** each page is fetched once per Verify, and Compose fails closed.
- **R5** (MATERIAL before wiring) the registry has expiry and a per-owner quota. Tested.
- **R6** strict UTF-8 digest; well-formed context; combining marks and symbol starts.
- Test names narrowed; the binding test covers all fields.

r3: 37 verifier tests; full suite **927/927**. Still open before wiring: durability/revocation, renderer
neutralisation, independent oracles (CLAIM-01/03, INT-12), owner approval of any model.
