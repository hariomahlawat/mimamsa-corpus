// Research workspace (app/design/03_RESEARCH_WORKSPACE.md): persistent search, grouped results with page-anchored
// excerpts, facets, document tabs with the protected original and the Text view, and the context pane
// (Evidence, Provenance, Related, Cited/Citing, Notes). Everything shown is a record, a verified-text excerpt, or a
// labelled automated candidate. No generated text.
import { renderAsk, resetAsk } from "./assistant.js";
import { api, ApiError, state as apiState } from "./api.js";
import { h, append, clear, $, $$, chip, noticeLabel, candidateChip, axisChip, fmtDate, short, host, typeLabel, toast, announce, copyText, marked, session, icon, openDialog } from "./ui.js";
import { ProtectedViewer } from "./viewer.js";
import { renderHome, noteRecentDoc, resetRecent } from "./home.js";
import { bindRelations } from "./relations.js";
import { openAddToStudio } from "./workspace.js";
const STATUTE_TYPES = new Set(["act", "rules", "regulations", "notification", "order"]);

const add = (el, ...k) => append(el, k);
export const R = {
  query: "", filters: emptyFilters(), result: null, flat: false, sort: "relevance", page: 1, service: "", selected: -1, plainConfirmed: false,
  tabs: [], active: -1, ctxTab: "evidence", ctxOpen: false, railOpen: false, resultsOpen: false, el: null, reqSeq: 0, abort: null,
  mode: "search", askEnabled: false,   // R1: "ask" = the local research assistant in the same workspace
};

function emptyFilters() { return { type: new Set(), court: new Set(), status: new Set(), year_from: "", year_to: "" }; }

// ------------------------------------------------------------------ URL state
export function paramsFromUrl(url) {
  const sp = url.searchParams;
  R.query = sp.get("q") || "";
  R.filters = emptyFilters();
  for (const k of ["type", "court", "status"]) for (const v of sp.getAll(k)) R.filters[k].add(v);
  R.filters.year_from = sp.get("year_from") || ""; R.filters.year_to = sp.get("year_to") || "";
  R.plainConfirmed = sp.get("plain") === "1";
  R.page = Math.max(1, parseInt(sp.get("page") || "1", 10) || 1);
  R.sort = ["new", "old"].includes(sp.get("sort")) ? sp.get("sort") : "relevance";
  R.service = ["army", "navy", "airforce"].includes(sp.get("service")) ? sp.get("service") : "";
  R.mode = R.askEnabled && sp.get("mode") === "ask" ? "ask" : "search";
}
function searchParams() {
  const sp = new URLSearchParams();
  if (R.query) sp.set("q", R.query);
  for (const k of ["type", "court", "status"]) for (const v of R.filters[k]) sp.append(k, v);
  if (R.filters.year_from) sp.set("year_from", R.filters.year_from);
  if (R.filters.year_to) sp.set("year_to", R.filters.year_to);
  if (R.plainConfirmed) sp.set("plain", "1");
  if (R.service) sp.set("service", R.service);
  if (R.sort !== "relevance") sp.set("sort", R.sort);
  if (R.page > 1) sp.set("page", String(R.page));
  if (R.mode === "ask") sp.set("mode", "ask");
  return sp;
}
export function researchUrl() { const s = searchParams().toString(); return "/r" + (s ? "?" + s : ""); }

// ------------------------------------------------------------------ layout
// C14 S3: the home pane depends on the view (Library or Commander); re-render it when nothing is open.
export function refreshHome() { if (R.el && !R.tabs.length) renderDocPane(); }

export function mountResearch(main, nav) {
  R.nav = nav;
  if (R.el && main.contains(R.el)) return R.el;
  clear(main);
  const widths = JSON.parse(session.get("pane_widths") || "{}");
  const el = h("div.research#research", { style: [widths.results ? `--results-w:${widths.results}px` : "", widths.ctx ? `--ctx-w:${widths.ctx}px` : ""].join(";") },
    h("aside.pane.rail#rail", { "aria-label": "Filters" },
      h("button.icon-btn.rail-toggle", { type: "button", "aria-label": "Show filters (B)", title: "Filters (B)", onclick: () => toggleRail() }, icon("filter")),
      h("h2", "Filters"), h("div#facets")),
    h("section.pane.results#results", { "aria-label": "Search results" },
      h("div.mode-switch#mode-switch", { role: "tablist", "aria-label": "Research mode" }),
      h("div.results-head#results-head"), h("div.results-list#results-list", { role: "listbox", "aria-label": "Results", tabindex: "0" })),
    divider("d1", "results"),
    h("section.pane.docpane#docpane", { "aria-label": "Document" }),
    divider("d2", "ctx"),
    h("aside.pane.ctx#ctx", { "aria-label": "Context" }));
  if (session.get("rail_collapsed") === "1") el.classList.add("rail-collapsed");
  add(main, el);
  R.el = el;
  $("#results-list").addEventListener("keydown", resultsKeys);
  renderModeSwitch();
  renderDocPane();
  return el;
}

// R1: Search | Ask share this workspace. Layout states: no document open → the list spans the workspace (home when the
// search is empty); a document open → list beside the reader.
function renderModeSwitch() {
  const sw = $("#mode-switch");
  if (!sw) return;
  clear(sw);
  sw.hidden = !R.askEnabled;
  if (!R.askEnabled) return;
  const b = (m, label, hint) => h("button", { type: "button", role: "tab", "aria-selected": String(R.mode === m), title: hint,
    onclick: () => setMode(m) }, label);
  add(sw, b("search", "Search", "Search the library: words, phrases, identifiers"), b("ask", "Ask", "Ask a research question: the local assistant finds passages"));
}
export function setMode(m) {
  if (!R.askEnabled) m = "search";
  if (R.mode === m) return;
  R.mode = m;
  R.nav?.replace(R.tabs.length ? docUrl(R.tabs[R.active]) : researchUrl());
  renderModeSwitch();
  if (m === "ask") renderResults(); else runSearch({ push: false, keepPage: true });
  layoutState();
}
function layoutState() {
  if (!R.el) return;
  const docOpen = R.tabs.length > 0, home = !docOpen && R.mode === "search" && !R.query.trim();
  R.el.classList.toggle("is-home", home);
  R.el.classList.toggle("is-list", !docOpen && !home);
  R.el.classList.toggle("mode-ask", R.mode === "ask");
}
const askCtx = {
  // the exact quoted span (page offsets verified by the server) is marked in the reader, not only the page
  openPassage: (e) => openDocument({ docId: e.doc_id, page: e.page, copy: null, span: Number.isInteger(e.start) && e.end > e.start ? { start: e.start, end: e.end } : null }, { newTab: false }),
  searchFor: (q) => { R.query = q; const qi = $("#q"); if (qi) qi.value = q; R.plainConfirmed = false; setMode("search"); if (R.mode === "search") runSearch(); },
  rerender: () => { if (R.mode === "ask" && $("#results-head")) renderResults(); },
};

function divider(cls, which) {
  const d = h(`button.divider.${cls}`, { type: "button", "aria-label": which === "results" ? "Resize results pane" : "Resize context pane", title: "Drag, or use arrow keys (Shift for 64 px), Home/End, Enter resets" });
  const varName = which === "results" ? "--results-w" : "--ctx-w";
  const def = which === "results" ? 400 : 320, min = which === "results" ? 320 : 280;
  const cur = () => parseInt(getComputedStyle(R.el).getPropertyValue(varName)) || def;
  const set = (v) => {
    v = Math.max(min, Math.min(760, v)); R.el.style.setProperty(varName, v + "px");
    const w = JSON.parse(session.get("pane_widths") || "{}"); w[which] = v; session.set("pane_widths", JSON.stringify(w));
  };
  d.addEventListener("keydown", (e) => {
    const sign = which === "results" ? 1 : -1;
    if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); set(cur() + (e.key === "ArrowRight" ? 1 : -1) * sign * (e.shiftKey ? 64 : 16)); }
    else if (e.key === "Home") { e.preventDefault(); set(min); }
    else if (e.key === "End") { e.preventDefault(); set(760); }
    else if (e.key === "Enter") { e.preventDefault(); set(def); }
  });
  d.addEventListener("pointerdown", (e) => {
    d.setPointerCapture(e.pointerId);
    const x0 = e.clientX, w0 = cur(), sign = which === "results" ? 1 : -1;
    const move = (ev) => set(w0 + (ev.clientX - x0) * sign);
    d.addEventListener("pointermove", move);
    d.addEventListener("pointerup", () => d.removeEventListener("pointermove", move), { once: true });
  });
  d.addEventListener("dblclick", () => set(def));
  return d;
}

export function toggleRail() {
  if (window.matchMedia("(max-width: 1599px)").matches) { R.el.classList.toggle("rail-open"); return; }
  R.el.classList.toggle("rail-collapsed");
  session.set("rail_collapsed", R.el.classList.contains("rail-collapsed") ? "1" : "0");
}
export function toggleCtx() {
  if (window.matchMedia("(max-width: 1599px)").matches) { R.el.classList.toggle("ctx-open"); R.ctxOpen = R.el.classList.contains("ctx-open"); }
  else R.el.classList.toggle("no-ctx");
}

// ------------------------------------------------------------------ search
export async function runSearch({ push = true, keepPage } = {}) {
  const head = $("#results-head"), list = $("#results-list");
  if (!head) return;
  if (!(keepPage ?? !push)) R.page = 1;       // a new query, filter, sort or service starts at page 1 (C14 F10)
  if (push) R.nav.replace(researchUrl());
  renderModeSwitch();
  if (R.mode === "ask") { renderResults(); return; }
  if (!R.query.trim()) { R.result = null; renderResults(); renderFacets(); return; }
  const seq = ++R.reqSeq;
  if (R.abort) R.abort.abort();
  R.abort = new AbortController();
  list.classList.add("dim");
  head.setAttribute("aria-busy", "true");
  const slow = setTimeout(() => { if (seq === R.reqSeq) { clear(list); list.classList.remove("dim"); for (let i = 0; i < 6; i++) add(list, h("div.rgroup", h("span.skeleton.w60"), h("span.skeleton.w80"), h("span.skeleton.w40"))); } }, 400);
  try {
    const res = await api("/api/search?" + searchParams().toString(), { signal: R.abort.signal });
    if (seq !== R.reqSeq) return;           // a later query won (UX-14)
    R.result = res; R.selected = -1; R.page = res.page || 1;
    announce(res.state === "results" ? `${res.total_documents} documents, ${res.total_passages} passages` : res.state === "empty" ? "No published documents match" : "The query could not be read");
  } catch (e) {
    if (e.name === "AbortError" || seq !== R.reqSeq) return;
    R.result = { state: "error", error: e.message, status: e.status };
  } finally {
    clearTimeout(slow);
    if (seq === R.reqSeq) { list.classList.remove("dim"); head.removeAttribute("aria-busy"); }
  }
  renderResults(); renderFacets();
  syncTabsWithResult();
}

