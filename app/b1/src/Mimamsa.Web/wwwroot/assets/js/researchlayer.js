// V3 integration item 7: the research layer page (/research-layer). Shown only when the session carries the
// research_layer capability (server switch Mimamsa:Research:Surface:Enabled, OFF by default). Read-only for Admin and
// User alike. Every value is a research lead or a locator: research states carry their qualifiers and are never shown
// as legal validation; the C2 treatment feed is shown as HELD (no items); manual renditions are listed by locator only
// (the app has no manual text). All text is inserted as text nodes.
import { api } from "./api.js";
import { h, append, clear, chip } from "./ui.js";
const add = (el, ...k) => append(el, k);

let live = null;   // re-render of the page on screen (after a withdrawal or reinstatement)
export const researchLayerShown = () => !!document.querySelector("section.research-layer");
export function refreshResearchLayer() { if (researchLayerShown() && live) live(); }

const tag = (code) => h("code", code);

export async function researchLayerPage(main, nav, docId) {
  clear(main);
  const root = h("section.research-layer.page", { "aria-label": "Research layer" });
  add(main, root);
  const head = h("header.home-head");
  const evidence = h("section#rl-evidence", { "aria-labelledby": "rl-evidence-title" });
  const treatments = h("section#rl-treatments", { "aria-labelledby": "rl-treatments-title" });
  const miml = h("section#rl-miml", { "aria-labelledby": "rl-miml-title" });
  add(root, h("div.page-inner", head, evidence, treatments, miml));
  let gen = 0;

  async function render() {
    const my = ++gen;
    let st;
    try { st = await api("/api/research/status"); }
    catch { if (my !== gen) return; clear(head); add(head, h("h2", "Research layer"), h("p.notice", { role: "alert" }, "The research layer is not available in this installation.")); return; }
    if (my !== gen) return;
    clear(head);
    add(head, h("h2", "Research layer ", chip("candidate", "Research lead", st.authority)),
      h("p.home-summary#rl-notice", st.notice),
      h("p.muted", `${st.authority_label} · `, tag(st.authority), ` · AUTH-LEDGER v${st.auth_ledger_version}`));

    // ---- C2 research evidence states
    clear(evidence);
    add(evidence, h("h3#rl-evidence-title", "Research evidence states of provisions"));
    const ev = st.evidence_states;
    if (ev.state !== "LOADED") add(evidence, h("p.notice", "Research evidence states are not loaded in this installation."));
    else {
      add(evidence, h("p.muted", "Research file ", tag(ev.schema_version), " · ", tag(ev.rules_version), " · sha256 ", tag(ev.file_sha256.slice(0, 12))));
      if (!ev.instruments.length) add(evidence, h("p.notice", "No published document in this installation has research evidence states."));
      else add(evidence, h("table.data.rl-table#rl-instruments", h("thead", h("tr", h("th", "Document"), h("th", "Provisions"), h("th", "Binding to the served copy"))),
        h("tbody", ev.instruments.map((i) => h("tr", { dataset: { doc: i.doc_id } },
          h("td", h("a", { href: `/research-layer/${encodeURIComponent(i.doc_id)}`, onclick: (e) => { e.preventDefault(); nav.go(`/research-layer/${encodeURIComponent(i.doc_id)}`); } }, i.title || i.doc_id), " ", tag(i.doc_id)),
          h("td", String(i.provisions)), h("td", i.binding_text || "—"))))));
      const detail = h("div#rl-provisions");
      add(evidence, detail);
      if (docId) {
        let d;
        try { d = await api(`/api/research/evidence/${encodeURIComponent(docId)}`); }
        catch { if (my !== gen) return; add(detail, h("p.notice", { role: "alert" }, "This document is not available in this installation.")); d = null; }
        if (my !== gen) return;
        if (d) {
          add(detail, h("h4", `${d.title || d.doc_id}: provisions`),
            h("p.muted", `${d.authority_label}. Each row is a research lead with its qualifications; none states that a provision is current, binding or verified.`));
          add(detail, h("table.data.rl-table#rl-provision-table",
            h("thead", h("tr", h("th", "Provision"), h("th", "Research state"), h("th", "Application state"), h("th", "Qualifications"), h("th", "Binding"))),
            h("tbody", d.provisions.map((p) => h("tr", { dataset: { provision: p.provision, binding: p.binding } },
              h("td", p.label),
              h("td", p.research ? [p.research.display_label, " ", tag(p.research.display_state)] : h("span.muted", "Not shown")),
              h("td", chip(p.mapped_state === "CANDIDATE" ? "candidate" : "gated", p.mapped_state_text, p.authority)),
              h("td", p.research ? h("ul.rl-quals", p.research.qualifiers.map((q) => h("li", { dataset: { code: q.code } }, q.text))) : h("span.muted", "—")),
              h("td", p.binding_text))))));
        }
      }
    }

    // ---- C2 treatment feed: HELD (no items, ever, from this page)
    clear(treatments);
    add(treatments, h("h3#rl-treatments-title", "Research treatment feed ", chip("gated", "Held")),
      h("p#rl-treatments-notice", st.treatments.notice), h("p.muted", tag(st.treatments.reason)));

    // ---- MIML locators
    clear(miml);
    add(miml, h("h3#rl-miml-title", "Manual of Military Law: locators only"));
    if (st.miml.state !== "LOADED") { add(miml, h("p.notice", "Manual locators are not loaded in this installation.")); return; }
    let m;
    try { m = await api("/api/research/miml/locators"); }
    catch { if (my !== gen) return; add(miml, h("p.notice", "Manual locators are not available.")); return; }
    if (my !== gen) return;
    add(miml, h("p#rl-miml-notice", m.notice), h("p.muted", `${m.authority_label} · `, tag(m.authority)),
      h("table.data.rl-table#rl-miml-table",
        h("thead", h("tr", h("th", "Rendition"), h("th", "Work"), h("th", "Format"), h("th", "Pages"), h("th", "Lines"), h("th", "Publication"), h("th", "Text in this application"))),
        h("tbody", m.locators.map((l) => h("tr", { dataset: { rendition: l.rendition_id } },
          h("td", tag(l.rendition_id)), h("td", tag(l.work_id)), h("td", l.format), h("td", l.pages ?? "—"), h("td", l.lines ?? "—"),
          h("td", tag(l.publication_mode)), h("td", l.text_available ? "Available" : ["Not available ", tag(l.text_reason)]))))));
  }
  live = render;
  await render();
}
