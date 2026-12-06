# C16-IR97-03: reproduction and closure evidence (development)

**Pre-fix (`a6dba5e1`).**
- **Protocol-1 tool → protocol-2 web (PREPARE skipped).** The participant accepted ENTER_SWITCHING for a transaction it had never prepared. Both regression tests below failed with "No exception was thrown": the transition went ahead without PREPARE, both through the pipe and in process.
  - `A_protocol_1_tool_that_never_sends_PREPARE_is_refused_by_the_participant_before_BEGIN`
  - `An_in_process_participant_never_accepts_a_skipped_PREPARE`
- **Protocol-2 tool → protocol-1 web.** The old server rejects PREPARE as UNKNOWN_TYPE and drops the connection. The tool reported the generic PARTICIPANT_UNAVAILABLE. This was fail-closed, but there was no protocol identification, version matrix or upgrade rule. The pre-fix server cannot be emulated without the new test seam, so this case is recorded from source: `ControlChannel.cs` default branch `Reject("UNKNOWN_TYPE"); return;`.

**Correction.**
- HELLO announces `protocol: 2` and `capabilities: ["PREPARE"]`.
- The tool refuses a peer below protocol 2 with `PARTICIPANT_PROTOCOL_MISMATCH` before sending any message.
- The participant accepts ENTER_SWITCHING only for the transaction most recently PREPARED (`PARTICIPANT_NOT_PREPARED`).
- The version matrix and the atomic-upgrade requirement are specified in `interfaces/B06_ACTIVATION_JOURNAL.md`, under "Channel protocol versions".
- A test-only seam, `ControlChannelOptions.EmulateProtocol1` (internal), emulates an older web.

**Tests.** The three matrix tests are in `ControlChannelTests`; the existing protocol-2/protocol-2 tests still pass. The local Activation, C16S3d, C16Ir and C16S3b suites pass 140/141; the one failure is the Debug-only GC assertion that also fails on pre-fix code on this host.
