// R1 M2: AI-assisted research page (/assistant), shown only when the session reports capability research_agent.
// Every passage shown is a verbatim quotation, text-matched by the server with a link to the exact page of the served copy. The
// optional AI reading (synthesis) appears only when the server enables it, always under its fixed label, with each
// sentence's citations linked to the passages. Nothing is stored client-side (no question text in storage).
import { api } from "./api.js";
import { h, append, clear, toast, typeLabel, fmtDate } from "./ui.js";
const add = (el, ...k) => append(el, k);

let inflight = null;

export function assistantPage(main, nav) {
  clear(main);
  const ta = h("textarea#ask-q", { rows: 3, maxlength: 1000, spellcheck: "true",
    placeholder: "Ask a research question in plain English, for example: When is disability pension payable if the disease was not detected at enrolment?",
    "aria-label": "Research question" });
  const btn = h("button.btn.btn-primary", { type: "submit" }, "Research");
  const status = h("p.muted", { role: "status", "aria-live": "polite" });
  const out = h("div#ask-out");
  const form = h("form.ask-form", ta, h("div.ask-actions", btn, status));
  add(main, h("div.page",
    h("h1", "Research assistant"),
    h("p.muted", "Runs entirely on this installation. Answers are verbatim passages from the published library, each matched character for character against its source page. Matching the text is not legal verification: relevance, currency and later treatment are not checked. A research aid, not legal advice."),
    form, out));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const q = ta.value.trim();
    if (q.length < 3) { toast("Enter a question of at least 3 characters."); return; }
    inflight?.abort(); inflight = new AbortController();
    btn.disabled = true; status.textContent = "Researching… planning, searching and verifying passages (this can take a minute).";
    clear(out);
    try {
      const r = await api("/api/research/ask", { method: "POST", body: { question: q }, signal: inflight.signal });
      render(out, r, nav);
      status.textContent = r.abstained ? "No passage could be shown for this question." : `${r.evidence.length} verbatim passage(s), each text-matched to its source page.`;
    } catch (err) {
      if (err.name === "AbortError") return;
      status.textContent = "";
      add(out, h("div.error-state", { role: "alert" }, h("p", err?.data?.notice || err?.data?.error || "The research request failed.")));
    } finally { btn.disabled = false; }
  });
  ta.focus();
}

function passageLink(e) {
  return `/d/${encodeURIComponent(e.doc_id)}?p=${e.page}&copy=${encodeURIComponent((e.copy_sha256 || "").slice(0, 12))}`;
}

function render(out, r, nav) {
  if (r.disclosures?.length)
    add(out, h("ul.ask-disclosures", { "aria-label": "Disclosures" }, ...r.disclosures.map((d) => h("li", d))));
  if (r.synthesis_state === "PRODUCED" && r.synthesis?.length) {
    add(out, h("section.ask-synthesis", { "aria-labelledby": "ask-synth-h" },
      h("h2#ask-synth-h", "AI reading (unverified)"),
      ...r.synthesis.map((s) => h("p", s.text, " ", ...s.cites.map((c) => h("a.cite-ref", { href: "#ask-" + c }, `[${c}]`))))));
  }
  if (!r.evidence?.length) return;
  const rel = r.evidence.filter((e) => e.role === "relevant"), con = r.evidence.filter((e) => e.role === "contrary");
  const badges = (e) => [e.kind === "discovery" ? h("span.chip.chip-warning", { title: "Completeness of this document is not established: exact text of the held copy, but not a quotation. Check the original before relying on it." }, "Discovery only, not a quotation")
      : h("span.chip", { title: "Issued by the claim verifier as an exact quotation of the served page" }, "Quotation"),
    e.text_quality_flagged ? h("span.chip.chip-gated", { title: "OCR or low-confidence text: check the original page" }, "Text quality: check original") : null,
    e.starts_mid_sentence || e.ends_mid_sentence ? h("span.chip", { title: "The excerpt begins or ends mid-sentence" }, "Partial sentence") : null].filter(Boolean);
  const block = (title, list) => h("section.ask-evidence", h("h2", title), ...list.map((e) => h("article.ask-passage", { id: "ask-" + e.ref },
    h("header", h("strong", `[${e.ref}] `), h("a", { href: passageLink(e), onclick: (ev) => { ev.preventDefault(); nav.go(passageLink(e)); } }, e.title),
      h("span.muted", ` · ${typeLabel(e.doc_type) || e.doc_type || ""}${e.issue_date ? " · " + fmtDate(e.issue_date) : ""} · page ${e.page} `), ...badges(e)),
    h("blockquote", (e.starts_mid_sentence ? "… " : "") + e.text + (e.ends_mid_sentence ? " …" : "")))));
  const relTitle = r.selected_by === "model" ? "Verbatim passages (selected by the local model)"
    : r.selected_by === "search_rank_model_found_none" ? "Search results (the model judged none relevant; read with care)"
    : "Verbatim passages (in search-rank order)";
  if (rel.length) add(out, block(relTitle, rel));
  if (con.length) add(out, block("Possibly contrary or limiting (suggested by the local model; label not verified)", con));
  const fb = h("div.ask-feedback", h("span.muted", "Was this useful? "));
  for (const [kind, label] of [["helpful", "Helpful"], ["not_helpful", "Not helpful"], ["wrong_citation", "Wrong citation"], ["missing_source", "Missing source"]])
    add(fb, h("button.btn", { type: "button", onclick: async (ev) => {
      try { await api("/api/feedback", { method: "POST", body: { kind, response_id: r.response_id, page: "/assistant" } }); toast("Thank you. Feedback recorded."); fb.querySelectorAll("button").forEach((b) => { b.disabled = true; }); }
      catch { toast("Feedback could not be recorded."); } } }, label), " ");
  add(out, fb);
  add(out, h("details.ask-trace", h("summary", "How this answer was built"),
    h("p", `Searches: ${r.queries.join(" · ")} (planned: ${r.planned_by}).`),
    h("p", `Candidates ${r.counts.candidates}; quotations proposed ${r.counts.proposed}; rejected by verification ${r.counts.rejected}.`),
    r.pack ? h("p", `Evidence pack ${r.pack.reference.slice(0, 12)}… · policy ${r.pack.policy}`) : null,
    h("p", `Model: ${r.model || "none (deterministic)"}.`)));
}