function filterChips() {
  const out = [];
  for (const k of ["type", "court", "status"]) for (const v of R.filters[k])
    out.push(h("span.qchip", h("span.qchip-kind", k), k === "type" ? typeLabel(v) : v,
      h("button", { type: "button", "aria-label": `Remove filter ${k} ${v}`, onclick: () => { R.filters[k].delete(v); runSearch(); } }, "×")));
  if (R.filters.year_from || R.filters.year_to)
    out.push(h("span.qchip", h("span.qchip-kind", "year"), `${R.filters.year_from || "…"}–${R.filters.year_to || "…"}`,
      h("button", { type: "button", "aria-label": "Remove year filter", onclick: () => { R.filters.year_from = R.filters.year_to = ""; runSearch(); } }, "×")));
  return out;
}

function renderResults() {
  const head = clear($("#results-head")), list = clear($("#results-list"));
  layoutState();
  if (R.mode === "ask") { list.removeAttribute("role"); renderAsk(head, list, askCtx); return; }
  list.setAttribute("role", "listbox");
  const r = R.result;
  if (!r) {
    add(head, h("strong", "Search the published library"));
    add(list, h("div.empty", h("p", "Type words, a phrase in quotes, or an identifier such as ", h("code", "s.69 Army Act"), ", ", h("code", "OA 10/2019"), " or ", h("code", "2013 INSC 408"), ". Identifiers are matched exactly and listed first."),
      h("p.muted", "Search is lexical (word and phrase matching). It does not answer questions and draws no legal conclusions."),
      h("p.muted", "Press ", h("kbd", "/"), " to focus the search field, ", h("kbd", "?"), " for all shortcuts.")));
    return;
  }
  if (r.state === "error") {
    add(head, h("strong", "Search did not run"));
    add(list, h("div.error-state", { role: "alert" }, h("h2", "The search could not be completed"),
      h("p", r.status === 0 ? "The connection to the server was lost. Nothing is shown from cache." : "The server returned an error. Your query has been kept."),
      h("p.mono", `Reference: SEARCH-${r.status || "NET"}-${Date.now().toString(36)}`), h("button.btn", { onclick: () => runSearch() }, "Try again")));
    return;
  }
  if (r.state === "parser_error") {
    add(head, h("strong", "The query could not be read"));
    const pos = Math.max(0, Math.min(R.query.length, r.error_position ?? 0));
    add(list, h("div.error-state", { role: "alert" }, h("h2", r.error || "Syntax error"),
      h("div.parse-echo", { "aria-label": `Query with the problem at character ${pos + 1}` }, R.query.slice(0, pos), h("span.caret", R.query.slice(pos, pos + 1) || " "), R.query.slice(pos + 1)),
      h("p", `Problem at character ${pos + 1}. Your query is kept unchanged in the search field. Nothing was searched.`),
      h("p", "You can correct it, or search the words only, without operators, phrases or fields:"),
      h("button.btn", { type: "button", onclick: () => { R.plainConfirmed = true; runSearch(); } }, "Search the words without operators")));
    return;
  }
  const docsCount = r.total_documents, pass = r.total_passages;
  const groupsCount = r.total_groups ?? docsCount;
  add(head,
    h("div.results-count", h("strong", r.state === "empty" ? "No results" : `${docsCount.toLocaleString("en-GB")} document${docsCount === 1 ? "" : "s"} · ${pass.toLocaleString("en-GB")} passage${pass === 1 ? "" : "s"}`),
      r.state === "results" && r.page_count > 1 ? h("span.muted", `page ${r.page} of ${r.page_count} · ${groupsCount.toLocaleString("en-GB")} result group${groupsCount === 1 ? "" : "s"}`) : null),
    h("div.runline", { "data-testid": "runline" }, `${r.run.mode_label} · ${r.run.semantic === "not part of B1" ? "word search only" : "meaning-based search " + r.run.semantic} · ${R.plainConfirmed ? "words only (operators removed on request) · " : ""}${r.run.service_label ? `service preference ${r.run.service_label} (ranking only) · ` : ""}${[...R.filters.type, ...R.filters.court, ...R.filters.status].length + (R.filters.year_from || R.filters.year_to ? 1 : 0)} filter(s) · release ${r.run.release_id} · ${r.run.elapsed_ms} ms`),
    r.chips?.length ? h("div.chips-row", { "aria-label": "How the query was read" }, r.chips.map((c) => c.kind === "suggestion"
      ? h("button.qchip.qchip-suggest", { type: "button", title: "Run this spelling instead. Your query ran as typed.", onclick: () => { R.query = c.source; const q = $("#q"); if (q) q.value = c.source; R.plainConfirmed = false; runSearch(); } }, h("span.qchip-kind", "suggestion"), c.text)
      : h("span.qchip", { title: c.source || "", "data-kind": c.kind }, h("span.qchip-kind", kindLabel(c.kind)), c.text))) : null,
    filterChips().length ? h("div.chips-row", { "aria-label": "Active filters" }, filterChips()) : null,
    r.state === "results" || R.service ? h("div.results-tools",
      h("label", "Sort ", h("select#sort", { onchange: (e) => { R.sort = e.target.value; runSearch(); } },
        h("option", { value: "relevance", selected: R.sort === "relevance" }, "Relevance"), h("option", { value: "new", selected: R.sort === "new" }, "Date, newest"), h("option", { value: "old", selected: R.sort === "old" }, "Date, oldest"))),
      h("label", { title: "Raises ranked results from the chosen service and lowers those of other services. Identifier and case-name matches keep their place; nothing is excluded." }, "Service ",
        h("select#service", { onchange: (e) => { R.service = e.target.value; runSearch(); } },
          [["", "All services"], ["army", "Army"], ["navy", "Navy"], ["airforce", "Air Force"]].map(([v, l]) => h("option", { value: v, selected: R.service === v }, l)))),
      h("label", h("input", { type: "checkbox", checked: R.flat, onchange: (e) => { R.flat = e.target.checked; renderResults(); } }), " Flat passages")) : null);
  if ((r.page || 1) === 1) { const pp = provisionPanel(r); if (pp) add(list, pp); }
  if (r.state === "empty") {
    add(list, h("div.empty", h("h2", "No published documents match"),
      h("p", "Try fewer filters, or search the words without the section number."),
      (r.chips || []).filter((c) => c.kind === "caveat" || c.kind === "not_held" || c.kind === "ambiguous").map((c) => h("p.notice", c.text + (c.source ? " " + c.source : ""))),
      filterChips().length ? [h("p", "Active filters:"), h("div.active-filters", filterChips())] : null,
      h("p.muted", "This is a statement about the published library in this installation only. It is not evidence that no authority exists.")));
    return;
  }
  // Groups come from the server (one per instrument; editions and language versions nested), in page order.
  const groups = [];
  const byDoc = new Map();
  for (const g of r.groups || []) { const e = { doc: r.documents[g.doc_id], hits: [], variants: g.variants || [], total: g.passage_count || 0 }; byDoc.set(g.doc_id, e); groups.push(e); }
  if (R.flat) {
    // Codex review of PR #70: the server orders GROUPS by the chosen sort but keeps passages in relevance order. For a
    // date sort, flat passages follow the server's group order (a variant's passages go with its group); within a
    // group, and for relevance sort, the relevance order is kept. Stable, so equal keys keep relevance order.
    let flat = r.passages;
    if (R.sort !== "relevance") {
      const rank = new Map();
      (r.groups || []).forEach((g, i) => { rank.set(g.doc_id, i); for (const v of g.variants || []) if (!rank.has(v.doc_id)) rank.set(v.doc_id, i); });
      flat = r.passages.map((p, i) => ({ p, i, k: rank.has(p.doc_id) ? rank.get(p.doc_id) : Number.MAX_SAFE_INTEGER }))
        .sort((a, b) => a.k - b.k || a.i - b.i).map((x) => x.p);
    }
    groups.length = 0;
    for (const p of flat) groups.push({ doc: r.documents[p.doc_id], hits: [p], variants: [] });
  }
  else for (const p of r.passages) byDoc.get(p.doc_id)?.hits.push(p);
  let idx = 0;
  for (const g of groups) {
    const d = g.doc;
    if (!d || !g.hits.length) continue;
    const shown = R.flat ? g.hits : g.hits.slice(0, 2);
    const li = h("div.rgroup", { "data-doc": d.doc_id },
      h("a.rgroup-title", { href: shown[0].link, onclick: (e) => { e.preventDefault(); openFromHit(shown[0], false); } }, d.title || d.doc_id),
      h("div.rgroup-meta", h("span", typeLabel(d.type)), d.language === "hi" ? h("span", { lang: "en" }, "Hindi text") : null, h("span", d.court || d.issuer || "Issuer not recorded"), d.issue_date ? h("span", fmtDate(d.issue_date)) : null,
        d.neutral_citation ? h("span.mono", d.neutral_citation) : null, (d.case_numbers || []).slice(0, 2).map((c) => h("span.mono", c)), d.number && !d.neutral_citation ? h("span", d.number) : null,
        d.candidate_outcomes ? h("span", candidateChip("Candidate outcomes are automated and not verified"), " outcomes") : null,
        incompleteSource(d) ? h("span.chip.chip-warning", { title: d.source_completeness.notice, "data-source-completeness": "INCOMPLETE_AT_SOURCE" }, "Incomplete at source: discovery only")
          : notEstablishedSource(d) ? h("span.chip.chip-warning", { title: "Completeness not established: discovery only. " + (d.source_completeness.notice || ""), "data-source-completeness": "NOT_ESTABLISHED" }, "Discovery only") : null),
      h("details.rgroup-prov", h("summary", { "aria-label": "Provenance" }, `${host(d.source_url)} · copy ${short(d.copy_sha256)} · ${statusLabel(d.corpus_status)}`),
        h("div", h("span", `Source ${host(d.source_url)}`), h("span.mono", `copy ${short(d.copy_sha256)}`),
          h("span", `retrieved ${fmtDate(d.retrieved_at) || "not recorded"}`), h("span", `corpus status: ${d.corpus_status} (display only)`))),
      g.variants.length ? h("div.rgroup-variants", "Also held: ", g.variants.map((v, k) => [k ? " · " : "",
        h("a", { href: v.link, title: v.title || v.doc_id, onclick: (e) => { e.preventDefault(); openFromHit({ link: v.link, doc_id: v.doc_id, page: v.page, passage_id: v.passage_id }, false); } }, v.label)])) : null);
    for (const p of shown) {
      const i = idx++;
      const states = [];
      if (p.discovery_only) states.push(chip("warning", "Discovery only", p.source_notice || "This copy is incomplete at source: do not quote it."));
      if (p.page_restricted) states.push(chip("warning", "Not for quotation", p.restriction_notice || "This page has a recorded text defect, or its text has not been checked: read the original page."));
      for (const n of p.page_notices || []) states.push(chip("warning", noticeLabel(n), n));
      if (p.completeness_not_verified) states.push(chip("warning", "Completeness not verified", "Quoted from a copy whose completeness has not been verified: check the original for anything missing elsewhere."));
      if (p.ocr) states.push(chip("warning", "OCR", ocrNote(p.quotable)));
      if (p.low_confidence) states.push(chip("warning", "Low OCR confidence"));
      const reason = p.tier === "identifier" ? chip("checked", "Identifier", p.reasons.join("; "))
        : p.tier === "case_name" ? chip("checked", "Case name", p.reasons.join("; "))
        : p.tier === "document" ? chip("reason", "Document match", p.reasons.join("; "))
        : p.tier === "title" ? chip("reason", "Title match", p.reasons.join("; "))
        : p.tier === "mention" ? chip("reason", "Mention", p.reasons.join("; ")) : chip("reason", "Lexical", p.reasons.join("; "));
      const row = h("div.hit", { role: "option", id: `hit-${i}`, "aria-selected": "false", "data-i": i, tabindex: "-1", "data-quotable": String(p.quotable !== false),
          onclick: () => { select(i); openFromHit(p, false); }, title: "Enter opens; O opens in a new tab; Space previews" },
        h("span.pg", p.page ? `p.${p.page}` : "", p.paragraph_label ? h("div", `¶${p.paragraph_label}`) : null),
        h("div", h("div.ex", p.truncated_start ? "… " : "", marked(p.snippet, p.highlights), p.truncated_end ? " …" : ""),
          h("div.meta", reason, states.length > 1 ? [states[0], h("span.chip.chip-neutral", { title: states.slice(1).map((s) => s.textContent).join(", "), tabindex: "0" }, `+${states.length - 1}`)] : states,
            h("span.why", p.reasons[0] || ""))));
      row._hit = p;
      add(li, row);
    }
    const total = Math.max(g.total || 0, g.hits.length);
    if (!R.flat && total > shown.length) add(li, h("div.muted.more-passages", `${total - shown.length} more passage(s) in this document`));
    add(list, li);
  }
  if (r.page_count > 1) add(list, pager(r));
}

