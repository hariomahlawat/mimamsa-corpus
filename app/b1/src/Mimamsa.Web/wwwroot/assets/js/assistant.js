// R1: Ask mode of the research workspace (capability research_agent). It shares the results pane and the reader with
// Search. A question runs the local research agent (plan → search → select → text-match → deliver); every passage shown
// is exact text from a held document, text-matched to its page by the server, and opens at that page in the reader.
// Kinds: "quotation" (issued by the claim verifier) and "discovery" (completeness not established: exact text, not a
// quotation). Model selection and "possibly contrary" labels are the local model's suggestions, never verification.
// State lives only in this module's memory: nothing (no question text) is written to storage.
import { api, state as apiState } from "./api.js";
import { h, append, clear, toast, aiTranscribed, scannerText, typeLabel, fmtDate } from "./ui.js";
const add = (el, ...k) => append(el, k);

const STAGES = [["plan", "Plan searches"], ["search", "Search the library"], ["select", "Select passages"], ["match", "Text-match to pages"], ["deliver", "Re-check and deliver"]];
export const A = { question: "", answer: null, running: false, error: null, stage: null, count: 0, started: 0, ctrl: null, timer: null, poll: null, openRef: null, clarified: "", scroll: 0, leftBy: null };

let ctx = null;   // { openPassage(e), searchFor(q), rerender() }

export function resetAsk() { cancelAsk(true); Object.assign(A, { question: "", answer: null, error: null, openRef: null, clarified: "", scroll: 0, leftBy: null }); }
/** A link followed from the shown answer: remember the place, so that coming back shows it again. False when it is not in the answer. */
export function leaveAnswer(a) {
  const pane = A.answer && a.closest("[data-ask-answer]");
  if (!pane) return false;
  A.scroll = pane.scrollTop; A.leftBy = a.getAttribute("href"); return true;
}
/** Bring the link last followed into view: the pane may be narrower than when it was left, so the scroll offset says nothing. */
export function showLeftLink() {
  if (!A.answer || !A.leftBy) return;
  const a = [...document.querySelectorAll("[data-ask-answer] a")].find((x) => x.getAttribute("href") === A.leftBy), shut = a?.closest("details.ask-judgments:not([open])");
  if (shut) shut.open = true;
  a?.scrollIntoView({ block: "center" });
}
// On paper nothing can be unfolded: the rest of a provision and the further provisions are opened for the print, then closed again.
let unfolded = [], printing = false;
window.addEventListener("beforeprint", () => { printing = true; unfolded = [...document.querySelectorAll(".ask-answer details:not([open], .ask-trace)")]; for (const d of unfolded) d.open = true; });
window.addEventListener("afterprint", () => { for (const d of unfolded) d.open = false; unfolded = []; setTimeout(() => { printing = false; }, 0); });
export function askRunning() { return A.running; }

// PE-18: Esc cancels a running question wherever the focus is (the question box is re-rendered while the run is active).
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && A.running) { e.preventDefault(); cancelAsk(); } });

export function cancelAsk(silent) {
  if (!A.running) return;
  A.ctrl?.abort();
  stopTimers(); A.running = false;
  if (!silent) { A.error = { cancelled: true }; ctx?.rerender(); setTimeout(() => document.getElementById("ask-q")?.focus(), 0); }
}
function stopTimers() { clearInterval(A.timer); clearInterval(A.poll); A.timer = A.poll = null; }

/** Render Ask into the results pane. c = { openPassage(e), searchFor(q), rerender() } */
export function renderAsk(head, list, c) {
  ctx = c;
  // the pane is drawn more than once on the way back: keep the place on each drawing
  const y = (list.dataset.askAnswer && list.scrollTop) || A.scroll;
  clear(head); clear(list); delete list.dataset.askAnswer;
  // N1 (dev only): when the session reports a raised limit, no maxlength (a paste is never cut silently); a counter shows the length
  const qmax = apiState.session?.capabilities?.question_max;
  const ta = h("textarea.ask-input#ask-q", { rows: 2, ...(qmax ? {} : { maxlength: 1000 }), spellcheck: "true", "aria-label": "Research question",
    placeholder: "Ask in plain English, e.g. When is disability pension payable if the disease was not detected at enrolment?" });
  ta.value = A.question;
  const go = h("button.btn.btn-primary", { type: "submit", disabled: A.running }, A.running ? "Researching…" : "Ask");
  const counter = qmax ? h("span.small.ask-count", { "aria-live": "polite" }) : null;
  const count = () => {
    if (!counter) return;
    const n = ta.value.trim().length, over = n > qmax;
    counter.textContent = over ? `${n.toLocaleString()} / ${qmax.toLocaleString()} characters: shorten the question by ${(n - qmax).toLocaleString()} to ask it` : `${n.toLocaleString()} / ${qmax.toLocaleString()} characters`;
    counter.className = over ? "small ask-count text-danger" : "small muted ask-count";
    go.disabled = A.running || over;
  };
  ta.addEventListener("input", () => { A.question = ta.value; count(); });
  const form = h("form.ask-form", { onsubmit: (e) => { e.preventDefault(); ask(ta.value); } }, ta,
    h("div.ask-actions", go, counter, h("span.muted.small", h("kbd", "Ctrl"), "+", h("kbd", "Enter")), h("span.muted.small.ask-scope", "Runs on this computer · exact source text only · not legal advice")));
  ta.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); if (!go.disabled) ask(ta.value); }
    if (e.key === "Escape" && A.running) { e.preventDefault(); cancelAsk(); }
  });
  add(head, form); count();
  if (A.running) { add(list, progressView()); return; }
  if (A.error) { add(list, errorView()); return; }
  if (!A.answer) { add(list, introView()); setTimeout(() => { if (document.activeElement === document.body) ta.focus(); }, 0); return; }
  add(list, answerView(A.answer)); list.dataset.askAnswer = "1";
  if (y) list.scrollTop = y;
}

