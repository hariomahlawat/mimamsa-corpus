// V3 integration item 7: synthetic inputs for the research-layer journeys (project "research" in playwright.config.cjs).
// Mirrors ResearchLayerFixtureFiles in app/b1/tests/Mimamsa.Tests/V3ResearchAppIntegrationTests.cs: committed C2
// evidence-state records re-pointed at SYN documents (pinned by SHA-256 and bound to the served copy read from the SYN
// site's active generation), the committed C4 rendition metadata (no manual wording exists in it) and a synthetic private
// store holding invented canary words. Everything is written under the system temp directory, outside any Git tree.
const fs = require("fs");
const os = require("os");
const path = require("path");
const crypto = require("crypto");

const CANARY = "vorquil bramstead ulphine caddaway morrowick tessaline quorrin dabbleth snivvert oxbarrow plimmet garroway";
const WRONG_COPY = "c".repeat(64);

function servedCopy(site, docId) {
  const gen = fs.readFileSync(path.join(site, "ACTIVE"), "utf8").trim();
  for (const line of fs.readFileSync(path.join(site, "generations", gen, "records", "documents.jsonl"), "utf8").split("\n")) {
    if (!line) continue;
    const r = JSON.parse(line);
    if (r.doc_id === docId) return r.source_copy.sha256;
  }
  throw new Error(`${docId} is not in the active SYN generation`);
}

/** Writes the inputs once per process and returns the service settings (environment variables). */
function researchFixture(repoRoot, site) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "mimamsa-v3item7-e2e-"));
  const c2 = fs.readFileSync(path.join(repoRoot, "legal_knowledge", "audit_work", "V3-C2", "outputs", "PROVISION_EVIDENCE_STATES.v1.jsonl"), "utf8")
    .split("\n").filter(Boolean).map((l) => JSON.parse(l));
  const pick = (display, instrument, provision) => ({ ...structuredClone(c2.find((r) => r.display.state === display)), instrument_id: instrument, provision });
  const rows = [
    pick("UNVERIFIED_NO_ISSUE_RECORDED", "syn-s-act", "s.1"), pick("NOT_VERIFIABLE_RECORD_MISSING", "syn-s-act", "s.2"),
    pick("QUALIFIED_RECORDED_ISSUE", "syn-s-act", "s.3"), pick("BLOCKED_RECORDED_CONFLICT", "syn-s-act", "s.4"),
    pick("HISTORICAL_PROVISION_OMITTED", "syn-s-act", "s.5"), pick("UNVERIFIED_NO_ISSUE_RECORDED", "syn-s-rule", "r.1"),
  ];
  const bytes = Buffer.from(rows.map((r) => JSON.stringify(r) + "\n").join(""), "utf8");
  const sha = crypto.createHash("sha256").update(bytes).digest("hex");
  const evidence = path.join(dir, "evidence_states.jsonl"); fs.writeFileSync(evidence, bytes);
  const binding = path.join(dir, "research_binding.json");
  fs.writeFileSync(binding, JSON.stringify({ schema_version: "research_binding.v1", evidence_states_sha256: sha,
    bindings: [{ instrument_id: "syn-s-act", copy_sha256: servedCopy(site, "syn-s-act") }, { instrument_id: "syn-s-rule", copy_sha256: WRONG_COPY }] }));
  const recs = JSON.parse(fs.readFileSync(path.join(repoRoot, "legal_knowledge", "audit_work", "V3-C4", "MIML_ADMITTED_RENDITION_RECORDS.json"), "utf8"));
  recs[0].publication.mode = "TEXT_ALL_USERS"; recs[0].publication.decision_ref = "TEST-DECISION-SYNTHETIC-0001";
  recs[1].access.evidence_ref = CANARY;   // a field the locator loader drops; must never be shown
  const locators = path.join(dir, "miml_rendition_records.json"); fs.writeFileSync(locators, JSON.stringify(recs));
  const store = path.join(dir, "private-miml-store");
  fs.mkdirSync(path.join(store, "derived"), { recursive: true });
  fs.writeFileSync(path.join(store, "derived", recs[0].rendition_id + ".txt"), Array(20).fill(CANARY).join("\n"));
  return {
    Mimamsa__Research__Surface__Enabled: "true",
    Mimamsa__Research__EvidenceStates__Enabled: "true", Mimamsa__Research__EvidenceStates__Path: evidence,
    Mimamsa__Research__EvidenceStates__Sha256: sha, Mimamsa__Research__EvidenceStates__BindingPath: binding,
    Mimamsa__Miml__Locators__Enabled: "true", Mimamsa__Miml__Locators__RecordsPath: locators, Mimamsa__Miml__PrivateStorePath: store,
  };
}

module.exports = { researchFixture, CANARY };
