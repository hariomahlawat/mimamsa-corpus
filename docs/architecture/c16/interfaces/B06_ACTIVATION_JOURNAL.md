# B06 activation journal interface

**Schemas:** `ACTIVATION_JOURNAL_RECORD_SCHEMA.json`, `ACTIVATION_SCENARIO_SCHEMA.json`, `ACTIVATION_SCENARIO_OUTCOMES_SCHEMA.json`.

**Reference:**
- `activation.py`: the state machine from contract 2.0, unchanged;
- `scenarios.py`: the harness for the protocol parts below.

**Fixtures:** `v2_1/activation_scenarios/`.

## 1. Journal records

The journal is `journal\journal.jsonl`, append-only:
- **Format.** One canonical JSON record per line, LF-terminated, flushed (`FlushFileBuffers` or fsync) **before** the next effect.
- **Steps.** These match `activation.py`: BEGIN (target, from, to, action), DECIDED (**the single commit decision**), OPEN (with the exclusion sequence applied), and ABORTED. The effects in between (views and publication rows, pointer files, exclusion application, activation log) are idempotent and are reconstructed by recovery. They are not journal steps.
- **Chain.** Each record carries `previous_record_sha256`, the sha256 of the previous line's bytes.
- **Writer.** Each record carries `writer {writer_id, lock_epoch}`. A record with a lower epoch than one already seen is refused: a stale writer cannot append after a takeover.
- **Torn tail.** An unterminated or unparseable **last** line is absent; the next writer truncates it during recovery.
- **Corruption.** Any other damage (a broken chain or an unparseable line in the middle) is corruption: recovery fails closed and nothing is served.

## 2. Single writer

The **activation tool** is the only journal writer. Exclusion acceptance takes the same lock.

**The lock** is an exclusive journal file lock plus a PostgreSQL advisory lock, with a lock record `{writer_id, pid, epoch, heartbeat}`:
- **Contention.** A live holder blocks other writers (`LOCK_CONTENDED`).
- **Takeover.** A dead holder, or one whose heartbeat is older than `lock_stale_after_seconds` (configurable), is taken over with epoch + 1.
- **After takeover.** The new writer must `recover()` before any transition. The old writer's transitions are refused (`NOT_LOCK_HOLDER`).
- **A writer that loses the lock mid-transaction** (C16-IR101-01, re-review (b)). After BEGIN, a writer that can no longer journal ABORTED or DECIDED does not report the transaction as aborted: it refuses with `RECOVERY_REQUIRED` ("left in flight"). The journal holds BEGIN only and the site is not OPEN; the next lock holder's `recover()` rolls the transaction back.
- **Keep-alive.** While the tool waits on PREPARE, ENTER_SWITCHING and the evidence re-validation, a keep-alive thread beats the heartbeat; every beat is an ordinary authorised heartbeat. The first failed beat is latched. A failure latched after BEGIN aborts the transaction.
- **No BEGIN after a keep-alive failure** (C16 round 3, R3-01). The keep-alive scope has one gate. Every periodic beat holds it from before it takes `LOCK.guard` until its outcome is published (a failure is latched before the gate is released). BEGIN is committed under the same gate, then the guard (lock order: gate → `LOCK.guard`), and checks for a latched failure inside both. So a beat that failed in the guard, while taking it, or while it unwound is always latched before BEGIN's check. A beat still running when BEGIN needs the gate is waited for, up to the join bound; past it the writer is poisoned (below).
- **The database lock session is used only under `LOCK.guard`** (MKR1-ACT-02). A beat's lock verification and every database effect (DB_APPLIED, reconcile, restore) run on it under the guard. The read-only staged-evidence re-validation, which a transition runs outside the guard while the keep-alive is active, opens its own session. Two statements on one session would collide and be reported as a lost lock.
- **Writer poisoned (stuck heartbeat)** (C16-IR101-02, re-review). A beat that does not return within its bound (the first beat included) leaves the writer **poisoned**. Typically such a beat is blocked in database lock verification or in I/O while holding `LOCK.guard`. Threads are never aborted, so the stuck beat may keep `LOCK.guard` and the database session.
  - From then on the writer makes no authorised action; it fails with `WRITER_POISONED` without waiting on the guard. It writes no further heartbeat, so its record goes stale, and it never disposes its database lock or lease file under the running beat.
  - The activation tool reports `WRITER_POISONED` and exits with **exit code 4**. The process is the unit of recovery. This holds from the first beat on (C16 round 3, R3-06): every refusal of a poisoned writer, including a first beat that never finishes and a commit that cannot get the keep-alive gate, carries `WRITER_POISONED` (the message names `KEEPALIVE_STUCK`); one mapping (`ActivationCli.ExitCodeFor`) gives the exit code.
  - **Limits.** A beat that had already passed its holder check when the writer was poisoned may still complete its write if its I/O resumes: there is no promise of zero late heartbeats during an arbitrary I/O stall. Only the keep-alive scope is bounded: the synchronous heartbeat at the start of a transition and other holder verifications are not, so a command as a whole is **not** globally time-bounded. Supervised process termination remains the recovery mechanism.
  - **Operator procedure:**
    1. Make sure the tool process has ended. If it has not exited (for example, it is hung in the OS), terminate it: `Stop-Process` / `kill -9`.
    2. The OS releases `LOCK.guard`, the lease file and the database session.
    3. Run the tool again (`status`, then `recover`). It takes the lock over once the old heartbeat is older than `lock_stale_after_seconds`, and recovers any transaction left in flight.
    4. Nothing else needs repair. Do not delete lock files by hand.
  - Process-level tests: `C16RrActivationTests.IR101_02e_…` (a host process with a stuck beat blocks the site until it is killed; another writer then takes over, recovers and activates) and `R3_06_…` (a stuck first beat: the process reports `WRITER_POISONED` and exits 4 by itself; another writer recovers and activates).