// V3 S3/S7/Q14: separate provision list (split automatically from the held text), the glossary terms that widened it,
// and related provisions linked by printed cross-references. Shown above the passage results on page 1 only; absent
// when the server has the features off. Nothing here re-orders the passages below.
export function provisionPanel(r) {
  const provs = r.provisions || [], rel = r.related_provisions || [], gl = r.provision_glossary;
  if (!provs.length && !rel.length) return null;
  const open = (x) => openDocument({ docId: x.doc_id, page: x.open_page, passage: x.passage_id, copy: null }, {});
  const item = (x, why, extra) => h("li.prov-item", { "data-testid": "provision-item", "data-id": x.id },
    h("a", { href: x.link, onclick: (e) => { e.preventDefault(); open(x); } }, `${x.label}`, x.heading ? ` · ${x.heading}` : ""),
    h("span.muted", ` ${x.title}`),
    x.omitted_as_printed ? h("span", " ", chip("warning", "Printed as omitted", "The held text prints this provision as omitted")) : null,
    extra || null,
    why ? h("div.why.muted", why) : null);
  const shown = provs.slice(0, 10);
  return h("section.prov-panel", { "aria-label": "Provisions", "data-testid": "provision-panel" },
    h("details", { open: true },
      h("summary", h("strong", "Provisions"), h("span.muted", ` · ${provs.length} listed · split automatically from the held text; headings as printed; not verified`)),
      gl && gl.entries?.length ? h("p.muted.prov-gloss", { "data-testid": "provision-glossary", title: gl.state },
        `Search glossary v${gl.version} (not legally reviewed) added terms: `,
        gl.entries.map((e, k) => [k ? "; " : "", h("span", { title: `${e.id} · ${e.source} · ${e.review_state}` }, `${e.key} → ${e.terms.join(", ")}`)])) : null,
      shown.length ? h("ol.prov-list", shown.map((x) => item(x, x.reasons.join("; "),
        h("span", " ", x.tier === "reference" ? chip("checked", "Provision reference", x.reasons[0]) : chip("reason", "Ranked", x.reasons.join("; ")))))) : null,
      rel.length ? h("div.prov-related", { "data-testid": "related-provisions" },
        h("h3", "Related provisions to check"),
        h("p.muted", "Linked to the provisions above by a cross-reference printed in the held text. A lead to read, not a legal requirement; provisions that matter may have no printed link."),
        h("ul.prov-list", rel.map((x) => item(x, x.relation_text, h("span", " ", chip("reason", "Printed cross-reference", x.state)))))) : null));
}

function pager(r) {
  const go = (n) => { R.page = n; runSearch({ keepPage: true }); $("#results-list")?.scrollTo(0, 0); };
  return h("nav.pager", { "aria-label": "Result pages" },
    h("button.btn.btn-small", { type: "button", disabled: r.page <= 1 || null, onclick: () => go(r.page - 1) }, "Previous"),
    h("span.muted", `Page ${r.page} of ${r.page_count}`),
    h("button.btn.btn-small", { type: "button", disabled: r.page >= r.page_count || null, onclick: () => go(r.page + 1) }, "Next"));
}

const KIND_LABELS = { identifier: "identifier", alias: "alias", case_name: "case name", not_held: "not held", ambiguous: "ambiguous", abbreviation: "abbreviation", suggestion: "suggestion" };
function kindLabel(k) { return KIND_LABELS[k] || k; }
const STATUS_LABELS = { in_force: "In force (crawler)", amended: "Amended (crawler)", partly_repealed: "Partly repealed (crawler)", repealed: "Repealed (crawler)",
  superseded: "Superseded (crawler)", overruled: "Overruled (crawler)", unknown: "Status unknown" };
export function statusLabel(v) { return STATUS_LABELS[v] || `${v} (crawler)`; }
function visibleHits() { return $$("#results-list .hit"); }
function select(i) {
  const rows = visibleHits();
  if (!rows.length) return;
  i = Math.max(0, Math.min(rows.length - 1, i));
  rows.forEach((r) => r.setAttribute("aria-selected", "false"));
  rows[i].setAttribute("aria-selected", "true");
  rows[i].scrollIntoView({ block: "nearest" });
  $("#results-list").setAttribute("aria-activedescendant", rows[i].id);
  R.selected = i;
}
export function moveSelection(delta) { select((R.selected < 0 ? -1 : R.selected) + delta); $("#results-list")?.focus({ preventScroll: true }); }
export function openSelected(mode) {
  const row = visibleHits()[R.selected];
  if (row) openFromHit(row._hit, mode === "new", mode === "preview");
}
function resultsKeys(e) {
  if (R.mode === "ask") return;   // an answer has links, buttons and closed blocks: Enter and Space belong to them
  if (e.target.closest("input,select,textarea") || e.altKey || e.ctrlKey || e.metaKey) return;
  const k = e.key;
  if (k === "ArrowDown" || (k === "j" && !window.__mimamsaNoSingleKeys)) { e.preventDefault(); moveSelection(1); }
  else if (k === "ArrowUp" || (k === "k" && !window.__mimamsaNoSingleKeys)) { e.preventDefault(); moveSelection(-1); }
  else if (k === "Enter") { e.preventDefault(); openSelected("current"); }
  else if (k === "o" && !window.__mimamsaNoSingleKeys) { e.preventDefault(); openSelected("new"); }
  else if (k === " ") { e.preventDefault(); openSelected("preview"); }
}

// ------------------------------------------------------------------ facets
function renderFacets() {
  const box = clear($("#facets"));
  const r = R.result;
  const commander = document.body.classList.contains("commander");
  if (!r || r.state !== "results" && !(r.state === "empty" && (filterChips().length))) { add(box, h("p.muted", { style: "font-size:13px" }, "Filters appear with results.")); return; }
  const facets = r.facets || {};
  const group = (key, label, fmt = (v) => v) => {
    const vals = facets[key] || [];
    if (!vals.length && !R.filters[key]?.size) return null;
    const fs = h("fieldset.facet", h("legend", label));
    const showAll = fs.dataset.all === "1";
    vals.slice(0, 8).forEach((v) => {
      const id = `f-${key}-${v.value}`.replace(/[^\w-]/g, "_");
      add(fs, h("label", { for: id }, h("input", { type: "checkbox", id, checked: R.filters[key].has(v.value),
        onchange: (e) => { e.target.checked ? R.filters[key].add(v.value) : R.filters[key].delete(v.value); runSearch(); } }), fmt(v.value), h("span.count", v.count.toLocaleString("en-GB"))));
    });
    if (vals.length > 8) add(fs, h("button.btn-quiet.btn-small.more", { type: "button", onclick: () => openDialog(label, h("div", { style: "max-height:60vh;overflow:auto" }, vals.map((v) =>
      h("label", { style: "display:flex;gap:8px;min-height:26px;align-items:center" }, h("input", { type: "checkbox", checked: R.filters[key].has(v.value),
        onchange: (e) => { e.target.checked ? R.filters[key].add(v.value) : R.filters[key].delete(v.value); } }), fmt(v.value), h("span.muted", `(${v.count})`)))),
      [h("button.btn.btn-primary", { onclick: () => { document.getElementById("dialog").close(); runSearch(); } }, "Apply")]) }, `Show all ${vals.length}`));
    void showAll;
    return fs;
  };
  add(box, group("type", "Document type", typeLabel));
  if (!commander) add(box, group("court", "Court or issuer"));
  const years = (facets.year || []).map((v) => +v.value).filter(Boolean);
  const yf = h("fieldset.facet", h("legend", "Year"),
    h("div.yearrange", h("label.visually-hidden", { for: "yf" }, "From year"), h("input#yf", { inputmode: "numeric", placeholder: "from", value: R.filters.year_from }),
      "–", h("label.visually-hidden", { for: "yt" }, "To year"), h("input#yt", { inputmode: "numeric", placeholder: "to", value: R.filters.year_to }),
      h("button.btn.btn-small", { type: "button", onclick: () => { R.filters.year_from = $("#yf").value.trim(); R.filters.year_to = $("#yt").value.trim(); runSearch(); } }, "Apply")));
  if (years.length) add(yf, h("p.hint.year-hint", `Results span ${Math.min(...years)}–${Math.max(...years)}`));
  add(box, yf);
  if (!commander) add(box, group("status", "Corpus status (display only)", statusLabel));
  add(box, h("p.sr-hint", "Counts are documents in the published library matching the query. Statuses are crawler summaries, not legal applicability."));
}

// ------------------------------------------------------------------ document tabs
function syncTabsWithResult() {
  const t = R.tabs[R.active];
  if (t) { t.hits = hitsFor(t.docId); renderToolbar(); }
}
function hitsFor(docId) {
  const r = R.result;
  if (!r || r.state !== "results") return [];
  return r.passages.filter((p) => p.doc_id === docId).sort((a, b) => a.page - b.page || (a.passage_id < b.passage_id ? -1 : 1));
}

export function openFromHit(p, newTab, preview) {
  openDocument({ docId: p.doc_id, page: p.page, passage: p.passage_id, copy: null }, { newTab, preview });
}

