// R1.1: the Manual of Military Law reader (/manual). Shown only when the session carries the manual_reader capability.
// Read-only and the same for Admin and User. Contents on the left, search on top, one paragraph or provision page at a
// time on the right. Every view says the Manual is guidance, not law; cited provisions open the held Act or Rules.
// All text is inserted as text nodes and nothing is kept in browser storage.
import { api } from "./api.js";
import { h, append, clear, readingPage } from "./ui.js";
const add = (el, ...k) => append(el, k);

const url = (p) => { const u = new URLSearchParams(Object.entries(p).filter(([, v]) => v)); return "/manual" + (u.size ? "?" + u : ""); };
const short = (u) => (u.kind === "paragraph" ? `Para ${u.number}` : u.group === "Army Act 1950" ? `Section ${u.number}` : `Rule ${u.number}`);
const STATUS = { omitted: "Omitted from the Act or Rules", repealed: "Repealed", amended: "Amended since enactment" };
const badge = (st) => (STATUS[st] ? h(`span.chip${st === "amended" ? "" : ".chip-warning"}`, STATUS[st]) : null);
const title = (t) => (t === t.toUpperCase() ? t.toLowerCase().replace(/(^|[\s\-—])([a-z])/g, (m, a, b) => a + b.toUpperCase()).replace(/\b(Of|The|And|In|To|For|A|An)\b/g, (w) => w.toLowerCase()).replace(/^./, (c) => c.toUpperCase()) : t);
const paras = (t) => t.replace(/\r/g, "").split(/\n\s*\n/).map((x) => x.replace(/\s*\n\s*/g, " ").trim()).filter(Boolean).map((x) => h("p", x));