## 3. Local authenticated control channel (activation tool ↔ web service)

The channel is a named pipe `\\.\pipe\mimamsa-activation` (a Unix socket on Linux CI).

**Access:**
- The ACL allows only the activation tool's service identity (connect) and the web service identity (serve).
- Each side verifies the peer's process identity, using the client process id and its token SID.
- Messages carry the current `lock_epoch`, and a lower epoch is rejected.
- Nothing on the channel is reachable from the network.

| Message | From → to | Meaning |
| --- | --- | --- |
| `ENTER_SWITCHING {txn_id, lock_epoch}` | tool → web | stop admitting new requests (503), drain admission |
| `ACK_SWITCHING {txn_id, admitted_stopped, pinned}` | web → tool | required **before BEGIN**; no ack means the transition is refused and nothing is journaled |
| `OPEN {txn_id, knowledge, models, exclusion_seq}` | tool → web | load the journal head, swap services, release the old generation once its last pin is released |
| `ACK_OPEN {txn_id}` | web → tool | serving the new head |
| `PING / PONG {lock_epoch}` | both | liveness |

**Participant loss.**
- Lost **before BEGIN:** the transition is refused.
- Lost **after DECIDED:** the decision stands and the tool rolls forward. The web service, on restart or reconnect, refuses to serve until the journal shows no in-flight transaction and its loaded generation equals the journal head.

## 4. Reader pins and the response boundary

- **Pins.** Every request pins `{knowledge generation, model generation, exclusion sequence}` (`Site.pin`). A pin is refused while a transition or recovery is in progress, while the exclusion reader is unhealthy, or while the participant is not on the journal head.
- **Response boundary.** Every response is filtered by the **current** exclusion state (`Site.respond`). An exclusion accepted after the pin is never bypassed.

## 5. Exclusion reader (I-6)

This is a read-only .NET reader of the Python ExclusionStore's latest effective state:
- **Signature.** Verified against the trust list (purpose `register`).
- **Monotone sequence.** The reader remembers the highest sequence seen.
- **Fail closed.** No pins, no responses and no transitions when the store is missing, the signature is invalid, or the sequence regressed (a store older than what has been seen or applied).
- **Never restored.** It is not restored from backup (arch §10).

## 6. Shared conformance scenarios

**The scenario file** (`ACTIVATION_SCENARIO_SCHEMA`) holds:
- the initial site state;
- a list of steps `{op, args, expect_error}`;
- hand-written `assert_final` invariants.

**The expected-outcomes file** (`ACTIVATION_SCENARIO_OUTCOMES_SCHEMA`) is bound to the scenario by its canonical sha256. It holds the **observable trace** after every step:
- pointers, views, state and serving;
- journal steps, publication rows and log length;
- the applied and store exclusion sequences;
- the installed set and pin count;
- the temp-empty flag, exclusion-reader health and lock epoch;
- the last response.

**Both** `scenarios.run_scenario` and the .NET implementation must reproduce the trace exactly. The test asserts the trace, the `assert_final` invariants and the expected errors.