export async function openDocument({ docId, page, passage, copy, notice, citeState, currentCopy, copyPages, firstRelease, span }, { newTab = false, preview = false, push = true } = {}) {
  let t = R.tabs.findIndex((x) => x.docId === docId && (x.copy || null) === (copy || null));
  if (t < 0) {
    const tab = { docId, copy: copy || null, page: page || 1, passage: passage || null, span: span || null, view: span && !copy ? "text" : "original", doc: null, viewer: null, hits: hitsFor(docId), hitIndex: -1, notice, citeState, currentCopy, preview, copyPages, firstRelease };
    if (!R.tabs[R.active]) R.active = R.tabs.length - 1;   // a stale active index (e.g. a direct /d/ load) never dereferences a missing tab
    if (!newTab && R.active >= 0 && (R.tabs[R.active].preview || R.tabs.length >= 12)) { disposeTab(R.tabs[R.active]); R.tabs[R.active] = tab; t = R.active; }
    else if (!newTab && R.active >= 0 && !preview) { disposeTab(R.tabs[R.active]); R.tabs[R.active] = tab; t = R.active; }
    else { if (R.tabs.length >= 12) { disposeTab(R.tabs.shift()); } R.tabs.push(tab); t = R.tabs.length - 1; }
  } else {
    const tab = R.tabs[t];
    tab.page = page || tab.page; tab.passage = passage || null; tab.span = span || null; if (span && !tab.copy) tab.view = "text"; tab.notice = notice ?? tab.notice; tab.hits = hitsFor(docId);
    tab.unavailable = false;   // an explicit re-open asks the server again (C14: the document may have been reinstated)
  }
  R.active = t;
  R.el?.classList.add("doc-open");
  R.el?.classList.remove("results-open");
  const tab = R.tabs[t];
  tab.hitIndex = tab.hits.findIndex((x) => x.page === tab.page && (!tab.passage || x.passage_id === tab.passage));
  if (tab.hitIndex < 0) tab.hitIndex = tab.hits.findIndex((x) => x.page === tab.page);
  if (push) R.nav.replace(docUrl(tab));
  await renderDocPane();
}

function docUrl(tab) {
  const sp = searchParams();
  sp.set("p", tab.page); if (tab.passage) sp.set("a", tab.passage); if (tab.copy) sp.set("copy", tab.copy.slice(0, 12));
  return `/d/${encodeURIComponent(tab.docId)}?${sp.toString()}`;
}

function disposeTab(tab) { if (tab?.viewer) tab.viewer.destroy(); }
export function closeTab(i = R.active) {
  if (i < 0 || i >= R.tabs.length) return;
  disposeTab(R.tabs[i]); R.tabs.splice(i, 1);
  R.active = Math.min(R.active, R.tabs.length - 1);
  if (R.active < 0) { R.el?.classList.remove("doc-open"); R.nav.replace(researchUrl()); }
  renderDocPane();
}
export function cycleTab(d) { if (R.tabs.length < 2) return; R.active = (R.active + d + R.tabs.length) % R.tabs.length; R.nav.replace(docUrl(R.tabs[R.active])); renderDocPane(); }

async function renderDocPane() {
  const pane = $("#docpane"), ctx = $("#ctx");
  if (!pane) return;
  clear(pane);
  if (R.tabs.length) add(pane, h("div.tabs", { role: "tablist", "aria-label": "Open documents" }, R.tabs.map((t, i) =>
    h("div.tab", { role: "tab", "aria-selected": String(i === R.active), tabindex: i === R.active ? "0" : "-1", title: t.doc?.title || t.docId,
      onclick: (e) => { if (e.target.closest(".tab-close")) return; R.active = i; R.nav.replace(docUrl(t)); renderDocPane(); },
      onauxclick: (e) => { if (e.button === 1) closeTab(i); } },
      h("span.tab-title", `${t.preview ? "Preview · " : ""}${(t.doc?.title || t.docId).slice(0, 40)}`),
      h("button.tab-close", { type: "button", "aria-label": `Close ${t.doc?.title || t.docId} (X)`, onclick: () => closeTab(i) }, "×")))));
  layoutState();
  const tab = R.tabs[R.active];
  if (tab?.unavailable) { renderUnavailable(pane, ctx); return; }
  if (!tab) {
    // C14 S3: library home (or the early Commander task home) instead of an empty pane
    renderHome(pane, { nav: R.nav, commander: document.body.classList.contains("commander"), openDoc: (docId) => openDocument({ docId, page: 1 }) });
    clear(ctx); add(ctx, h("div.ctx-body", h("p.muted", "Evidence, provenance and related candidates for the open document appear here.")));
    return;
  }
  if (!tab.doc) {
    add(pane, h("div.dochead", h("span.skeleton.w60"), h("span.skeleton.w40")));
    try { tab.doc = await api(`/api/documents/${encodeURIComponent(tab.docId)}`); }
    catch (e) {
      if (R.tabs[R.active] !== tab) return;
      clear(pane);
      add(pane, e instanceof ApiError && e.status === 404
        ? h("div.docempty", { role: "alert" }, h("h2", "Not available"), h("p", "This document is not available in this installation."))
        : h("div.error-state", { role: "alert" }, h("h2", "The document could not be loaded"), h("p", e.message), h("button.btn", { onclick: () => renderDocPane() }, "Try again")));
      return;
    }
    if (R.tabs[R.active] !== tab) return;
    noteRecentDoc(tab.docId, tab.doc.title);
    return renderDocPane();
  }
  const d = tab.doc;
  add(pane, docHeader(d, tab), h("div.toolbar#toolbar", { role: "toolbar", "aria-label": "Document tools" }), h("div.viewer#viewer", { role: "region", "aria-label": tab.view === "original" ? "Original document" : "Extracted text" }));
  renderToolbar();
  renderCtx();
  await showView(tab);
}

function origin(d, field) {
  const o = d.field_origin?.[field];
  if (!o) return null;
  return h("span.chip.chip-origin", { title: `Field origin: ${o === "llm" ? "LLM-derived" : o}` }, o === "llm" ? "LLM-derived" : o);
}

function docHeader(d, tab) {
  if (tab.copy && tab.copy !== d.copy.sha256) {
    const head = h("header.dochead", h("h1", { lang: d.language === "hi" ? "hi" : null }, d.title || "Title not printed"),
      h("div.meta", h("span.field", h("span.label", "Cited copy"), h("span.mono", short(tab.copy))),
        h("span.field", h("span.label", "Pages"), h("span", String(tab.pageCount || tab.copyPages || "…"))),
        tab.firstRelease ? h("span.field", h("span.label", "First held in release"), h("span.mono", tab.firstRelease)) : null,
        h("span.field", candidateChip("Earlier edition: only copy-level facts are shown"))),
      h("p.muted", "Only copy-level facts are shown for an earlier edition. Dates, court and other metadata of the current record may not describe this copy."));
    if (tab.notice) add(head, h("div.notice", { role: "status" }, h("span", tab.notice),
      tab.currentCopy ? h("button.btn.btn-small", { type: "button", onclick: () => openDocument({ docId: d.doc_id, page: 1, copy: null }, { newTab: true }) }, "Open current edition") : null));
    return head;
  }
  const j = d.judicial;
  const f = (label, value, field, mono) => value ? h("span.field", h("span.label", label), mono ? h("span.mono", value) : h("span", value), origin(d, field)) : null;
  const v = (value, field, mono, title) => value ? h("span.field", { title: title || null }, mono ? h("span.mono", value) : h("span", value), origin(d, field)) : null;
  // UI review R1: one title line, one line of identifying facts, everything else under Details; the notices collapse into
  // one provenance strip (open on first view in a session, and always open for incomplete-at-source copies).
  const head = h("header.dochead.compact",
    h("h1", { lang: d.language === "hi" ? "hi" : null, title: d.title || "" }, d.title || "Title not printed", origin(d, "title")),
    h("div.meta.meta-primary",
      v(typeLabel(d.doc_type)), j ? v(j.court, "court") : v(d.issuing_authority, "issuing_authority"), v(fmtDate(d.issue_date), "issue_date", false, "Date"),
      j?.neutral_citation ? v(j.neutral_citation, "neutral_citation", true, "Neutral citation") : v(d.number, "number", true, "Number"),
      (j?.case_numbers || []).length ? v(j.case_numbers.slice(0, 2).join(", ") + (j.case_numbers.length > 2 ? ` +${j.case_numbers.length - 2}` : ""), "case_numbers", true, j.case_numbers.join(", ")) : null,
      h("span.field", h("span", `${d.copy.page_count} pp.`)),
      d.text_reliability?.label ? h("span.field", h("span.chip.chip-warning", { title: d.text_reliability.basis || "", "data-text-reliability": d.text_reliability.state }, d.text_reliability.label)) : null,
      h("details.doc-details", h("summary", "Details"),
        h("div.meta",
          d.language_name ? h("span.field", { "data-language": d.language || d.language_detected || "" }, h("span.label", "Language"), h("span", d.language_name)) : null,
          j?.bench ? f("Bench", j.bench, "bench") : null,
          d.effective_date ? f("Commencement (as recorded)", fmtDate(d.effective_date), "effective_date") : null,
          j?.neutral_citation ? f("Number", d.number, "number", true) : null,
          (j?.case_numbers || []).length > 2 ? f("Case numbers", j.case_numbers.join(", "), "case_numbers", true) : null,
          (j?.reported_citations || []).length ? f("Reported", j.reported_citations.join("; "), "reported_citations", true) : null,
          j?.judges?.length ? h("span.field", { title: j.judges_note || "" }, h("span.label", "Judges (crawler; may be incomplete)"), h("span", j.judges.join(", ")), origin(d, "judges")) : null,
          j && !(j.case_numbers || []).length && (j.cover_case_numbers || []).length
            ? h("span.field", { title: j.cover_case_numbers_note }, h("span.label", "Case numbers on p.1"), h("span.mono", j.cover_case_numbers.join(", ")), candidateChip(j.cover_case_numbers_note)) : null,
          h("span.field", h("span.label", "Copy"), h("span.mono", short(d.copy.sha256)), h("span.muted", `${d.copy.page_count} pages · ${(d.copy.bytes / 1048576).toFixed(1)} MB`)),
          h("span.field", h("span.label", "Source"), h("span", host(d.provenance.source_url))),
          h("span.field", h("span.label", "Retrieved"), h("span", fmtDate(d.provenance.retrieved_at) || "not recorded")),
          h("span.field", h("span.label", "Corpus status"), h("span", d.corpus_status), h("span.muted", "(display only)"))))));
  if (tab.notice) add(head, h("div.notice", { role: "status" }, h("span", tab.notice),
    tab.currentCopy ? h("button.btn.btn-small", { type: "button", onclick: () => openDocument({ docId: d.doc_id, page: 1, copy: null }, { newTab: true }) }, "Open current edition") : null));
  if (d.access_marking) add(head, h("div.notice", `Printed access marking: ${d.access_marking}`));
  const marks = [], body = [];
  if (incompleteSource(d)) {
    const sc = d.source_completeness || {};
    marks.push(h("span.prov-k.prov-warn", "Incomplete at source: discovery only"));
    body.push(h("div.notice", { role: "note", "data-source-completeness": "INCOMPLETE_AT_SOURCE" }, chip("warning", "Incomplete at source: discovery only"),
      " ", sc.notice || "This copy is incomplete as received from its source. Do not quote it or infer from it what the whole document decides.",
      (sc.complete_copies || []).map((c) => h("div.copy-link", { "data-copy-link": c.link_id },
        h("span", "A complete copy of the same work is held: "), h("strong", c.title || c.doc_id), " ", h("span.mono", `copy ${c.copy}`), " ",
        h("button.btn.btn-small", { type: "button", title: c.label, onclick: () => openDocument({ docId: c.doc_id, page: 1, copy: null }, { newTab: true }) }, "Open complete copy"),
        h("div.muted", c.label)))));
  } else if (notEstablishedSource(d)) {
    // R2-B1 (B8): completeness not established: discovery only, with the server's notice
    marks.push(h("span.prov-k.prov-discovery", "Discovery only: completeness not established"));
    body.push(h("div.notice", { role: "note", "data-source-completeness": "NOT_ESTABLISHED" }, chip("warning", "Completeness not established: discovery only"),
      " ", d.source_completeness.notice || "The completeness of this copy has not been established. Do not quote it or infer from it what the whole document decides."));
  }
  else if (notVerifiedSource(d)) {
    // R1.1 owner policy 2026-12-17: quotable by authorisation, but the completeness of the copy is not verified
    marks.push(h("span.prov-k.prov-warn", d.source_completeness.quotable_pages === 0 ? "Not for quotation: read the original pages" : "Quotable: completeness not verified"));
    body.push(h("div.notice", { role: "note", "data-source-completeness": "NOT_VERIFIED" }, chip("warning", "Completeness not verified"),
      " ", d.source_completeness.notice || "Completeness of this copy not verified: quotations are exact from the held copy; nothing about the whole document is inferred from it."));
  }
  else if (d.source_completeness?.completeness_established && d.source_completeness?.quotation_permitted) {
    marks.push(h("span.prov-k.prov-quotation", { title: d.source_completeness.label || "" }, "Quotable: all pages present"));
    body.push(h("div.notice.info", { role: "note", "data-source-completeness": "ESTABLISHED" }, d.source_completeness.label || "All pages of this copy are present, checked against its own printed page numbering."));
  }
  if (d.outcomes_withheld && !(tab.copy && tab.copy !== d.copy.sha256)) {
    marks.push(h("span.prov-k", "Outcomes withheld"));
    body.push(h("div.notice", { role: "note" }, chip("warning", "Outcomes withheld"), " ", d.outcomes_withheld_notice));
  }
  marks.push(h("span.prov-k", { title: "Extracted text and metadata are automated and not verified" }, "Candidate metadata, not verified"));
  body.push(h("div.notice.info", { role: "note" }, candidateChip("Extracted text and metadata are automated and not verified"), " Extracted text and metadata are automated and not verified."));
  const seen = session.get("prov_seen") === "1";
  const quotable = !!(d.source_completeness?.completeness_established && d.source_completeness?.quotation_permitted);
  const strip = h(`details.prov-strip.doc-prov${quotable ? ".is-quotable" : ""}`, { open: !seen || incompleteSource(d) ? "" : null },
    h("summary", ...marks.flatMap((m, i) => i ? [h("span.sep", { "aria-hidden": "true" }, "·"), m] : [m]), h("span.prov-why", "Why")), ...body);
  strip.addEventListener("toggle", () => { if (!strip.open) session.set("prov_seen", "1"); });
  add(head, strip);
  if (d.outcomes?.length && !(tab.copy && tab.copy !== d.copy.sha256)) {
    const strip = h("div.proceedings", { "aria-label": "Proceedings and candidate outcomes" }, h("span.label.muted", "Candidate outcomes (A2 extractor V4):"));
    for (const o of d.outcomes.slice(0, 6)) {
      const ev = o.evaluation;
      const fig = ev ? `P ${(ev.precision * 100).toFixed(1)}% / cov ${(ev.coverage * 100).toFixed(1)}% (field level, weighted; ${ev.human_checked ? "human-checked" : "not human-checked"})` : "not evaluated";
      add(strip, h("div.prow", h("span.mono", o.payload.proceeding_ref || "Proceeding not identified"), h("span", "·"),
        h("strong", (o.payload.label || "abstained").replaceAll("_", " ")), candidateChip(), h("span.muted", fig),
        h("button.btn-quiet.btn-small", { type: "button", onclick: () => candidatePopover(o) }, "Details")));
    }
    if (d.outcomes.length > 6) add(strip, h("span.muted", `${d.outcomes.length - 6} more in Related`));
    add(head, strip);
  }
  return head;
}