function introView() {
  return h("div.ask-intro",
    h("p", "The application searches the library and picks passages that may bear on your question. It then matches every passage character for character to its page. ",
      h("strong", "No answer text is written for you:"), " you read the sources, beside the list."),
    h("h3", "Try"),
    h("ul.ask-examples", ...["Can a soldier be dismissed by a summary court martial for overstaying leave?",
      "When is disability pension payable if the disease was not detected at enrolment?",
      "Is a writ petition in the High Court maintainable against an order of the Armed Forces Tribunal?"].map((q) =>
      h("li", h("button.linklike", { type: "button", onclick: () => ask(q) }, q)))),
    h("p.muted.small", "An answer takes from a few seconds to about a minute on this computer; one question runs at a time. Esc cancels."));
}

async function ask(raw) {
  const q = (raw || "").trim();
  if (q.length < 3) { toast("Enter a question of at least 3 characters."); return; }
  if (A.running) return;
  Object.assign(A, { question: q, answer: null, error: null, openRef: null, clarified: "", scroll: 0, leftBy: null, running: true, stage: "queued", count: 0, started: Date.now(), ctrl: new AbortController() });
  const nonce = (crypto.randomUUID?.() || (Math.random().toString(36).slice(2) + Date.now().toString(36))).replace(/[^A-Za-z0-9-]/g, "");
  ctx.rerender();
  A.timer = setInterval(() => { const t = document.getElementById("ask-elapsed"); if (t) t.textContent = elapsed(); }, 500);
  A.poll = setInterval(async () => {
    try {
      const p = await api(`/api/research/ask/progress?nonce=${encodeURIComponent(nonce)}`);
      if (A.running && p.stage && p.stage !== "none" && (p.stage !== A.stage || p.count !== A.count)) { A.stage = p.stage; A.count = p.count; ctx.rerender(); }
    } catch { /* progress is advisory */ }
  }, 900);
  const ctrl = A.ctrl;
  try {
    A.answer = await api("/api/research/ask", { method: "POST", body: { question: q, nonce }, signal: ctrl.signal });
  } catch (err) {
    if (err.name === "AbortError" || ctrl.signal.aborted) return;
    A.error = { status: err.status, message: err.body?.notice || err.body?.error || (err.status === 0 ? "The connection to the server was lost." : "The research request failed.") };
  } finally {
    if (A.ctrl === ctrl && A.running) { stopTimers(); A.running = false; ctx.rerender(); }
  }
}

