// R1.1 annotated provision view (/provision/{document}/{number}). One provision per screen: what it says in the held
// text, what is recorded about changes to it, the Manual's note, related provisions, judgments that cite it, and what is
// not in this library. Read-only and the same for Admin and User. The Manual's note comes from the Manual's own route
// and appears only when the session may read it. All text is inserted as text nodes; nothing is kept in browser storage.
import { api } from "./api.js";
import { h, append, clear, fmtDate, readingPage } from "./ui.js";
import { renderRelations } from "./relations.js";
const add = (el, ...k) => append(el, k);
const FIRST = 8;

export async function provisionPage(main, nav, docId, number, manualOn) {
  clear(main);
  const body = h("div.page-inner.provision", { "aria-live": "polite" }, h("p.muted", "Loading…"));
  add(main, h("section.page", { "aria-label": "Provision" }, body));
  const live = readingPage(body, () => provisionPage(main, nav, docId, number, manualOn));
  const to = (href, ...k) => h("a", { href, onclick: (e) => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); nav.go(href); } }, ...k);
  const page = (p) => to(`/d/${encodeURIComponent(p.doc_id)}${p.page ? "?p=" + p.page : ""}`, p.title, p.page ? `, page ${p.page}` : "");
  const prov = (p) => [to(p.href, p.label), p.heading ? ` ${p.heading}` : "", p.omitted ? [" ", h("span.chip.chip-warning", "Omitted")] : null];
  const card = (id, title, ...k) => h("section.prov-card", { id, "aria-labelledby": id + "-h" }, h("h3", { id: id + "-h" }, title), ...k);
  const more = (items, make, word) => {          // long lists show their first few until asked
    const list = h("ul.prov-list", ...items.slice(0, FIRST).map(make));
    if (items.length <= FIRST) return list;
    const b = h("button.btn", { type: "button", onclick: () => { add(list, ...items.slice(FIRST).map(make)); b.remove(); } }, `Show all ${items.length} ${word}`);
    return [list, b];
  };

  let r;
  try { r = await api(`/api/provision?doc=${encodeURIComponent(docId)}&number=${encodeURIComponent(number)}`); }
  catch (e) {
    if (!body.isConnected) return;
    live.pending = e?.status !== 404;
    clear(body); add(body, h("h2", e?.body?.state === "not_separated" ? "Not shown on its own" : "Not available"), h("p", { role: "alert" }, e?.status === 404 ? (["blank", "not_separated", "no_such_number"].includes(e.body?.state) ? e.body.notice : "This provision was not found in the text held here.") : "The provision could not be loaded. Try again."),
      e?.body?.state === "not_separated" ? h("p", h("a", { href: e.body.link }, `Open page ${e.body.page}`)) : null,
      e?.body?.state === "no_such_number" ? h("p", h("a", { href: e.body.link }, "Open the document")) : null,
      h("p", to("/s", "Acts, Rules and Regulations")));
    return;
  }
  if (!body.isConnected) return;
  clear(body);
  const p = r.provision, warn = r.status.code !== "no_change";
  const manualBox = h("div"), relBox = h("div"), notHeldBox = h("ul.prov-list");
  const notHeld = (name, why) => { add(notHeldBox, h("li", h("strong", name), h("div.muted", why))); notHeldCard.hidden = false; };
  const notHeldCard = card("prov-notheld", "Referred to, but not in this library", notHeldBox, h("p.muted", "Check these in the original before relying on this provision."));
  notHeldCard.hidden = true;
  const step = (x, word) => (x ? to(x.href, word === "Next" ? `${x.label} →` : `← ${x.label}`) : null);

  add(body,
    h("p.muted", to(`/s/${encodeURIComponent(r.doc_id)}/${encodeURIComponent(p.number)}`, r.title)),
    h("h2", p.heading ? `${p.label}. ${p.heading}` : p.label),
    h(`p.prov-status${warn ? ".warn" : ""}`, { role: "note" }, h("strong", r.status.label + ". "), r.status.text),

    card("prov-text", p.omitted ? "As printed now" : "Text held here",
      ...r.source_notices.map((x) => h("p.prov-flag", { role: "note" }, x)),
      r.text.length ? h("div.manual-text", ...r.text.map((x) => h("p", x))) : h("p.muted", "The text could not be separated from the page. Open the original."),
      r.ocr ? h("p.muted", r.quotable === true ? "Read from a scan. Check it against the original page before relying on it." : "Read from a scan, so it may contain errors. Quote from the original page.") : null,
      h("p", to(`/d/${encodeURIComponent(r.doc_id)}?p=${r.page}`, `Open the original, page ${r.page}`), r.prints_notes ? h("span.muted", " The held copy also prints notes below this provision.") : null)),

    r.annexures?.length ? card("prov-annexures", "Annexures, appendices and forms",
      more(r.annexures, (x) => h("li", x.link ? [to(x.link, x.name, `, page ${x.page}`), x.beside ? h("div.muted", x.beside) : null] : [x.name, h("div.muted", x.notice)]), "entries")) : null,

    card("prov-history", "Amendments and earlier versions",
      r.history.length ? h("ol.prov-history", ...r.history.map((v) => h("li",
        h("strong", v.change), h("div", v.instrument, v.instrument_date ? h("span.muted", ` · ${v.instrument_date}`) : null),
        h(`div${v.date_stated ? "" : ".muted"}`, v.when),
        v.conflicting ? h("div.prov-flag", "The sources held here differ on this change. Compare them.") : null,
        ...v.savings.map((x) => h("div", "Savings: ", x)),
        v.pages.length ? h("div", "Read: ", ...v.pages.flatMap((x, i) => [i ? "; " : "", page(x)])) : null,
        v.instrument_held ? null : h("div.muted", v.is_change ? "The instrument itself is not in this library." : "No page of the text as first published is linked to this provision here. The held text is a later compilation."))))
        : h("p", "No version of this provision is recorded."),
      h("p.muted", r.history_note)),
    manualBox,

    card("prov-related", "Related provisions",
      r.refers_to.length ? [h("h4", "This provision refers to"), more(r.refers_to, (x) => h("li", prov(x.provision), x.same_document ? null : h("span.muted", ` · ${x.provision.instrument}`)), "provisions")] : null,
      r.referred_to_by.length ? [h("h4", "Provisions that refer to it"), more(r.referred_to_by, (x) => h("li", prov(x.provision), x.same_document ? null : h("span.muted", ` · ${x.provision.instrument}`)), "provisions")] : null,
      r.refers_to.length + r.referred_to_by.length ? null : h("p", "No printed reference to or from this provision was found in the held Acts and Rules."),
      relBox),

    card("prov-judgments", `Judgments that cite it${r.judgments.length ? ` (${r.judgments.length})` : ""}`,
      r.judgments.length ? more(r.judgments, (j) => h("li", page(j), h("div.muted", [j.court, j.date ? fmtDate(j.date) : null, j.mentions > 1 ? `${j.mentions} mentions` : null].filter(Boolean).join(" · ")),
        j.quote ? h("blockquote", j.quote) : null, ...(j.page_notices || []).map((x) => h("p.prov-flag", { role: "note" }, x))), "judgments") : h("p", "No citing judgment has been recorded for this provision."),
      h("p.muted", r.judgments_note, " ", to("/r?q=" + encodeURIComponent(`${p.label.toLowerCase()} ${r.title}`), "Search all judgments for it"))),
    notHeldCard,
    h("p.manual-steps", step(r.previous, "Previous"), step(r.next, "Next")));
  for (const n of r.not_held) notHeld(n.name, n.why);

  // old and new codes: shown only where a held comparison table lists this section
  api(`/api/documents/${encodeURIComponent(r.doc_id)}/relations?section=${encodeURIComponent(p.number)}`).then((x) => {
    if (relBox.isConnected && x.correspondence?.length) renderRelations(relBox, x, { nav, showNotices: false, onOpen: (d, pg) => nav.go(`/d/${encodeURIComponent(d)}?p=${pg}`) });
  }).catch(() => {});

  if (manualOn && r.regulations) {
    const href = (id) => `/manual?u=${encodeURIComponent(id)}`;
    api("/api/manual/regulations?para=" + encodeURIComponent(p.number)).then((m) => {
      if (manualBox.isConnected && m.cited_by.length) add(manualBox, card("prov-manual", "Manual of Military Law", h("p.muted", m.notice),
        h("h4", "The Manual cites this paragraph in"), more(m.cited_by, (c) => h("li", to(href(c.id), c.label), c.heading ? ` ${c.heading}` : ""), "places")));
    }).catch((e) => { if (manualBox.isConnected && e?.status !== 403) add(manualBox, card("prov-manual", "Manual of Military Law", h("p", { role: "alert" }, "The Manual’s references could not be loaded. Try again."))); });
  }
  const key = { "act-army-1950": "s.", "rules-army-rules-1954": "r." }[r.doc_id];
  if (!manualOn || !key) return;
  let m;
  try { m = await api("/api/manual/unit?id=" + encodeURIComponent(key + p.number)); }
  catch (e) { if (manualBox.isConnected && e?.status !== 404) add(manualBox, card("prov-manual", "Manual of Military Law", h("p", { role: "alert" }, "The Manual’s notes could not be loaded. Try again."))); return; }
  if (!manualBox.isConnected) return;
  const cut = (t) => t.replace(/\r/g, "").split(/\n\s*\n/).map((x) => x.replace(/\s*\n\s*/g, " ").trim()).filter(Boolean).map((x) => h("p", x));
  const manual = (id) => `/manual?u=${encodeURIComponent(id)}`;
  add(manualBox, card("prov-manual", "Manual of Military Law",
    h("p.muted", m.edition, " ", m.notice),
    ...m.removed.map((c) => h("p.prov-flag", { role: "note" }, h("strong", `The notes mention ${c.subject}. `), c.text)),
    ...m.replaced_codes.map((c) => h("p.prov-flag", { role: "note" }, h("strong", `The notes refer to ${c.title}. `), c.text)),
    m.notes.trim() ? h("details", h("summary", "Read the Manual’s notes on this provision"), h("div.manual-text", ...cut(m.notes))) : h("p", "The Manual has no notes on this provision in the text held here."),
    m.text.trim() ? h("details", h("summary", "The provision as the Manual printed it (older wording)"), h("div.manual-text", ...cut(m.text))) : null,
    m.points_to.length ? [h("h4", "The notes also point to"), more(m.points_to, (x) => h("li", x.view ? to(x.view, x.label) : x.label, x.heading ? ` ${x.heading}` : "", x.status === "omitted" ? [" ", h("span.chip.chip-warning", "Omitted")] : null), "provisions")] : null,
    m.regulations.length ? [h("h4", "Regulations for the Army: paragraphs the notes cite"), more(m.regulations, (x) => h("li", x.view ? to(x.view, `Paragraph ${x.number}`) : `Paragraph ${x.number}`,
      x.view ? (x.heading ? ` ${x.heading}` : "") : h("span.muted", " No text in the copy held here: check the original.")), "paragraphs")] : null,
    m.cited_by?.length ? [h("h4", "Explained in the Manual"), more(m.cited_by, (c) => h("li", to(manual(c.id), c.label), c.heading ? ` ${c.heading}` : ""), "paragraphs")] : null,
    h("p", to(manual(m.id), "Open in the Manual"))));
  const regs = m.regulations_paras || [];
  for (const n of m.not_held) notHeld(n, regs.length ? `The Manual’s notes cite paragraph${regs.length > 1 || /[,\-&]|and|to/.test(regs[0]) ? "s" : ""} ${regs.join("; ")}.` : "Named in the Manual’s notes.");
}