/** R2-B1 (B8): discovery-only because completeness is not established (server projection only; absent = not this case). */
function notEstablishedSource(d) {
  return !incompleteSource(d) && d?.source_completeness?.use === "DISCOVERY_ONLY";
}

/** R1.1 owner policy 2026-12-17: quotable under an authorisation while completeness is not verified (server projection). */
function notVerifiedSource(d) {
  return !incompleteSource(d) && !notEstablishedSource(d) && d?.source_completeness?.completeness_not_verified === true;
}

/** V3A-03: the copy is incomplete at source (server projection; the raw completeness field is only a fallback). */
function incompleteSource(d) {
  return d?.source_completeness ? d.source_completeness.state === "INCOMPLETE_AT_SOURCE" : d?.copy?.completeness === "TRUNCATED_AT_SOURCE";
}

function candidatePopover(c) {
  const ev = c.evaluation;
  openDialog("Candidate (automated, not verified)", h("div",
    h("p", "This value was produced by a program and has not been checked by a person. It is a research aid, not a finding."),
    h("dl.kv",
      h("dt", "Extractor"), h("dd.mono", `${c.extractor.name} ${c.extractor.version} @ ${c.extractor.commit}`),
      h("dt", "Capability restriction"), h("dd", c.capability_restriction.replaceAll("_", " ")),
      h("dt", "Deferred findings"), h("dd", c.deferred_findings?.join(", ") || "none recorded"),
      h("dt", "Measured quality"), h("dd", ev ? `precision ${ev.precision}, coverage ${ev.coverage}; ${ev.ci_note || ""}; human-checked: ${ev.human_checked ? "yes" : "no"}` : "not evaluated"),
      h("dt", "Report"), h("dd.mono", ev ? `${ev.report_path} @ ${ev.report_commit}` : "none"),
      h("dt", "Evidence"), h("dd", c.anchors.map((a) => h("div", `page ${a.page}${a.page_only ? " (page-level anchor)" : ""}`, a.extractor_quote ? h("div.muted", "Quoted by the extractor: ", h("q", a.extractor_quote)) : null))))));
}

function renderToolbar() {
  const tb = $("#toolbar"); const tab = R.tabs[R.active];
  if (!tb || !tab?.doc) return;
  clear(tb);
  const n = tab.copy ? (tab.pageCount || tab.doc.copy.page_count) : tab.doc.copy.page_count;
  const hits = tab.copy ? [] : (tab.hits || []);
  add(tb, 
    h("div.segmented", { role: "group", "aria-label": "View (T)" },
      h("button", { type: "button", "aria-pressed": String(tab.view === "original"), onclick: () => setView("original") }, "Original"),
      h("button", { type: "button", "aria-pressed": String(tab.view === "text"), onclick: () => setView("text"), disabled: tab.copy && tab.citeState === "CITED_COPY_ELIGIBLE_NOT_CURRENT" ? true : null }, "Text")),
    h("span.sep"),
    h("button.icon-btn", { type: "button", "aria-label": "Previous hit (Shift+N)", title: "Previous hit (Shift+N)", disabled: !hits.length || null, onclick: () => nextHit(-1) }, icon("prev")),
    h("span.hitcount", { "aria-live": "polite" }, hits.length ? `hit ${tab.hitIndex >= 0 ? tab.hitIndex + 1 : "–"} of ${hits.length}` : "no hits"),
    h("button.icon-btn", { type: "button", "aria-label": "Next hit (N)", title: "Next hit (N)", disabled: !hits.length || null, onclick: () => nextHit(1) }, icon("next")),
    h("span.sep"),
    h("label", { for: "pageinput", class: "muted" }, "Page "),
    h("input.pageinput#pageinput", { inputmode: "numeric", value: tab.page, "aria-label": `Page number, 1 to ${n} (P)`,
      onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); goPage(parseInt(e.target.value, 10)); } } }),
    h("span.muted", `of ${n}`),
    h("button.icon-btn", { type: "button", "aria-label": "Previous page", disabled: tab.page <= 1 || null, onclick: () => goPage(tab.page - 1) }, icon("prev")),
    h("button.icon-btn", { type: "button", "aria-label": "Next page", disabled: tab.page >= n || null, onclick: () => goPage(tab.page + 1) }, icon("next")),
    tab.view === "original" ? [h("span.sep"),
      h("button.icon-btn", { type: "button", "aria-label": "Zoom out", onclick: () => zoom(-1) }, icon("minus")),
      h("button.icon-btn", { type: "button", "aria-label": "Zoom in", onclick: () => zoom(1) }, icon("plus")),
      h("button.btn.btn-small", { type: "button", onclick: () => zoom(0) }, "Fit width"),
      h("button.btn.btn-small.tb-fitpage", { type: "button", onclick: () => zoom("page") }, "Fit page")] : null,
    h("span", { style: "flex:1" }),
    h("button.btn.btn-small", { type: "button", onclick: () => copyCitation(false), title: "Copy legal citation (C)", "aria-label": "Copy citation" }, icon("cite"), h("span.tb-label", "Copy citation")),
    h("button.btn.btn-small", { type: "button", onclick: () => copyCitation(true), title: "Copy internal reference and permalink (Shift+C)", "aria-label": "Internal reference" }, icon("copy"), h("span.tb-label", "Internal ref")),
    h("button.btn.btn-small#add-to-studio", { type: "button", onclick: () => addCurrentToStudio(), title: "Add a copy-pinned citation of this page to a private Studio document", "aria-label": "Add to Studio" }, icon("page"), h("span.tb-label", "Studio")),
    h("button.btn.btn-small.drawer-toggle", { type: "button", onclick: () => toggleCtx(), title: "Evidence and provenance (Shift+B)", "aria-label": "Evidence" }, icon("panel"), h("span.tb-label", "Evidence")),
    h("button.btn.btn-small.drawer-toggle", { type: "button", onclick: () => R.el.classList.toggle("results-open"), title: "Results", "aria-label": "Results" }, icon("list"), h("span.tb-label", "Results")));
}

export function setView(v) {
  const tab = R.tabs[R.active];
  if (!tab) return;
  if (v === "toggle") v = tab.view === "original" ? "text" : "original";
  if (v === "text" && tab.copy && tab.citeState === "CITED_COPY_ELIGIBLE_NOT_CURRENT") { toast("Text view is available for the current edition only. The cited copy is shown as its original."); return; }
  if (tab.viewer) tab.viewer.invalidate();
  tab.view = v; renderToolbar(); showView(tab);
  const vw = $("#viewer"); if (vw) vw.setAttribute("aria-label", v === "original" ? "Original document" : "Extracted text");
}

function terms() { return R.result?.highlight_terms || []; }