function elapsed() { const s = Math.floor((Date.now() - A.started) / 1000); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`; }

function progressView() {
  const idx = STAGES.findIndex(([k]) => k === A.stage);
  return h("div.ask-progress", { role: "status", "aria-live": "polite" },
    h("div.ask-progress-head", h("strong", "Researching"), h("span.mono#ask-elapsed", elapsed()), h("span.muted.small", "usually less than a minute"),
      h("button.btn.ask-cancel", { type: "button", onclick: () => cancelAsk() }, "Cancel")),
    h("div.ask-bar", { "aria-hidden": "true" }, h("span")),
    h("ol.ask-steps", ...STAGES.map(([k, label], i) => {
      const state = idx < 0 ? "todo" : i < idx ? "done" : i === idx ? "active" : "todo";
      const note = i === idx ? stageNote(k) : "";
      return h(`li.step-${state}`, { "aria-current": state === "active" ? "step" : null },
        h("span.step-mark", { "aria-hidden": "true" }), h("span", label), note ? h("span.muted.small", note) : null);
    })),
    idx < 0 ? h("p.muted.small", "Searching…") : null);
}
function stageNote(k) {
  if (k === "search" && A.count) return `${A.count} searches`;
  if (k === "select" && A.count) return `${A.count} candidate passages`;
  if ((k === "match" || k === "deliver") && A.count) return `${A.count} passages`;
  return "";
}

function errorView() {
  if (A.error.cancelled) return h("div.ask-note", h("p", "Cancelled. Nothing was kept."), h("button.btn", { type: "button", onclick: () => ask(A.question) }, "Ask again"));
  const busy = A.error.status === 429 || A.error.status === 503;
  return h("div.error-state", { role: "alert" }, h("h2", busy ? "Another question is being answered" : "The question could not be answered"),
    h("p", A.error.message), h("button.btn", { type: "button", onclick: () => ask(A.question) }, "Try again"));
}

// Display only: single line breaks from PDF extraction become spaces, paragraph breaks stay. The exact text is unchanged
// on the server and in the reader.
// PDF text often has blank lines inside a sentence: a block that does not end a sentence runs on into the next one.
const reflow = (t) => t.replace(/\r/g, "").split(/\n\s*\n/).map((p) => p.replace(/\s*\n\s*/g, " ").trim()).filter(Boolean)
  .reduce((out, p) => { if (out.length && !/[.:;?!"”)\]]$/.test(out[out.length - 1])) out[out.length - 1] += " " + p; else out.push(p); return out; }, []).join("\n\n");

function provenance(r) {
  const kinds = new Set(r.evidence.map((e) => e.kind));
  const parts = [];
  if (kinds.has("discovery")) parts.push(h("span.prov-k.prov-discovery", { title: "The completeness of these documents has not been established. The text is exact, but it is not a quotation: check the original before relying on it." }, "Discovery only: exact text, not quotations"));
  if (kinds.has("quotation")) parts.push(h("span.prov-k.prov-quotation", { title: "Issued by the claim verifier as exact quotations of the served pages" }, "Verifier-issued quotations"));
  parts.push(h("span", r.selected_by === "model" ? "chosen by the local model" : "search-rank order"));
  parts.push(h("span", "not legal verification"));
  return h("div.prov-strip", { role: "note" }, ...parts.flatMap((p, i) => i ? [h("span.sep", { "aria-hidden": "true" }, "·"), p] : [p]));
}

function notHeldNotice(r) {
  if (!r.not_held?.length) return null;
  return h("div.notice.ask-notheld", { role: "status" }, h("strong", "Not catalogued here under this name: "), r.not_held.join("; "), ". ",
    "It may be held under another title: search for its words. Do not take a passage below for it.");
}

// a provision the question names that could not be quoted: said before any passage, so that none is taken for it
function namedMissingNotice(r) {
  if (!r.named_missing?.length) return null;
  return h("div.notice.ask-named", { role: "status" }, h("strong", "A provision you named is not quoted below."),
    r.named_missing.map((m) => h("p", m.text, m.link ? [" ", h("a", { href: m.link }, "Open it")] : null)),
    h("p", "Do not take another passage for it."));
}

// a name that could be read in two ways: how it was read, before the passages taken from it
function readAsNotice(r) {
  if (!r.read_as?.length) return null;
  return h("div.notice.ask-readas", { role: "status" }, h("strong", "Check the instrument. "), r.read_as.join(" "));
}

// the 2023 criminal codes and the ones they replaced: commencement, repeal and savings as printed, no view on which applies
function codeChangeNotice(r) {
  if (!r.code_change?.length) return null;
  const at = (e, label) => e ? h("a", { href: `/d/${encodeURIComponent(e.docId)}?p=${e.page}` }, label) : null;
  return h("div.notice.ask-code-change", { role: "note" }, h("strong", "The criminal codes changed. "), r.code_change_note,
    h("ul", ...r.code_change.map((c) => h("li", h("a", { href: `/d/${encodeURIComponent(c.oldDocId)}` }, c.oldTitle), " was replaced by ", h("a", { href: `/d/${encodeURIComponent(c.newDocId)}` }, c.newTitle), ". ",
      c.commencement ? `${c.commencement} (Date read from the text of the held notification, not from its record.) ` : "The commencement date is not established from a document you can open here. ",
      ...[at(c.commencementEvidence, "Notification"), at(c.repeal, "Repeal"), at(c.savings, "Savings")].filter(Boolean).flatMap((a, i) => i ? [" · ", a] : [a]),
      (c.oldProvision || c.newProvision) ? h("p", "Closest headings by the words of your question: ",
        ...[[c.oldDocId, c.oldTitle, c.oldProvision], [c.newDocId, c.newTitle, c.newProvision]].filter((x) => x[2]).flatMap(([d, title, p], i) => [i ? "; " : "",
          h("a", { href: `/d/${encodeURIComponent(d)}?p=${p.page}` }, `${title}, section ${p.number}`), ` (${p.heading.replace(/[.\s]+$/, "")})`]), ". They are matched by words, not by a correspondence table.") : null,
      c.savings?.quote ? h("details", h("summary", "Savings text as printed"), h("blockquote.ask-text", c.savings.quote)) : null))));
}

// rules known in several editions: each held one with its dates, each known one that is not held, none marked as governing
function editionsNotice(r) {
  if (!r.editions?.length) return null;
  return h("div.notice.ask-editions", { role: "note" }, ...r.editions.map((s) => h("div", h("strong", `${s.name}: more than one edition. `), r.editions_note,
    h("ul", ...s.held.map((e) => h("li", h("a", { href: `/d/${encodeURIComponent(e.docId)}` }, `${e.year} edition`), ": ",
      [e.issueDate ? `issued ${fmtDate(e.issueDate)}` : "issue date not recorded", e.effectiveDate ? `stated to apply from ${fmtDate(e.effectiveDate)}` : null].filter(Boolean).join(", "),
        e.textUsed === false ? ". Its text may not be quoted here, so no passage is taken from it: open it to read it." : null)),
      ...s.notHeld.map((y) => h("li", `${y} edition: not held in this library`))), h("p", s.source))));
}

function unreadNotice(r) {
  if (!r.unread_pages?.length) return null;
  return h("div.notice.ask-unread", { role: "note" }, h("strong", "Pages not searched. "), "The text of these pages is not available here, mostly because the scan could not be read reliably. An answer may lie on them: open the original.",
    h("ul", ...r.unread_pages.map((u) => h("li", h("a", { href: `/d/${encodeURIComponent(u.docId)}` }, u.title), `: pages ${u.pages}`))));
}

// a scheme or rank the question names that no held Act, Rules or Regulations print, and where it is mentioned instead
function namedElsewhere(r) {
  if (!r.named_elsewhere?.length) return null;
  return h("div.notice.ask-notheld", { role: "status" }, ...r.named_elsewhere.map((n) => h("div", h("strong", `No Act, Rules or Regulations held here mention “${n.word}”. `),
    n.count ? `${n.count} other held document${n.count === 1 ? " does" : "s do"}:` : "No other held document does either.",
    n.count ? h("ul", ...n.docs.map((d) => h("li", h("a", { href: `/d/${encodeURIComponent(d.docId)}` }, d.title),
      ` (${[d.service ? `${d.service}` : "service not stated", typeLabel(d.docType) || d.docType, d.issueDate ? fmtDate(d.issueDate) : "date not recorded"].join(", ")})`))) : null,
    h("p", `Searched: ${n.searched.join("; ")}${n.searchedCount > n.searched.length ? ` and ${n.searchedCount - n.searched.length} more` : ""}. These passages do not settle how the Army Act or Rules apply.`))));
}

function manualCompare(c) {
  if (!c) return null;
  const row = (x) => x ? h("li", h("a", { href: x.link }, x.label), ". ", x.date) : null;
  return h("div.notice.ask-manual-compare", { role: "note" }, h("p", c.note), c.rule ? h("ul", ...[row(c.rule), row(c.manual)].filter(Boolean)) : null,
    c.manual_missing ? h("p", c.manual_missing) : null, c.rule && c.manual ? h("p", c.not_compared) : null);
}

function alsoClose(r) {
  if (!r.also_close?.length) return null;
  return h("section.ask-group.ask-also", h("h3", "Also close to your question"),
    h("p.muted.small", "Not quoted above. Open them if the passages do not answer."),
    h("ul", ...r.also_close.map((p) => h("li", h("a", { href: p.link }, `${p.kind === "r" ? "Rule" : "Section"} ${p.number}. ${p.heading}`), h("span.muted", ` · ${p.title}`)))));
}

// PREREG_RQ3 (dev only): remedies named, not quoted; the printed heading says what each one is taken against
function remedyLinks(r) {
  if (!r.remedy_links?.length) return null;
  return h("section.ask-group.ask-also", h("h3", "Remedies in the library"),
    h("p.muted.small", "Whether one is open depends on the stage reached and the time limits. Read the provision."),
    h("ul", ...r.remedy_links.map((p) => h("li", h("a", { href: p.link }, `${p.kind === "r" ? "Rule" : "Section"} ${p.number}. ${p.heading}`), h("span.muted", ` · ${p.title}`)))));
}

function unquotedInstruments(r) {
  const u = r.unquoted_instruments;
  if (!u?.items?.length) return null;
  return h("section.ask-group.ask-also", h("h3", "Official documents to read directly"), h("p.muted.small", u.note),
    h("ul", ...u.items.map((d) => h("li", h("a", { href: d.link }, d.title), h("span.muted", ` · page ${d.page} · ${d.why}`)))));
}

function answerView(r) {
  const out = h("div.ask-answer");
  add(out, h("p.ask-printed", h("strong", "Question: "), r.question));      // on paper only: the question box is not printed
  add(out, notHeldNotice(r));
  add(out, readAsNotice(r));
  add(out, namedMissingNotice(r));
  if (r.service_note) add(out, h("p.muted.ask-service", r.service_note));
  if (r.weak_match) add(out, h("div.notice.ask-weak", { role: "status" }, h("strong", "Check these passages. "), r.weak_match));
  add(out, codeChangeNotice(r), editionsNotice(r), unreadNotice(r), namedElsewhere(r), manualCompare(r.manual_compare));
  if (r.abstained || !r.evidence?.length) {
    add(out, h("div.ask-note", { role: "status" }, h("h2", "No passage could be shown"), h("p", r.disclosures?.[0] || "Nothing matched closely enough."),
      r.queries?.length ? h("p", "Search the library instead: ", ...r.queries.flatMap((q, i) => [i ? " · " : "", h("button.linklike", { type: "button", onclick: () => ctx.searchFor(q) }, q)])) : null));
    add(out, unquotedInstruments(r), notes(r), buildTrace(r), feedback(r));
    return out;
  }
  const { main, apart } = splitJudgments(r), docs = new Set(main.map((e) => e.doc_id)).size;
  add(out, provenance(r),
    h("div.ask-summary", h("strong", !main.length ? judgmentCount(apart) : `${main.length} passage${main.length === 1 ? "" : "s"} from ${docs} document${docs === 1 ? "" : "s"}`),
      main.length && apart.length ? `, and ${judgmentCount(apart)} in the block below` : null,
      h("span.muted", " · select a passage to read it on its page")), taskPages());   // above the passages: at the end it stood about seven screens down
  if (r.synthesis_state === "PRODUCED" && r.synthesis?.length)
    add(out, h("section.ask-synthesis", h("h3", "AI reading (unverified)"),
      ...r.synthesis.map((s) => h("p", s.text, " ", ...s.cites.map((c) => h("a.cite-ref", { href: "#ask-" + c, onclick: (ev) => { ev.preventDefault(); openRef(r, c); } }, `[${c}]`))))));
  const rel = main.filter((e) => e.role !== "contrary"), con = main.filter((e) => e.role === "contrary");
  // PE-11: when the model did not tell the passages apart, say so where the passages are, not only in the notes
  if ((rel.length || apart.length) && r.selected_by !== "model")
    add(out, h("div.notice.ask-unranked", { role: "note" }, h("strong", "Not sorted by relevance. "),
      r.selected_by === "search_rank" ? "These passages are in search order. " : "The local model did not tell these passages apart, so they are in search order. ", "Some may share words with the question without answering it: read each one."));
  if (rel.length) add(out, group(r.selected_by === "model" ? "Bearing on the question (local model's choice)" : "Retrieved passages (search order)", rel, ""));
  if (con.length) add(out, group("Possibly contrary or limiting (local model's suggestion, unverified)", con, "contrary"));
  add(out, judgmentsBlock(r, main, apart));
  // PREREG_FP (dev only): further provisions, closed by default; opening them is the reader's choice
  const placed = placeFurther(r, A.clarified);
  if (placed.promoted.length) add(out, group("Added for the stage you chose (a research lead: whether it applies depends on the facts)", placed.promoted, "promoted"));
  add(out, clarifyBox(r, placed));
  if (placed.listed.length)
    add(out, h("details.ask-further", h("summary", `Further provisions (${placed.listed.length}) — found by the search; whether they apply depends on the facts`),
      group("Research leads (not part of the passages above)", placed.listed, "further")));
  if (placed.withheld.length)
    add(out, h("details.ask-further.ask-later", h("summary", `About later stages (${placed.withheld.length}) — set aside for the stage you chose; open to read them`),
      group("Research leads about later stages", placed.withheld, "further")));
  add(out, remedyLinks(r), unquotedInstruments(r), alsoClose(r));
  if (r.selected_by !== "model" || !con.length) add(out, h("p.muted.small.ask-nocontrary", r.selected_by === "model"
    ? "The local model marked no passage as contrary. Contrary or limiting authority may still exist."
    : "No contrary-authority check was made. Contrary or limiting authority may exist."));
  add(out, notes(r), buildTrace(r), feedback(r));
  return out;
}

// Judgments found for a question that names no decision: below the law, under a heading that says how they were found.
// The server names the passages; an answer without that list (an older one, or a question naming a case) is drawn as one list.
export function splitJudgments(r) {
  const refs = new Set(r.judgments_apart ?? []);
  return { main: r.evidence.filter((e) => !refs.has(e.ref)), apart: r.evidence.filter((e) => refs.has(e.ref)) };
}
function judgmentCount(list) {
  const n = list.length, d = new Set(list.map((e) => e.doc_id)).size;
  return `${n} passage${n === 1 ? "" : "s"} from ${d} court judgment${d === 1 ? "" : "s"}`;
}
function judgmentsBlock(r, main, apart) {
  if (!apart.length) return null;
  const open = A.judgments?.of === r ? A.judgments.open : !main.length;      // nothing above it: open from the start
  return h("details.ask-judgments", { ...(open ? { open: "" } : {}), ontoggle: (ev) => { if (!printing) A.judgments = { of: r, open: ev.target.open }; } },
    h("summary", h("strong", `Court judgments (${apart.length}): ${apart.map((e) => e.ref).join(", ")}`), h("span", " Found because they share words with your question. They may be about something else.")),
    group("Read each one before relying on it", apart, "judgments"));
}

// The shown words end inside their provision, perhaps before a condition or an exception
// No label: the provision's number could not be read with certainty, so none is given and the link opens the page.
const goesOn = (g) => [h("strong", g.label ? `${g.label} goes on after these words. ` : "The text may go on after these words. "), h("a", { href: g.link, onclick: (ev) => ev.stopPropagation() }, g.label ? "Read all of it" : "Open the page and check the number there")];
const textQuality = () => h("span.chip.chip-warning", { title: "OCR or low-confidence text: check the original page" }, "Text quality");
// The rest of the provision, closed until asked for. Nothing in it is picked out or named: limits chosen by their wording misled readers.
function restOfProvision(e) {
  const x = e.provision_rest, own = (ev) => ev.stopPropagation(), chars = x.parts.reduce((n, p) => n + p.text.length, 0);
  return h("details.ask-provision-rest", { onclick: own, onkeydown: own },
    h("summary", h("strong", `${x.label} goes on after these words.`), ` Read the rest here (${chars.toLocaleString("en-IN")} characters)`),
    ...x.parts.flatMap((p) => [h("p.muted.small.ask-rest-page", `Page ${p.page} `, p.text_quality_flagged ? textQuality() : null), ...p.notices.map((n) => h("p.small.ask-page-notice", n)), h("blockquote.ask-text", reflow(p.text))]),
    h("p.small", x.more ? `The text here stops before ${x.label} is known to end. ` : "", h("a", { href: x.link }, `Open the whole of ${x.label}`)));
}

// The Commander pages, for the officer to choose from. The same line on every answer: a page predicted from the answer was the
// right one on 57.5% of offers (PREREG_TA), so none is suggested.
const TASK_PAGES = [["disciplinary", "Disciplinary matters"], ["court-of-inquiry", "Court of Inquiry"], ["summary-of-evidence", "Summary of Evidence"],
  ["administrative-action", "Administrative action"], ["service-pension", "Service and pension"]];
function taskPages() {
  return h("p.ask-tasks", h("strong", "Provisions and safeguards, by kind of matter: "),
    ...TASK_PAGES.flatMap(([id, t], i) => [i ? " · " : "", h("a", { href: `/c/${id}` }, t)]));
}

// PREREG_PCB (dev only): one optional question beside a complete answer. The server sends where each further provision goes
// for each choice, so choosing, changing or clearing needs no new search. No choice, "Not sure" and "Multiple stages" leave
// the answer exactly as it was. The passages of the answer itself never move.
export function placeFurther(r, value) {
  const f = r.further_provisions ?? [], p = value ? r.clarification?.placements?.[value] : null;
  const up = new Set(p?.promote ?? []), away = new Set(p?.withhold ?? []);
  return { promoted: f.filter((e) => up.has(e.ref)), listed: f.filter((e) => !up.has(e.ref) && !away.has(e.ref)), withheld: f.filter((e) => away.has(e.ref)) };
}
function clarifyBox(r, placed) {
  const c = r.clarification; if (!c) return null;
  const known = c.choices.some((x) => x.value === A.clarified);
  const set = (v) => { A.clarified = v; ctx.rerender(); setTimeout(() => document.getElementById("ask-clarify")?.focus(), 0); };
  const said = !known ? "" : placed.promoted.length + placed.withheld.length === 0 ? "This choice does not change the provisions listed."
    : [placed.promoted.length ? "1 further provision is now shown with the passages above." : "", placed.withheld.length ? `${placed.withheld.length} about a later stage ${placed.withheld.length === 1 ? "is" : "are"} listed separately.` : ""].filter(Boolean).join(" ");
  return h("div.ask-clarify", h("label", { for: "ask-clarify" }, `${c.question} `, h("span.muted", "(optional)")), " ",
    h("select", { id: "ask-clarify", onchange: (ev) => set(ev.target.value) },
      ...[["", "Skip"], ...c.choices.map((x) => [x.value, x.label]), ["MULTIPLE", "Multiple stages"], ["UNSURE", "Not sure"]].map(([v, l]) => h("option", { value: v, ...(v === A.clarified ? { selected: "" } : {}) }, l))), " ",
    A.clarified ? h("button.linklike", { type: "button", onclick: () => set("") }, "Clear") : null,
    h("p.muted.small", { role: "status" }, said || "Your answer only arranges the further provisions. The passages above stay as they are."));
}

function openRef(r, ref) { const e = r.evidence.find((x) => x.ref === ref) ?? r.further_provisions?.find((x) => x.ref === ref); if (e) open(e); }
function open(e) {
  A.openRef = e.ref;
  document.querySelectorAll(".ask-item.is-open").forEach((x) => x.classList.remove("is-open"));
  const at = document.getElementById("ask-" + e.ref), shut = at?.closest("details:not([open])");
  if (shut) shut.open = true;
  at?.classList.add("is-open");
  ctx.openPassage(e);
}

function group(title, list, cls) {
  return h(`section.ask-group${cls ? "." + cls : ""}`, h("h3", title), h("ol.ask-items", ...list.map((e) => item(e))));
}
function item(e) {
  const flags = [
    e.kind === "quotation" ? h("span.chip.chip-quotation", { title: aiTranscribed(e.page_notices) ? "Exact words of an AI transcription of the page: check them against the page image" : scannerText(e.page_notices) ? "Exact words of a scanner's reading of the page: check them against the page image" : "Issued by the claim verifier as an exact quotation of the served page" }, aiTranscribed(e.page_notices) ? "Quotation from transcription" : scannerText(e.page_notices) ? "Quotation from scanner text" : "Quotation") : null,
    e.completeness_not_verified ? h("span.chip", { title: "Quoted from a copy whose completeness has not been verified: text may be missing elsewhere in the document." }, "Completeness not verified") : null,
    e.page_restricted ? h("span.chip.chip-warning", { title: "This page has a recorded text defect, or its text has not been checked: read the original page." }, "Not for quotation") : null,
    ...(e.page_notices || []).map((n) => h("span.chip.chip-warning.ask-page-notice", { title: "About this page of the held copy" }, n)),
    e.text_quality_flagged ? textQuality() : null,
    e.starts_mid_sentence || e.ends_mid_sentence ? h("span.chip", { title: "The excerpt begins or ends mid-sentence" }, "Partial") : null].filter(Boolean);
  const li = h(`li.ask-item.kind-${e.kind}${A.openRef === e.ref ? ".is-open" : ""}`, { id: "ask-" + e.ref, tabindex: "0",
    "aria-label": `${e.ref}: ${e.title}, page ${e.page}. Enter opens it in the reader.`,
    onclick: () => open(e),
    onkeydown: (ev) => {
      if (ev.target.closest("a")) return;                                   // a link inside the item keeps its own keys
      if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); open(e); }
      else if (ev.key === "j" || ev.key === "k" || ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        const all = [...document.querySelectorAll(".ask-item")].filter((x) => !x.closest("details:not([open])")), i = all.indexOf(li);
        all[Math.max(0, Math.min(all.length - 1, i + (ev.key === "j" || ev.key === "ArrowDown" ? 1 : -1)))]?.focus();
      } } },
    h("div.ask-item-head", h("span.mono.ref", e.ref), h("span.ask-title", { title: e.title }, e.title)),
    h("div.ask-meta", h("span", [typeLabel(e.doc_type) || e.doc_type, e.issue_date ? fmtDate(e.issue_date) : null].filter(Boolean).join(" · ")), h("span.mono", `p. ${e.page}`), ...flags),
    e.page_notices?.length ? h("p.small.ask-original", h("a", { href: `/d/${encodeURIComponent(e.doc_id)}?p=${e.page}`, onclick: (ev) => ev.stopPropagation() }, `Open the original page image, page ${e.page}`)) : null,
    e.law_status ? h("p.ask-law-status", { role: "note" }, h("strong", e.law_status.label + ". "), e.law_status.text) : null,
    e.presupposes?.length ? h("p.ask-presupposes.muted.small", { role: "note" }, h("strong", "Research note. "), e.presupposes.map((n) => n.replace(/[.\s]+$/, "") + ".").join(" "), " Read the text to check whether it fits.") : null,
    e.covers ? h("p.ask-covers", { role: "note" }, h("strong", e.covers.text)) : null,
    e.covers?.others?.length ? h("p.small.ask-covers-others", "Open: ", ...e.covers.others.flatMap((o, i) => [i ? " · " : null, h("a", { href: o.link, onclick: (ev) => ev.stopPropagation() }, o.label)]).filter(Boolean)) : null,
    e.applicability ? h("p.ask-applicability.small", { role: "note" }, h("strong", "Note. "), e.applicability) : null,
    e.opening ? h("blockquote.ask-text", reflow(e.opening.text) + (e.opening.gap ? " […]" : "")) : null,
    e.opening && e.opening.page !== e.page ? h("p.muted.small.ask-rest-page", `Opening words from page ${e.opening.page}. The passage found is on page ${e.page}.`) : null,
    h("blockquote.ask-text", (e.starts_mid_sentence ? "… " : "") + reflow(e.text) + (e.ends_mid_sentence && !e.rest ? " …" : "")),
    e.rest ? h("p.muted.small.ask-rest-page", `Continues on page ${e.rest.page}`) : null,
    e.rest ? h("blockquote.ask-text", reflow(e.rest.text) + (e.ends_mid_sentence ? " …" : "")) : null,
    e.provision_rest ? restOfProvision(e) : null,
    ...(e.provisions || []).map((v) => !(v.judgments + v.changes + v.related) ? (e.goes_on?.link === v.link ? h("p.small.ask-continues", ...goesOn(e.goes_on)) : e.provision_rest?.link === v.link ? null : h("p.small.ask-provision-more", "Open ", h("a", { href: v.link, onclick: (ev) => ev.stopPropagation() }, v.label)))
      : h("p.small.ask-provision-more", ...(!e.provision_rest && e.goes_on?.link === v.link ? goesOn(e.goes_on).concat(" · ") : ["More on ", h("a", { href: v.link, onclick: (ev) => ev.stopPropagation() }, v.label), ": "]),
      [[v.judgments, "judgment citing it", "judgments citing it"], [v.changes, "recorded change", "recorded changes"], [v.related, "related provision", "related provisions"]]
        .filter(([n]) => n > 0).map(([n, one, many]) => `${n} ${n === 1 ? one : many}`).join(" · "))),
    e.provision_rest ? null : e.goes_on ? ((e.provisions || []).some((v) => v.link === e.goes_on.link) ? null : h("p.small.ask-continues", ...goesOn(e.goes_on)))
      : e.continues ? h("p.muted.small.ask-continues", "This section may continue. Open it to read the rest.") : null);
  return li;
}

function notes(r) {
  const d = r.disclosures || [];
  return h("details.ask-notes", h("summary", `About this answer · ${d.length} note${d.length === 1 ? "" : "s"}`), h("ul", ...d.map((x) => h("li", x))));
}
function buildTrace(r) {
  return h("details.ask-trace", h("summary", "How this answer was built"),
    h("p", "Searches run: ", ...(r.queries || []).flatMap((q, i) => [i ? " · " : "", h("button.linklike", { type: "button", title: "Run this search", onclick: () => ctx.searchFor(q) }, q)])),
    h("p", `Candidates ${r.counts?.candidates ?? 0} · proposed ${r.counts?.proposed ?? 0} · not shown after text-matching ${r.counts?.rejected ?? 0}`),
    r.pack ? h("p.mono.small", `evidence pack ${String(r.pack.reference).slice(0, 12)} · ${r.pack.policy}`) : null,
    h("p.small", `Model: ${r.model || "none (deterministic)"} · ${Object.entries(r.timings_ms || {}).map(([k, v]) => `${k} ${(v / 1000).toFixed(1)} s`).join(" · ")}`));
}
function feedback(r) {
  const fb = h("div.ask-feedback", h("span.muted.small", "Was this useful?"));
  for (const [kind, label] of [["helpful", "Helpful"], ["not_helpful", "Not helpful"], ["wrong_citation", "Wrong passage"], ["missing_source", "Missing source"]])
    add(fb, h("button.btn.btn-small", { type: "button", onclick: async () => {
      try { await api("/api/feedback", { method: "POST", body: { kind, response_id: r.response_id, page: "/r?mode=ask" } }); toast("Thank you. Feedback recorded."); fb.querySelectorAll("button").forEach((b) => { b.disabled = true; }); }
      catch { toast("Feedback could not be recorded."); } } }, label));
  return fb;
}