let toc = null;   // headings of this signed-in view; dropped when the page is left for another session
export async function manualPage(main, nav, params) {
  const id = params.get("u"), q = (params.get("q") || "").trim();
  clear(main);
  const go = (p) => (e) => { e?.preventDefault(); nav.go(url(p)); };
  const link = (p, ...k) => h("a", { href: url(p), onclick: go(p) }, ...k);
  const box = h("input#manual-q", { type: "search", value: q, maxlength: "300", placeholder: "Search the Manual, or type section 39 or rule 22", "aria-label": "Search the Manual" });
  const side = h("nav.manual-toc", { "aria-label": "Manual contents" }), body = h("div.manual-body", { "aria-live": "polite" });
  const note = h("p.notice#manual-notice", { role: "note" });
  add(main, h("section.page.manual-page", { "aria-label": "Manual of Military Law" }, h("div.page-inner",
    h("h1", "Manual of Military Law"), note,
    h("form.manual-search", { role: "search", onsubmit: (e) => { e.preventDefault(); const v = box.value.trim(); if (v.length > 1) nav.go(url({ q: v })); } }, box, h("button.btn", { type: "submit" }, "Search")),
    h("div.manual-grid", side, body))));
  const live = readingPage(body, () => manualPage(main, nav, params));
  const fail = (el, e) => { live.pending = e?.status !== 404; clear(el); add(el, h("p.notice", { role: "alert" }, e?.status === 404 ? "This part of the Manual was not found." : "The Manual could not be loaded. Try again.")); };

  try { toc = await api("/api/manual/contents"); } catch (e) { return fail(body, e); }
  if (!side.isConnected) return;
  note.textContent = toc.notice;
  add(side, ...toc.groups.map((g) => h("details", { open: g.units.some((u) => u.id === id) },
    h("summary", g.kind === "paragraph" ? `${g.group}: ${title(g.title)}` : g.group, h("span.muted", ` (${g.units.length})`)),
    h("ul", ...g.units.map((u) => h("li", h("a", { href: url({ u: u.id, q }), "aria-current": u.id === id ? "page" : null, onclick: go({ u: u.id, q }) }, h("span.mono", short({ ...u, kind: g.kind, group: g.group })), " ", u.heading), u.status && u.status !== "amended" ? badge(u.status) : null))))));
  side.querySelector("[aria-current=page]")?.scrollIntoView({ block: "nearest" });

  if (id) {
    let u; try { u = await api("/api/manual/unit?id=" + encodeURIComponent(id)); } catch (e) { return fail(body, e); }
    if (!body.isConnected) return;
    add(body, q ? h("p", link({ q }, "← Results for “" + q + "”")) : null,
      h("p.muted", u.kind === "paragraph" ? `${u.group}: ${title(u.title)}` : `The Manual on the ${u.group}`),
      h("h2", short(u), u.heading ? ": " + u.heading : "", " ", badge(u.status)),
      h("p.muted", u.edition, u.status_recorded ? "" : " Whether this provision has been amended is not recorded here: read the held text."),
      u.not_held.length ? h("p.ask-law-status", { role: "note" }, h("strong", "Not in this library: "), u.not_held.join("; "), ". This text refers to it, so check the original.") : null,
      ...u.removed.map((c) => h("p.ask-law-status", { role: "note" }, h("strong", `This text mentions ${c.subject}. `), c.text)),
      ...u.replaced_codes.map((c) => h("p.ask-law-status", { role: "note" }, h("strong", `This text refers to ${c.title}. `), c.text)));
    if (u.kind === "provision") {
      const p = u.provisions[0];
      if (p?.link) add(body, h("p", h("a.btn", { href: p.link, onclick: (e) => { e.preventDefault(); nav.go(p.link); } }, "Read the held text of this provision"), " ",
        p.view ? h("a.btn", { href: p.view, onclick: (e) => { e.preventDefault(); nav.go(p.view); } }, "Amendments, judgments and related provisions") : null));
      if (u.text.trim()) add(body, h("h3", "As printed in the Manual"), h("div.manual-text", ...paras(u.text)));
      add(body, h("h3", "Notes"), u.notes.trim() ? h("div.manual-text", ...paras(u.notes)) : h("p.muted", "The Manual has no notes on this provision in the text held here."));
      if (u.cited_by?.length) add(body, h("h3", "Explained in"), h("ul", ...u.cited_by.map((c) => h("li", link({ u: c.id }, c.label), c.heading ? " " + c.heading : ""))));
    } else {
      add(body, h("div.manual-text", ...paras(u.text)));
      if (u.provisions.length) add(body, h("h3", "Provisions cited"), h("ul.manual-refs", ...u.provisions.map((p) => h("li",
        p.link ? h("a", { href: p.link, onclick: (e) => { e.preventDefault(); nav.go(p.link); } }, p.label) : h("span", p.label),
        p.heading ? ` ${p.heading}` : "", " ", badge(p.status), p.manual ? [" · ", link({ u: p.manual }, "Manual’s notes")] : null))));
    }
    if (u.regulations.length) add(body, h("h3", "Regulations for the Army: paragraphs cited"), h("p.muted", "Numbers as the Manual prints them. The Manual may have used another edition, so check that the paragraph is on the same subject."), h("ul.manual-refs", ...u.regulations.map((p) => h("li",
      p.view ? h("a", { href: p.view, onclick: (e) => { e.preventDefault(); nav.go(p.view); } }, `Paragraph ${p.number}`) : `Paragraph ${p.number}`,
      p.view ? (p.heading ? ` ${p.heading}` : "") : h("span.muted", " No text in the copy held here: check the original.")))));
    add(body, h("p.manual-steps", u.previous ? link({ u: u.previous }, "← Previous") : null, " ", u.next ? link({ u: u.next }, "Next →") : null));
  } else if (q) {
    let r; try { r = await api("/api/manual/search?q=" + encodeURIComponent(q)); } catch (e) { return fail(body, e); }
    if (!body.isConnected) return;
    add(body, h("h2", r.results.length ? `${r.results.length} result${r.results.length === 1 ? "" : "s"} for “${q}”` : `Nothing in the Manual matches “${q}”`),
      r.results.length ? h("ol.manual-results", ...r.results.map((x) => h("li",
        link({ u: x.id, q }, h("strong", short(x)), x.heading ? ": " + x.heading : ""), " ", badge(x.status),
        h("div.muted", x.kind === "paragraph" ? `${x.group}: ${title(x.title)}` : x.group), h("p", x.snippet)))) : h("p", "Try fewer or different words, or a section or rule number."));
  } else add(body, h("p", "Choose a chapter, section or rule, or search the Manual."),
      h("p.muted", "Held here: the Part I chapters and the Manual’s pages on the Army Act and Army Rules. Volume III and the forms are not included yet."));
}