async function showView(tab) {
  const vw = $("#viewer");
  if (!vw) return;
  if (tab.view === "text") return showText(tab, vw);
  const pageRec = tab.doc.pages.find((p) => p.page === tab.page);
  const pageOcr = pageRec?.ocr === true;
  // owner PD-QUAL-ER2008: a page notice belongs to the current exact copy; an earlier cited copy carries none
  const notices = tab.copy ? [] : pageRec?.page_notices || [];
  if (!tab.viewer || tab.viewer.destroyed) {
    clear(vw);
    add(vw, h("div.pdf-legend", "Loading the original…"), h("div.pagewrap", { style: "width:min(800px,90%);aspect-ratio:1/1.414" }, h("div.placeholder", `Loading page ${tab.page}…`)));
    tab.viewer = new ProtectedViewer(vw, { docId: tab.docId, copy: tab.copy, onState: (s, info) => viewerState(tab, s, info) });
    window.__mimamsaViewer = tab.viewer;
    let ok = false;
    try { ok = await tab.viewer.open(); } catch (e) { viewerState(tab, "failed", e.message); return; }
    if (!ok || R.tabs[R.active] !== tab || tab.view !== "original") return;
    tab.pageCount = tab.viewer.numPages; renderToolbar();
  } else tab.viewer.host = vw;
  if (tab.view !== "original") return;
  const anchor = await anchorText(tab);
  if (R.tabs[R.active] !== tab || tab.view !== "original") return;
  await tab.viewer.render(tab.page, { terms: terms(), ocr: pageOcr, anchor, notices, parents: tab.copy ? [] : pageRec?.referred_to_by || [] });
}

// C14 S3 (F12): the text of the cited passage on the current page, used by the viewer to scroll it into view. Read from
// the verified derivative of the current edition only (never for an earlier cited copy).
async function anchorText(tab) {
  if ((!tab.passage && !tab.span) || tab.copy) return null;
  const key = tab.span ? `${tab.page}|span|${tab.span.start}-${tab.span.end}` : `${tab.page}|${tab.passage}`;
  if (tab.anchorKey === key) return tab.anchorValue;
  let value = null;
  try {
    const t = await api(`/api/documents/${encodeURIComponent(tab.docId)}/text?from=${tab.page}&to=${tab.page}`);
    const pg = t.pages.find((p) => p.page === tab.page);
    const ps = tab.span ? { start: tab.span.start, end: Math.min(tab.span.end, pg?.text.length ?? 0) } : pg?.passages.find((p) => p.id === tab.passage);
    if (pg && ps && ps.end > ps.start) value = pg.text.slice(ps.start, Math.min(ps.end, ps.start + 160));
  } catch { value = null; }
  tab.anchorKey = key; tab.anchorValue = value;
  return value;
}

function viewerState(tab, s, info) {
  // C14 F05: an unavailable original clears the header, text and evidence too, in background tabs as well
  if (s === "unavailable") { tab.viewer = null; invalidateDocument(tab.docId); return; }
  if (R.tabs[R.active] !== tab) return;
  const vw = $("#viewer");
  if (s === "failed") {
    tab.viewer = null;
    revalidateOpenDocuments();   // a transfer cut off by a withdrawal surfaces as a network failure: ask the server
    clear(vw); add(vw, h("div.error-state", { role: "alert", style: "margin:24px" }, h("h2", "The original could not be displayed in the browser"),
      h("p", "No derived or substitute file is shown in its place. You can read the extracted text (labelled as such) or check the provenance, and retry the same copy and page."),
      h("p.mono", `Reference: VIEW-${Date.now().toString(36)} · copy ${short(tab.doc.copy.sha256)} · p.${tab.page}`),
      h("div", { style: "display:flex;gap:8px" }, h("button.btn", { onclick: () => setView("text") }, "Show the Text view"),
        h("button.btn", { onclick: () => { R.ctxTab = "provenance"; renderCtx(); if (window.matchMedia("(max-width:1599px)").matches) R.el.classList.add("ctx-open"); } }, "Show provenance"),
        h("button.btn.btn-primary", { onclick: () => { window.__mimamsaTestFail = null; showView(tab); } }, "Retry the original"))));
  } else if (s === "rendered") {
    announce(`Page ${info} of ${tab.doc.copy.page_count}`);
  }
}

// V3A-02: derived text is offered as a quotation only when the server marks it quotable AND bound: the G06-verified
// derivative of a C16 copy, or a v1 copy outside C16 governance. Anything else (no binding stated) is reading/search only.
function quotableText(doc) {
  return doc?.quoting_permitted === true && (doc.text_binding === "G06_BOUND" || doc.text_binding === "NOT_C16_GOVERNED");
}

async function showText(tab, vw) {
  clear(vw);
  const box = h("article.textview", { "aria-label": "Extracted text with page markers" });
  add(vw, box);
  // V3A-03: text selected from a copy incomplete at source leaves the page labelled as discovery text, not a quotation
  // R2-B1 (B8): the same for a copy whose completeness is not established
  if (incompleteSource(tab.doc) || notEstablishedSource(tab.doc)) box.addEventListener("copy", (e) => {
    const sel = String(window.getSelection() || "");
    if (!sel || !e.clipboardData) return;
    e.preventDefault();
    const why = incompleteSource(tab.doc) ? "held copy incomplete at source" : "completeness of held copy not established";
    e.clipboardData.setData("text/plain", `${sel}\n[Copied from ${tab.doc.title || tab.docId}: ${why}; discovery only, not a quotation]`);
  });
  // R1.1 owner policy 2026-12-17: text copied from an authorised copy whose completeness is not verified keeps that qualifier
  else if (notVerifiedSource(tab.doc)) box.addEventListener("copy", (e) => {
    const sel = String(window.getSelection() || "");
    if (!sel || !e.clipboardData) return;
    e.preventDefault();
    e.clipboardData.setData("text/plain", `${sel}\n[Copied from ${tab.doc.title || tab.docId}: completeness not verified; ${tab.doc.ai_transcribed_pages || tab.doc.scanner_text_pages ? "may include AI transcription or scanner text, not the exact printed text" : "exact from the held copy"}, nothing about the whole document is inferred]`);
  });
  const from = Math.max(1, tab.page - 2), to = Math.min(tab.doc.copy.page_count, tab.page + 12);
  add(box, h("p.muted", { style: "font-family:var(--font-ui);font-size:13px" }, "Extracted text (automated, not verified). Page markers are physical pages of the original. ",
    quotableText(tab.doc) ? (notVerifiedSource(tab.doc) ? tab.doc.source_completeness.notice : "") : incompleteSource(tab.doc) ? "This copy is incomplete at source: its text is for discovery only and is not offered as a quotation."
      : tab.doc.source_completeness?.quote_refusal === "QUOTE_PERMISSION_CONFLICT" ? "The quotation permissions recorded for this text disagree or are incomplete: it is not offered as a quotation; quote from the original page."
      : tab.doc.source_completeness?.quote_refusal === "SOURCE_COMPLETENESS_NOT_ESTABLISHED" ? "The completeness of this copy has not been established: its text is for discovery only and is not offered as a quotation."
      : tab.doc.source_completeness?.quote_refusal === "TEXT_NOT_BOUND" || (tab.doc.quoting_permitted === true && !quotableText(tab.doc)) ? "This text is not bound to the derivative its admission receipt verified: for search only; quote from the original page."
      : "This text includes OCR: for search only; quote from the original page."));
  const rel = tab.doc.text_reliability;
  if (rel?.label) add(box, h("div.notice.text-unreliable", { role: "note", "data-text-reliability": rel.state }, chip("warning", rel.label),
    ` ${rel.state === "unreliable" ? "The extracted text of this copy is not reliable and is not used for search. Read the original page." : "Some passages of the extracted text are not reliable. Read the original page."} `,
    h("span.muted", rel.basis || "")));
  let data;
  try { data = await api(`/api/documents/${encodeURIComponent(tab.docId)}/text?from=${from}&to=${to}`); }
  catch (e) { add(box, h("div.error-state", { role: "alert" }, h("p", e.status === 404 ? "This document is not available in this installation." : "The text could not be loaded."))); return; }
  if (R.tabs[R.active] !== tab || tab.view !== "text") return;
  if (from > 1) add(box, h("button.btn.btn-small", { type: "button", onclick: () => { tab.page = Math.max(1, from - 10); showText(tab, vw); } }, `Earlier pages (before ${from})`));
  const t = terms();
  const rx = t.length ? new RegExp(`(?<![\\p{L}\\p{N}\\p{M}])(?:${t.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).sort((a, b) => b.length - a.length).join("|")})(?![\\p{L}\\p{N}\\p{M}])`, "giu") : null;
  let target = null;
  for (const pg of data.pages) {
    add(box, h("div.pg-divider", { id: `tp-${pg.page}` }, `Page ${pg.page}`, pg.ocr ? h("span.chip.chip-warning.ocr-note", ocrNote(pg.quotable)) : null,
      pg.low_confidence ? h("span.chip.chip-warning.ocr-note", "Low OCR confidence") : null,
      pg.page_restricted ? h("span.chip.chip-warning.ocr-note", { title: pg.restriction_notice || "" }, "Not for quotation: read the original page") : null,
      (pg.page_notices || []).map((n) => h("span.chip.chip-warning.ocr-note", n)),
      (pg.page_notices || []).length ? h("button.btn.btn-small.btn-quiet", { type: "button", onclick: () => { tab.page = pg.page; setView("original"); } }, "Show the original page") : null));
    let cursor = 0;
    const sp = !tab.copy && tab.span && pg.page === tab.page && tab.span.end <= pg.text.length ? tab.span : null;
    const parts = sp ? [{ id: null, start: 0, end: sp.start }, { id: null, start: sp.start, end: sp.end, quote: true }, { id: null, start: sp.end, end: pg.text.length }]
      : pg.passages.length ? pg.passages : [{ id: null, start: 0, end: pg.text.length }];
    if (sp) parts.splice(0, parts.length, ...parts.filter((x) => x.end > x.start));
    for (const ps of parts) {
      if (ps.start > cursor) add(box, h("div.psg", pg.text.slice(cursor, ps.start)));
      const txt = pg.text.slice(ps.start, ps.end);
      const el = h("div.psg", { id: ps.id ? `psg-${ps.id}` : null, "data-page": pg.page }, rx ? highlightText(txt, rx) : txt);
      if (ps.quote) { el.classList.add("quote-span", "target"); el.setAttribute("aria-label", "Quoted passage"); target = el; }
      else if (ps.id && ps.id === tab.passage) { el.classList.add("target"); target = el; }
      add(box, el); cursor = ps.end;
    }
    if (cursor < pg.text.length) add(box, h("div.psg", pg.text.slice(cursor)));
    if (!pg.text.trim()) add(box, h("p.muted", "No text on this page in the derivative."));
  }
  if (to < tab.doc.copy.page_count) add(box, h("button.btn.btn-small", { type: "button", onclick: () => { tab.page = to + 1; showText(tab, vw); } }, `Later pages (after ${to})`));
  (target || $(`#tp-${tab.page}`, box))?.scrollIntoView({ block: "start" });
}

function highlightText(txt, rx) {
  const frag = document.createDocumentFragment();
  let pos = 0;
  for (const m of txt.matchAll(rx)) { frag.append(txt.slice(pos, m.index), h("mark", m[0])); pos = m.index + m[0].length; }
  frag.append(txt.slice(pos));
  return frag;
}