| Scenario | Covers |
| --- | --- |
| SC01–SC07 | a crash after each of BEGIN … OPEN; no serving until recovery; recovery is idempotent |
| SC08 | an exclusion arriving mid-switch, applied before exposure |
| SC09 | lock contention |
| SC10 | a stale process that dies; takeover, mandatory recovery, the dead writer refused |
| SC11 | a stale heartbeat takeover |
| SC12, SC13 | participant loss before BEGIN and after DECIDED |
| SC14, SC15 | a torn DECIDED (abort) and a torn OPEN (roll forward again) |
| SC16 | corruption fails closed |
| SC17 | a pinned reader and a new exclusion at the response boundary |
| SC18–SC20 | the exclusion reader: missing, regressed and bad signature, all failing closed |
| SC21, SC22 | a model-switch crash; a model without vectors refused |
| SC23 | rollback with distinct retention and a protected recovery target |
| SC24 | restore follows the journal head |
| SC25 | measured disk preflight refusal |
| SC26–SC31 (2.1, CP-1 gap 2) | lexical-only releases and model compatibility (section below) |

## Model compatibility for lexical-only knowledge releases (2.1 addition, CP-1 gap 2)

**Which rule applies.** Frozen arch §8 says "a KNOWLEDGE transition needs the active model's vectors for the target". For 2.1 this applies to every release **except** a lexical-only one, for which the rule below governs. Why: a lexical-only release has no vectors by construction, so the 2.0 wording forces a site to stage a placeholder model (CP-1 had to). Nothing a FULL release requires is relaxed.

**Lexical-only.** A knowledge release is lexical-only when it declares no VECTOR_PACK component, its `capability.accounting` VECTOR_PACK entry is `OMITTED_DEGRADED`, and `capability.declared_service_level` is `DEGRADED_LEXICAL_ONLY`. The release schema already forbids it to promise semantic search (N37). A release whose vector pack fails verification and is activated ACTIVE_DEGRADED under B04 rule 2 is gated the same way: its effective level is lexical-only.

**Gate (`activation.Site.model_gate`):**

| Rule | Target | Requirement |
| --- | --- | --- |
| M1 (2.0) | MODELS | the model is staged **and verified**. An unverified placeholder is never activated |
| M2 (2.0, extended) | MODELS | the model has verified vectors for the active knowledge generation. **2.1:** not required when the active knowledge is lexical-only |
| K1 (2.0) | KNOWLEDGE, not lexical-only (FULL, or vectors declared) | an active model exists, is verified, and has verified vectors for the target. No model: refused |
| K2 (2.1) | KNOWLEDGE, lexical-only | activatable with **no model** (MODELS pointer null) or with a model without vectors for it. The model is not consulted |

**Semantic search** (`Site.semantic_search_enabled`) is on only when the site is serving, the active knowledge is not lexical-only, and the active model is verified with verified vectors for it. Otherwise only lexical search is served, and semantic search stays disabled until a release with vectors and a matching model is active (SC27).

**Scenarios.** `initial.models` may be `null`, and a new optional `initial.lexical_only` list names lexical-only generations. Scenarios that declare `lexical_only` (SC26–SC30) also observe `semantic_search` after every step. SC01–SC25 do not declare it, so their files and expected traces are byte-identical to before and their meaning is unchanged.

| Scenario | Proves |
| --- | --- |
| SC26 | no model installed: a lexical-only release activates and serves; semantic off |
| SC27 | a verified model without vectors for a lexical-only release does not block it; semantic search returns with a release with vectors |
| SC28 | a release with vectors is still refused when the active model has no vectors for it |
| SC29 | no model installed: a release that is not lexical-only is refused |
| SC30 | over lexical-only knowledge, an unverified placeholder model is refused and a verified model without vectors is accepted; semantic off |
| SC31 | K1: an active model **with** vectors for the target but **not verified** refuses a release with vectors; a lexical-only release beside it activates (K2 does not consult the model) |

The reference `model_gate` checks K1's "verified" explicitly from 2.1 (fix to match this table). The 2.0 model only checked vectors. That gap was unobservable in SC01–SC25, which never have an unverified active model, so their traces are unchanged.

**What B06 (.NET) must change:**
1. Allow the MODELS pointer (`MODELS_ACTIVE`, the journal `models` field, pins and `OPEN {…, models}`) to be **null** when no model is installed. Never synthesise or stage a placeholder model.
2. Classify the target release as lexical-only from its verified `KNOWLEDGE_RELEASE.json` (no VECTOR_PACK component, VECTOR_PACK accounted `OMITTED_DEGRADED`, `declared_service_level` `DEGRADED_LEXICAL_ONLY`) or from its B04 ACTIVE_DEGRADED vector outcome, and record the classification in the staged generation.
3. Replace the "active model has vectors for the target" check with K1 and K2, and the MODELS check with M1 and M2 as above.
4. Derive semantic-search availability per pin from `semantic_search_enabled`, and disable the semantic path, including query embedding, when it is false.
5. Run SC26–SC31 with the extended runner: read `initial.lexical_only`, accept `models: null`, and emit `semantic_search` in the trace only when `lexical_only` is declared.