export function goPage(n) {
  const tab = R.tabs[R.active];
  if (!tab || !Number.isFinite(n)) return;
  n = Math.max(1, Math.min(tab.copy ? (tab.pageCount || tab.doc.copy.page_count) : tab.doc.copy.page_count, n));
  tab.page = n; tab.passage = null; tab.span = null;
  tab.hitIndex = (tab.hits || []).findIndex((x) => x.page === n);
  R.nav.replace(docUrl(tab));
  renderToolbar(); showView(tab);
}
export function focusPageInput() { const p = $("#pageinput"); if (p) { p.focus(); p.select(); } }
export function nextHit(d) {
  const tab = R.tabs[R.active];
  if (!tab || !tab.hits?.length) { toast("No search hits in this document"); return; }
  tab.hitIndex = (tab.hitIndex + d + tab.hits.length) % tab.hits.length;
  const hit = tab.hits[tab.hitIndex];
  tab.page = hit.page; tab.passage = hit.passage_id; tab.span = null;
  R.nav.replace(docUrl(tab));
  renderToolbar(); showView(tab);
}
function zoom(dir) {
  const tab = R.tabs[R.active];
  if (!tab?.viewer) return;
  if (dir === "page") { tab.viewer.setScale("page"); return; }
  const cur = typeof tab.viewer.scale === "number" ? tab.viewer.scale : (tab.viewer.lastScale || 1.2);
  tab.viewer.setScale(dir === 0 ? null : Math.max(0.5, Math.min(3, cur + dir * 0.2)));
}

// C15 WP6: copy-pinned citation (and, when a passage is selected on the current edition, a quotation) to the Studio.
function addCurrentToStudio() {
  const tab = R.tabs[R.active];
  if (!tab?.doc) return;
  const hit = (tab.hits || [])[tab.hitIndex];
  const para = hit && hit.page === tab.page ? hit.paragraph_label : null;
  openAddToStudio({ doc_id: tab.docId, copy: (tab.copy || tab.doc.copy?.sha256 || "").slice(0, 12), page: tab.page, passage_id: tab.copy || !quotableText(tab.doc) ? null : tab.passage, para,   // OCR text is never offered as a quotation
    label: `${tab.doc.title || tab.docId}, p.${tab.page}` });
}

export async function copyCitation(internal) {
  const tab = R.tabs[R.active];
  if (!tab?.doc) return;
  if (tab.copy && tab.citeState === "CITED_COPY_ELIGIBLE_NOT_CURRENT") {
    const ref = `[${tab.docId} · copy ${short(tab.copy)} · p.${tab.page} · cited copy, not the current edition]`;
    if (await copyText(ref)) toast("Internal reference to the cited copy copied"); return;
  }
  const hit = (tab.hits || [])[tab.hitIndex];
  const para = hit && hit.page === tab.page ? hit.paragraph_label : null;
  try {
    const c = await api(`/api/documents/${encodeURIComponent(tab.docId)}/citation?page=${tab.page}${para ? `&para=${encodeURIComponent(para)}` : ""}`);
    const text = internal ? c.internal_reference : c.legal;
    const ok = await copyText(text);
    toast(ok ? `${internal ? "Internal reference" : "Legal citation"} copied${citationNotes(c, internal)}` : "Copy was blocked by the browser");
    window.__mimamsaLastCopy = text;
  } catch (e) { toast(e.message); }
}

// Text read from a scan always says so; "search only" exactly where the page may not be quoted (SourceCompleteness.OcrNote).
function ocrNote(quotable) {
  return quotable === true ? "Text read from a scan. Check it against the original page before relying on it." : "OCR text: for search only. Quote from the original page.";
}

// Every qualification that applies to the cited page goes with the copy toast: a page notice never hides a restriction,
// completeness or OCR note, nor the reverse (the states are independent in the quotation policy).
function citationNotes(c, internal) {
  const n = [];
  if (c.restriction_notice) n.push(c.restriction_notice);
  for (const x of c.page_notices || []) n.push(x);
  if (c.completeness_note) n.push(c.completeness_note);
  else if (c.ocr_note && !internal) n.push(c.ocr_note);
  return n.length ? ". " + n.join(" ") : "";
}

// ------------------------------------------------------------------ context pane
export function openCtxTab(name) {
  R.ctxTab = name; renderCtx();
  if (window.matchMedia("(max-width: 1599px)").matches) R.el.classList.add("ctx-open"); else R.el.classList.remove("no-ctx");
  $(`#ctx-tab-${name}`)?.focus();
}

function renderCtx() {
  const ctx = $("#ctx"); const tab = R.tabs[R.active];
  if (!ctx || !tab?.doc) return;
  clear(ctx);
  const tabs = [["evidence", "Evidence"], ["provenance", "Provenance"], ["related", "Related"], ["cited", "Cited/Citing"], ["notes", "Notes"]];
  add(ctx, h("div.ctx-tabs", { role: "tablist", "aria-label": "Context" }, tabs.map(([k, l]) =>
    h("button", { role: "tab", id: `ctx-tab-${k}`, "aria-selected": String(R.ctxTab === k), "aria-controls": "ctx-body", tabindex: R.ctxTab === k ? "0" : "-1",
      onclick: () => { R.ctxTab = k; renderCtx(); },
      onkeydown: (e) => { if (e.key === "ArrowRight" || e.key === "ArrowLeft") { const i = tabs.findIndex((t) => t[0] === R.ctxTab); R.ctxTab = tabs[(i + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length][0]; renderCtx(); $(`#ctx-tab-${R.ctxTab}`).focus(); } } }, l))));
  const body = h("div.ctx-body#ctx-body", { role: "tabpanel", "aria-labelledby": `ctx-tab-${R.ctxTab}`, tabindex: "0" });
  add(ctx, body);
  const d = tab.doc;
  if (R.ctxTab === "evidence") {
    add(body, h("p.muted", "Seven separate status axes, in fixed order. No single “verified” state exists."));
    for (const a of d.status_axes) {
      const pv = a.policy_v1;
      add(body, h("details.axis", { "data-axis": a.axis }, h("summary", h("span.axis-name", a.label), axisChip(a.axis, a.value)),
        h("div.basis", h("div", a.basis || "No basis recorded."), a.evidence_ref ? h("div.mono", `Evidence: ${a.evidence_ref}`) : null,
          a.recorded_at ? h("div.muted", `Recorded ${fmtDate(a.recorded_at)}`) : null,
          a.axis === "legal_approval" ? h("div", "Closed: needs a Legal Reviewer appointment and recorded approvals. No legal reasoning is available in this version.") : null,
          pv ? h("dl.kv", { style: "margin-top:6px" }, Object.entries(pv).map(([k, v]) => [h("dt", k.replaceAll("_", " ")), h("dd", v === null ? "not recorded" : String(v).replaceAll("_", " "))])) : null)));
    }
    add(body, h("div.sect", { style: "margin-top:16px" }, h("h3", "Checked by this installation"),
      h("dl.kv", h("dt", "Importer"), h("dd", "Copy SHA-256, size, content type and page count verified from the bundled bytes before activation"),
        h("dt", "At service start"), h("dd", d.copy.rehashed_at_load ? "Original re-hashed from the vault: matches" : "Original did not re-hash: not served"),
        h("dt", "Derived text"), h("dd", "Page and passage hashes verified; text is automated (not checked against the page image)",
          d.text_binding === "G06_BOUND" ? ". It is the derivative this copy's admission receipt verified." : ""))));
  } else if (R.ctxTab === "provenance") {
    const p = d.provenance;
    // C14 S3: grouped, plain-language provenance (same facts as B1, read top-down: where from, this copy, this library)
    const group = (title, lead, ...rows) => h("div.sect.prov", h("h3", title), lead ? h("p.muted", lead) : null, h("dl.kv", ...rows));
    const rel = d.text_reliability;
    add(body,
      group("Where it came from", `Downloaded from ${host(p.source_url)} on ${fmtDate(p.retrieved_at) || "a date not recorded"}.`,
        h("dt", "Source URL"), h("dd", h("span.mono", p.source_url || "not recorded"), " ", p.source_url ? h("button.btn-quiet.btn-small", { type: "button", onclick: async () => toast(await copyText(p.source_url) ? "Source URL copied" : "Copy blocked") }, "Copy") : null),
        h("dt", "Retrieved"), h("dd", p.retrieved_at || "not recorded"),
        h("dt", "Channel"), h("dd", p.acquisition_channel || ""), h("dt", "Source system"), h("dd", p.source_system || "not recorded"),
        h("dt", "Record id"), h("dd.mono", p.source_record_id || "not recorded"), h("dt", "Original file name"), h("dd.mono", p.original_filename || "not recorded"),
        h("dt", "Other URLs (aliases)"), h("dd", (p.aliases || []).length ? p.aliases.map((a) => h("div.mono", a.source_url)) : "none")),
      group("This copy", `The original file is identified by its SHA-256 and was re-checked when this service started.`,
        h("dt", "SHA-256"), h("dd", h("div.copybox", h("code", d.copy.sha256), h("button.btn-quiet.btn-small", { type: "button", onclick: async () => toast(await copyText(d.copy.sha256) ? "SHA-256 copied" : "Copy blocked") }, "Copy"))),
        h("dt", "Size"), h("dd", `${d.copy.bytes.toLocaleString("en-GB")} bytes · ${d.copy.page_count} physical pages`),
        h("dt", "Language"), h("dd", d.language_name || d.language || "not recorded"),
        h("dt", "Extracted text"), h("dd", `${d.text_method}${d.ai_transcribed_pages ? `; ${d.ai_transcribed_pages} page(s) transcribed by AI from the page image` : ""}${d.scanner_text_pages ? `; ${d.scanner_text_pages} page(s) of scanner text (OCR)` : ""}${d.ocr_confidence != null ? ` · OCR mean confidence ${d.ocr_confidence}` : ""} · ${p.pipeline.name} ${p.pipeline.version} · text ${short(p.pipeline.text_sha256)}`,
          rel?.label ? h("div", chip("warning", rel.label), " ", h("span.muted", rel.basis)) : rel?.basis ? h("div.muted", rel.basis) : null),
        h("dt", "Vault key"), h("dd.mono", d.copy.vault_key)),
      group("In this library", null,
        h("dt", "Release"), h("dd.mono", p.release_id), h("dt", "Generation"), h("dd.mono", p.generation),
        h("dt", "Corpus repository"), h("dd.mono", p.hf ? `${p.hf.repo} @ ${p.hf.revision?.slice(0, 12)}` : "not recorded"), h("dt", "Path"), h("dd.mono", p.hf?.path || ""),
        h("dt", "Published"), h("dd", p.publication_history.map((x) => h("div", `${x.channel.replaceAll("_", " ").toLowerCase()} · ${x.release_id}${x.actor ? " · " + x.actor : ""}`)))),
      group("Notes", null,
        h("dt", "Access marking"), h("dd", p.access_marking || "none printed (as recorded)"),
        h("dt", "Corpus status note"), h("dd", d.corpus_status_note || "none")));
  } else if (R.ctxTab === "related") {
    add(body, h("div.absence", d.absence_notice));
    if (d.outcomes.length) {
      const s = h("div.sect", h("h3", `Candidate outcomes (${d.outcomes.length})`));
      for (const o of d.outcomes) add(s, candCard(o, `${(o.payload.label || "abstained").replaceAll("_", " ")} · ${o.payload.proceeding_ref || "proceeding not identified"}`));
      add(body, s);
    }
    if (d.provision_versions.length) {
      const s = h("div.sect", h("h3", `Temporal version candidates (A4, ${d.provision_versions.length})`),
        h("p.muted", "Temporal chain not established. Dates are shown only as the record states them; a publication date is never treated as commencement."));
      for (const v of d.provision_versions.slice(0, 80)) add(s, h("div.cand", h("div.cand-head", candidateChip(v.label), h("strong", { title: v.version_id }, `${v.provision}`)),
        h("div.cand-body", h("div", v.change_summary || ""), h("div", `Effective from: ${v.effective_from.status?.replaceAll("_", " ") || "not recorded"}${v.effective_from.reported_date ? ` (reported ${v.effective_from.reported_date})` : ""} · currency: ${v.currency || "not recorded"}`),
          v.evidence.filter((e) => e.page).map((e) => h("div", h("a", { href: "#", onclick: (ev) => { ev.preventDefault(); openDocument({ docId: e.doc_id, page: e.page }); } }, `Evidence: ${e.role.replaceAll("_", " ")} p.${e.page}`))))));
      add(body, s);
    }
    if (!d.outcomes.length && !d.provision_versions.length && !STATUTE_TYPES.has(d.doc_type)) add(body, h("p.muted", "No related candidate records for this document."));
    if (STATUTE_TYPES.has(d.doc_type)) {
      // C14 S3: statutory relationships for the sections printed on the current page, and the instrument's notices
      const rbox = h("div.sect", { "data-rel": "statutory" }, h("h3", `Statutory relationships (page ${tab.page})`), h("span.skeleton.w60"));
      add(body, rbox);
      bindRelations(rbox, `/api/documents/${encodeURIComponent(d.doc_id)}/relations?page=${tab.page}`,
        { nav: R.nav, onOpen: (docId, page) => openDocument({ docId, page }, { newTab: docId !== d.doc_id }) });
    }
  } else if (R.ctxTab === "cited") {
    add(body, h("div.absence", "Extracted citations: candidates. Absence of a citation is not absence of authority. A citation does not establish how one court treated another."));
    const out = h("div.sect", h("h3", `Cites (${d.edges_out_total} extracted)`));
    if (!d.edges_out.length) add(out, h("p.muted", "No extracted links. This does not mean there is no related or adverse authority."));
    for (const e of d.edges_out.slice(0, 150)) add(out, edgeCard(e, d));
    if (d.edges_out_total > d.edges_out.length) add(out, h("p.muted", `${d.edges_out_total - d.edges_out.length} more not listed in B1.`));
    const inc = h("div.sect", h("h3", `Cited by, within this library (${d.edges_in.length})`));
    if (!d.edges_in.length) add(inc, h("p.muted", "No extracted links. This does not mean there is no related or adverse authority."));
    for (const x of d.edges_in) add(inc, h("div.cand", h("div.cand-head", candidateChip(), h("span", x.candidate.payload.relation.replaceAll("_", " ").toLowerCase())),
      h("div.cand-body", h("a", { href: "#", onclick: (ev) => { ev.preventDefault(); openDocument({ docId: x.from_doc, page: x.candidate.anchors[0]?.page || 1 }, { newTab: true }); } }, x.from_title || x.from_doc),
        x.candidate.anchors[0] ? ` · p.${x.candidate.anchors[0].page}` : "")));
    add(body, out, inc);
  } else {
    add(body, h("p", "Private notes and pins are not part of the B1 prototype."), h("p.muted", "When they arrive they are stored on the server for your account only, never in the browser, and never shared or searched by others."));
  }
}

function candCard(c, title) {
  const ev = c.evaluation;
  return h("div.cand", h("div.cand-head", candidateChip(), h("strong", title)),
    h("div.cand-body", h("div", ev ? `Measured (field level, weighted): precision ${(ev.precision * 100).toFixed(1)}%, coverage ${(ev.coverage * 100).toFixed(1)}%; ${ev.human_checked ? "human-checked" : "not human-checked"}` : "Not evaluated"),
      h("div", `Restriction: ${c.capability_restriction.replaceAll("_", " ")}`),
      c.anchors.map((a) => h("div", h("a", { href: "#", onclick: (e) => { e.preventDefault(); goPage(a.page); } }, `Open evidence page ${a.page}`), a.page_only ? h("span.muted", " (page-level anchor)") : null,
        a.extractor_quote ? h("div.muted", "Quoted by the extractor: ", h("q", a.extractor_quote.slice(0, 280))) : null)),
      h("button.btn-quiet.btn-small", { type: "button", onclick: () => candidatePopover(c) }, "Details")));
}

function edgeCard(e, d) {
  const p = e.payload;
  const rel = p.relation.replaceAll("_", " ").toLowerCase();
  const proposed = !["CITES_JUDGMENT", "CITES_PROVISION", "QUOTES_PROVISION"].includes(p.relation);
  return h("div.cand", h("div.cand-head", candidateChip(), h("span", rel), proposed ? h("span.chip.chip-warning", "Proposed, not verified") : null),
    h("div.cand-body", e.target_in_library ? h("a", { href: "#", onclick: (ev) => { ev.preventDefault(); openDocument({ docId: e.target_in_library.doc_id, page: 1 }, { newTab: true }); } }, e.target_in_library.title)
      : h("span", p.target?.raw_reference ? h("span.mono", p.target.raw_reference)
          : p.target?.resolved ? "A judgment identified by the extractor that is not held in this library" : "Reference not resolved by the extractor",
        p.evidence_text ? h("div.muted", "Cited in: ", h("q", p.evidence_text.slice(0, 240))) : null),
      e.anchors[0] ? h("div", h("a", { href: "#", onclick: (ev) => { ev.preventDefault(); goPage(e.anchors[0].page); } }, `Evidence on p.${e.anchors[0].page}`)) : null));
}

export function currentDoc() { return R.tabs[R.active]; }

/** Destroy every viewer and forget all research state; in-flight searches are invalidated (their results dropped). */
export function resetResearch() {
  for (const t of R.tabs) { try { t.viewer && t.viewer.destroy(); } catch { /* ignore */ } }
  if (R.abort) { try { R.abort.abort(); } catch { /* ignore */ } }
  R.reqSeq++;
  Object.assign(R, { query: "", filters: emptyFilters(), result: null, flat: false, sort: "relevance", page: 1, service: "", selected: -1, plainConfirmed: false,
                     tabs: [], active: -1, ctxTab: "evidence", ctxOpen: false, railOpen: false, resultsOpen: false, el: null, abort: null, mode: "search" });
  resetAsk();   // no question or answer survives a sign-out
  window.__mimamsaViewer = null; window.__mimamsaLastCopy = null;
  resetRecent();   // a new user never sees the previous user's recent items (PR #57 P2)
}

/** A URL naming a copy that is not eligible: the one generic notice, no content. */
export function showDocNotice(notice, state) {
  const pane = $("#docpane");
  if (!pane) return;
  clear(pane);
  add(pane, h("div.docempty", { role: "alert" }, h("h2", "Not available"), h("p.notice", { "data-cite-state": state }, notice)));
}
export function hasResults() { return !!R.result; }

// ------------------------------------------------------------------ C14 F05: policy-aware invalidation
// A withdrawal is enforced on the server for every new request. These functions make the client match: an open tab
// whose document is no longer available loses its viewer, header, text and evidence, and shows the one generic notice.

function renderUnavailable(pane, ctx) {
  add(pane, h("div.docempty", { role: "alert", "data-invalidated": "true" }, h("h2", "Not available"),
    h("p", "This document is not available in this installation."),
    h("p.muted", "Anything already displayed has been cleared.")));
  if (ctx) { clear(ctx); add(ctx, h("div.ctx-body", h("p.muted", "Nothing is shown for a document that is not available."))); }
}

/** Clear every open tab of `docId` and show the generic notice in its place. Safe to call repeatedly. */
export function invalidateDocument(docId) {
  let hit = false;
  for (const t of R.tabs) {
    if (t.docId !== docId) continue;
    hit = true;
    try { t.viewer && t.viewer.destroy(); } catch { /* ignore */ }
    Object.assign(t, { viewer: null, doc: null, hits: [], hitIndex: -1, unavailable: true });
  }
  if (window.__mimamsaViewer && window.__mimamsaViewer.docId === docId) window.__mimamsaViewer = null;
  if (hit && R.tabs[R.active]?.docId === docId) renderDocPane();
  return hit;
}

/** Re-check every open tab against the server (after an epoch change or on the periodic poll). A tab naming an
 *  earlier copy is re-checked through the citation resolver; any other tab through the document route.
 *  Uses plain fetch, not api(): a background re-check must never change the connection state (the connection-lost
 *  view is owned by the user's own requests), and a network failure means "cannot tell yet", not "unavailable". */
let revalidating = null;
async function stillAvailable(t) {
  const url = t.copy
    ? `/api/cite?doc=${encodeURIComponent(t.docId)}&sha=${encodeURIComponent(t.copy.slice(0, 12))}&page=${t.page || 1}`
    : `/api/documents/${encodeURIComponent(t.docId)}`;
  let r;
  try { r = await fetch(url, { headers: { Accept: "application/json" }, credentials: "same-origin", cache: "no-store" }); }
  catch { return null; }
  if (r.status === 401) return null;                          // session handling stays with the API client
  if (r.status === 404 || r.status === 403) return false;
  if (!r.ok) return null;
  if (!t.copy) return true;
  let j = null; try { j = await r.json(); } catch { return null; }
  return j?.state === "CITED_COPY_ELIGIBLE" || j?.state === "CITED_COPY_ELIGIBLE_NOT_CURRENT";
}
// Codex review of PR #70: a re-check that cannot decide (network error, 5xx) must not be lost once the new epoch has
// been recorded, so it stays pending and the periodic poll retries it; and an epoch change that arrives while a pass
// is running triggers another full pass, because the running one may have checked a tab before the change.
let recheckPending = false, rerunRequested = false;
export function hasPendingRecheck() { return recheckPending; }
export function revalidateOpenDocuments() {
  if (revalidating) { rerunRequested = true; return revalidating; }
  revalidating = (async () => {
    do {
      rerunRequested = false;
      let unresolved = false;
      const seen = new Set();
      for (const t of [...R.tabs]) {
        const key = t.docId + "|" + (t.copy || "");
        if (t.unavailable || seen.has(key)) continue;
        seen.add(key);
        const ok = await stillAvailable(t);
        if (ok === false) invalidateDocument(t.docId);
        else if (ok === null) unresolved = true;
      }
      recheckPending = unresolved;
    } while (rerunRequested);
  })().finally(() => { revalidating = null; });
  return revalidating;
}
export function openDocumentCount() { return R.tabs.filter((t) => !t.unavailable).length; }
void apiState;