## In-process generation swap: PREPARE (2.1 addition, C16 Stage 3 S3-D)

**Flag.** Additive to the journal *records* (2.0 records are unchanged). It is **not** wire-compatible across mixed
versions of the tool and the web (independent review C16-IR97-03): see "Channel protocol versions" below. The reference
model and SC01–SC31 are unaffected: a participant without an in-process swap has nothing to prepare and answers PREPARED
at once (the .NET default), so every scenario trace is byte-identical.

| Message | From → to | Meaning |
| --- | --- | --- |
| `PREPARE {txn_id, target, to}` | tool → web | **before ENTER_SWITCHING**: load and verify the target's services (generation store, disk text store, disk index, graph, eligibility, search) beside the serving ones; admission continues on the old generation meanwhile |
| `PREPARED {txn_id, prepared, reason}` | web → tool | `prepared: false` (load or verification failed, or the residency budget is exhausted) means the transition is refused (`PARTICIPANT_NOT_PREPARED`) and **nothing is journaled**; the old generation keeps serving |

**Rules (web participant).**
- OPEN re-reads the journal head from disk as before and then switches to the prepared services in one step under the
  participant lock; a head that is not resident (restart, recovery roll-forward) is loaded outside the lock while nothing
  is admitted (fail closed).
- Every request is served wholly by the generation of its pin; the previous generation's services are released when its
  last pin is released.
- At most two generations are resident (serving plus one more); a third waits for the old one to drain, up to a bounded
  time, and is then refused. This bound requires the disk text store and the disk index in activation mode.

### Channel protocol versions and the upgrade requirement (C16-IR97-03)

| Protocol | Messages | Shipped in |
| --- | --- | --- |
| 1 | HELLO (no `protocol` field), ENTER_SWITCHING, OPEN, PING, QUERY_PINS | C16 Stages 1–2 |
| 2 | adds `protocol: 2` and `capabilities: ["PREPARE"]` in HELLO; PREPARE / PREPARED; **ENTER_SWITCHING only for the transaction most recently PREPARED, under the same lock epoch** (C16-RR-05) | C16 Stage 3 onward |

| Tool / web participant | Protocol 1 web | Protocol 2 web |
| --- | --- | --- |
| **Protocol 1 tool** | works (Stage 1–2 behaviour) | **refused**: the participant answers ENTER_SWITCHING with `PARTICIPANT_NOT_PREPARED` (the tool reports `PARTICIPANT_UNAVAILABLE`); before BEGIN, so nothing is journaled and admission never stops |
| **Protocol 2 tool** | **refused**: the tool reads HELLO, finds no protocol 2, and refuses with `PARTICIPANT_PROTOCOL_MISMATCH` before sending any message; nothing is journaled | works |

**Future versions** (C16-IR97-03, re-review (b)). The tool accepts exactly its own protocol version. A participant that announces any other version is refused with `PARTICIPANT_PROTOCOL_MISMATCH` before any message is sent. This applies to a newer version too, because no compatibility is negotiated.

**Preparation binding** (C16-RR-05). The participant keeps at most one preparation, bound to the lock epoch, the transaction, the target pair and the serving head at PREPARE time.
- After the (possibly slow) load, the epoch is re-checked. A PREPARE whose epoch was superseded meanwhile is refused (`STALE_EPOCH`) and replaces nothing.
- ENTER_SWITCHING is accepted only for the same epoch and transaction, with the serving head unchanged.
- The preparation is used once. It is cleared by a newer PREPARE, a lock-epoch advance, OPEN, a reload and a lost channel.
- A request for another transaction does not consume it.
- **Bound to the connection** (C16 round 3, R3-03). The preparation also records the control session (the HELLO nonce of the connection that sent PREPARE). ENTER_SWITCHING is accepted only on that session. When a connection ends, the participant clears that session's preparation only (another connection's is untouched) and resets the switching state only if that connection had entered it. A PREPARE overtaken by a newer PREPARE while it was loading is refused (`SUPERSEDED_DURING_PREPARE`) and replaces nothing, even when the head is unchanged.

**Upgrade requirement.** The activation tool (`Mimamsa.Activation`) and the web application are one application release
and are upgraded together while no transition is in progress (the site OPEN, no writer holding the lock). There is no
negotiation down to protocol 1: PREPARE is never skipped, by the tool or by an in-process participant
(`DirectParticipantLink` reaches the same participant rule). Tests: `ControlChannelTests`
(`A_protocol_2_tool_refuses_a_protocol_1_participant_before_anything_is_journaled`,
`A_protocol_1_tool_that_never_sends_PREPARE_is_refused_by_the_participant_before_BEGIN`,
`An_in_process_participant_never_accepts_a_skipped_PREPARE`).

**What the model does not prove.** It proves the protocol. Real fsync, PostgreSQL transactions, process kills and concurrent requests remain FG-JOURNAL-DURABILITY for the .NET implementation (B06), which runs these same files.

## Site-operation protocol: DELTA import, retention and activation (C16-IR101-03)

The Python importer and the activation tool share one site. Their coordination is defined in `Mimamsa.Core.Activation.SiteOperations` and `mimamsa_importer/siteops.py`. Both must use the same file names and the same lock offset; a test enforces that.

| Element | Rule |
|---|---|
| `SITE_OPERATION.lock` | OS byte-range lock at offset 2^30. The importer holds it while it reserves a base, and while it re-checks the base and publishes (the rename into `generations/`). Prune holds it for its whole decision and removal. Waits are bounded: under contention the importer refuses (`SITE_OPERATION_CONTENDED`, unpublished generation quarantined) and Prune removes nothing. |
| Importer lock (C16-RR-02) | `SITE_OPERATION.lock` at offset 2^30 + 1, held by an importer for its whole import, step-0 recovery included. **Enforced operational constraint: one importer per site.** A second importer is refused `IMPORT_IN_PROGRESS` before it reads or writes anything. The activation tool never takes it. |
| `import-reservations/<release_id>.json` | `{record_kind: import_reservation, release_id, base_release_id, pid, token, created_at}`. Written under the site lock before the base is checked or read. The owner holds a byte-range lock on the file at 2^30 for the life of the import. Prune keeps the base of every live reservation. |
| Release (C16-RR-02) | Under the site lock, and only if the record still carries this importer's `token` (the publish path is already under the lock). If the site lock is contended at release, the owner lock is dropped and the record is left abandoned. A live record is never unlinked. |
| Abandoned reservation | A reservation whose lock can be taken. Prune or the next import moves it to `quarantine/import-reservations/` under the site lock; it is never deleted. |
| Publish re-check | Under the site lock, immediately before the rename: the base is retained, its manifest equals `base_manifest_sha256`, and under policy `active` it is still ACTIVE. Otherwise the import is refused and nothing is published. |
| Fail closed | An unclassifiable generation record (delta base unknown) or an unreadable live reservation: Prune removes nothing and logs why. |

**Linearisation.** A prune falls wholly before a publish (the re-check refuses the import) or wholly after it (the staged generation's delta record protects the base).

**ACTIVE pointer** (C16-RR-03). The activation tool writes the KNOWLEDGE pointer (`ACTIVE`) under the site-operation lock, inside the journal guard. A switch therefore also falls wholly before a publish, and the "active" re-check refuses the import, or wholly after it. ACTIVE never changes between the re-check and the rename. If the lock stays contended beyond its bound at the pointer write, nothing is written: the transaction stays DECIDED in flight and `recover` rolls it forward. **Every** KNOWLEDGE pointer write follows this rule (C16 round 3, R3-02), including recovery's reconciliation of a pointer that disagrees with the journal head: contended beyond the bound, recovery refuses (`SITE_OPERATION_CONTENDED`), writes nothing and leaves the site RECOVERING; it completes when run again after the import.

**Supported lock platforms** (C16 round 3, R3-05). Windows (byte-range locks per handle) and POSIX systems with open-file-description (OFD) locks (Linux). The importer refuses any other platform (`SITE_LOCK_UNSUPPORTED`) rather than fall back to a process-wide classic lock, which closing any descriptor of the lock file would silently release. The importer creates the site root and takes the importer lock before anything else, so an import into a new site is excluded too.

**Lock order.**
- In the tool: keep-alive gate (BEGIN only), `LOCK.guard`, then `SITE_OPERATION.lock` (Prune, the pointer write and recovery's pointer repair).
- In the importer: importer lock, then `SITE_OPERATION.lock`. The importer never takes `LOCK.guard`.
- There is no cycle, and every wait is bounded.

**Late refusal.** An import refused after validation can leave monotone effects only:
- write-once vault objects;
- entries added to the append-only C16 decision index;
- the quarantined unpublished generation;
- an abandoned reservation.

ACTIVE, published generations and existing vault bytes never change. See the `importer.py` docstring and `test_rr02_site_operations.py`.
