"""PORT of V3-FABLE/M_manual/knowledge_lib/verify_candidates.py at 9eb55bd5, logic unchanged (parity-tested).
modality_rules.json is read from fixtures/fable_9eb55bd5 (byte-identical to the research file).

Deterministic evidence checks for manual-anchored knowledge candidates (format 2). Replaces the per-pilot checker.

A pass means the cited evidence is where the candidate says it is and the labels obey modality_rules.json.
A pass is NOT legal validation and says nothing about whether the statement is right, complete or current.

Checks per candidate
  S  shape: required fields, unique id, topic label present and short
  Q  every Act quote is an exact substring of the named section; every Rules quote is an exact substring of the EXACT
     rule / sub-rule / clause named (rule_text.py). Editorial notes and printed orders can never satisfy a Rules quote.
     A rule-level reference is refused where the quote lies inside a located sub-rule (UNIT_TOO_BROAD).
  O  a quote from an order printed with the Rules (src ORD) must lie in that rule's printed ORDER block
  J  every judgment quote starts on the stated line (tolerance one line) of the held text
  M  every manual anchor resolves to a private manual unit; a hash of the unit is recorded
  D  modality discipline, from modality_rules.json: modality allowed for the basis; the basis's evidence present and
     verified; MUST / MUST_NOT carried by a quote containing an obligation word; basis and verdict consistent
  V  verdict from the fixed vocabulary
  W  wording: no run of 9 or more consecutive words in statement or note equals manual text that is not also public law text
Not machine-checked, and reported as such: whether a judgment quote is the court's own reasoning; whether the statement
follows from the evidence; completeness; currency of the rule text.
"""
from __future__ import annotations

import argparse, collections, hashlib, json, os, re, sys

from .rule_text import Rules, NOTES, ws

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "fixtures", "fable_9eb55bd5")
sha = lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()
words = lambda s: re.findall(r"[a-z0-9]+", s.lower())


class Checker:
    def __init__(self, corpus: str, units: str | None, rules_file: str | None = None):
        self.corpus = corpus
        self.MR = json.load(open(rules_file or os.path.join(HERE, "modality_rules.json"), encoding="utf-8"))
        self.VERDICTS = set(self.MR["verdicts"]["confirmed"]) | set(self.MR["verdicts"]["not_confirmed"])
        raw = open(os.path.join(corpus, "text", "rules-army-rules-1954.txt"), encoding="utf-8", errors="replace").read()
        self.rules_sha = sha(raw)[:16]
        self.R = Rules(raw)
        self.U, self.P1 = {}, {}
        self.manual_grams: set[tuple] = set()
        if units:
            self.U = json.load(open(os.path.join(units, "provision_units.private.json"), encoding="utf-8"))
            self.P1 = {p["unit_id"]: p for p in json.load(open(os.path.join(units, "part1_paras.private.json"), encoding="utf-8"))}
            public: set[tuple] = set()
            sec_dir = os.path.join(corpus, "sections", "act-army-1950")
            held_sections = [json.load(open(os.path.join(sec_dir, fn), encoding="utf-8")).get("text") or "" for fn in sorted(os.listdir(sec_dir)) if fn.endswith(".json")]
            for src in [self.R.t] + held_sections + [u.get("statute_text_held") or "" for u in self.U.values()]:
                w = words(src)
                public.update(tuple(w[i:i + 9]) for i in range(len(w) - 8))
            for src in [p["text"] for p in self.P1.values()] + [u.get("manual_notes") or "" for u in self.U.values()]:
                w = words(src)
                self.manual_grams.update(tuple(w[i:i + 9]) for i in range(len(w) - 8))
            self.manual_grams -= public
        self._sec, self._jud = {}, {}

    # ---- evidence lookups --------------------------------------------------------------------------------
    def section(self, unit: str, src: str = "AA"):
        m = re.match(r"s\.(\d+[A-Z]?)$", unit)
        if not m:
            return None
        key = (src, unit)
        if key not in self._sec:
            f = os.path.join(self.corpus, "sections", self.MR["statute_sources"][src]["doc_id"], f"s{m.group(1)}.json")
            self._sec[key] = json.load(open(f, encoding="utf-8")) if os.path.exists(f) else None
        return self._sec[key]

    def check_quote(self, au: dict) -> tuple[bool, str]:
        src, unit, quote = au.get("src"), au.get("unit") or au.get("provision") or "", au.get("quote") or ""
        if not ws(quote):
            return False, "EMPTY_QUOTE"
        if src in self.MR["statute_sources"]:
            m = re.match(r"(s\.\d+[A-Z]?)((?:\([0-9A-Za-z]+\))*)$", unit)
            if not m:
                return False, "BAD_SECTION_REFERENCE"
            s = self.section(m.group(1), src)
            if s is None:
                return False, "SECTION_RECORD_MISSING"
            text, path = s["text"], re.findall(r"\(([0-9A-Za-z]+)\)", m.group(2))
            if path:
                # sub-sections are printed "(1) ..." at the start of a line; deeper levels are checked at sub-section level
                marks = [(x.start(), x.end(), x.group(1)) for x in re.finditer(r"(?m)^\((\d{1,2}[A-Z]?)\)[ \t]", text)]
                if marks:
                    parts = {k: text[e:(marks[i + 1][0] if i + 1 < len(marks) else len(text))] for i, (b, e, k) in enumerate(marks)}
                    if path[0] not in parts:
                        return False, f"SUB_SECTION_NOT_FOUND ({path[0]}); found {sorted(parts)}"
                    text = parts[path[0]]
                elif not re.fullmatch(r"[ivxl]+|[a-z]", path[0]):
                    return False, "SECTION_HAS_NO_NUMBERED_SUB_SECTIONS"
            return (True, "OK") if ws(quote) in ws(text) else (False, "QUOTE_NOT_IN_SECTION")
        if src == "AR":
            ok, why = self.R.contains(unit, quote)
            if not ok:
                return ok, why
            rule, path = self.R.parse_ref(unit)
            subs = self.R.split_sub_rules(self.R.rules[rule]["body"])
            if not path and any(ws(quote) in ws(t) for t in subs.values()):
                return False, "UNIT_TOO_BROAD: name the sub-rule"
            return True, "OK"
        if src == "ORD":
            try:
                rule, _ = self.R.parse_ref(unit)
            except ValueError as e:
                return False, str(e)
            tail = self.R.rules.get(rule, {}).get("editorial_tail", "")
            m = re.search(r"(?:^|\n)[ \t]*ORDER[ \t]*\n", tail)
            if not m:
                return False, "NO_ORDER_PRINTED_WITH_RULE"
            n = re.search(r"\n[ \t]*NOTES?[ \t]*\n", tail[m.end():])
            block = tail[m.end():m.end() + n.start()] if n else tail[m.end():]
            return (True, "OK") if ws(quote) in ws(block) else (False, "QUOTE_NOT_IN_PRINTED_ORDER")
        return False, f"UNKNOWN_SOURCE {src!r}"

    def check_judicial(self, ju: dict) -> tuple[bool, str]:
        doc, line, quote = ju.get("doc_id"), ju.get("line"), ws(ju.get("quote") or "")
        if not doc or not isinstance(line, int) or line < 1 or not quote:
            return False, "BAD_JUDICIAL_REFERENCE"
        if doc not in self._jud:
            f = os.path.join(self.corpus, "text", doc + ".txt")
            self._jud[doc] = open(f, encoding="utf-8", errors="replace").read().split("\n") if os.path.exists(f) else None
        L = self._jud[doc]
        if L is None:
            return False, "JUDGMENT_NOT_HELD"
        if line > len(L):
            return False, "LINE_BEYOND_END"
        head = " ".join(quote.split(" ")[:4])
        for start in (line - 1, line - 2, line):          # stated line, then one either side
            if 0 <= start < len(L):
                span = ws(" ".join(L[start:start + 12]))
                first = ws(" ".join(L[start:start + 2]))
                if quote in span and head in first:
                    return True, "OK" if start == line - 1 else "OK_LINE_OFF_BY_ONE"
        return False, "QUOTE_NOT_AT_LINE"

    def check_anchor(self, mu: str) -> tuple[bool, dict]:
        if mu in self.P1:
            p = self.P1[mu]
            return bool(p["text"]), {"unit": mu, "locator": "MML 1.doc " + str(p["line"]), "unit_sha256_16": sha(p["text"])[:16]}
        m = re.match(r"mml:(aa|ar):([sr])(\d+[A-Z]?):(n(\d+)|text)$", mu)
        u = self.U.get(f"{m.group(2)}.{m.group(3)}") if m else None
        if not u:
            return False, {"unit": mu, "state": "NOT_RESOLVED"}
        loc = {"unit": mu, "locator": f"MML 2.pdf PDF p.{u['pdf_page']}"}
        if m.group(4) == "text":
            return bool(u["manual_reproduced_text"]), {**loc, "unit_sha256_16": sha(u["manual_reproduced_text"] or "")[:16]}
        notes = u["manual_notes"] or ""
        has = re.search(r"(?m)^\s*" + m.group(5) + r"\s?\.\s", notes) is not None
        if not has and m.group(5) == "1" and notes.strip() and not re.search(r"(?m)^\s*\d+\s?\.\s", notes):
            has = True          # a single unnumbered note is addressed as n1
        return has, {**loc, "note_block_sha256_16": sha(u["manual_notes"] or "")[:16]}

    # ---- one candidate -----------------------------------------------------------------------------------
    def check(self, c: dict) -> dict:
        f: list[tuple] = []
        r = {"id": c.get("id"), "topic": c.get("topic"), "kind": c.get("kind"), "modality": c.get("modality"),
             "modality_basis": c.get("modality_basis"), "verdict": c.get("verdict"), "checks": {}}
        need = ["id", "kind", "topic", "statement", "modality", "modality_basis", "verdict"]
        miss = [k for k in need if not c.get(k)]
        if miss:
            f.append(("S", "MISSING_FIELDS", miss))
        if c.get("topic") and len(c["topic"]) > 80:
            f.append(("S", "TOPIC_TOO_LONG"))
        r["checks"]["S_shape"] = not miss

        qres = [(au, *self.check_quote(au)) for au in c.get("authority") or []]
        for au, ok, why in qres:
            if not ok:
                f.append(("Q", au.get("src"), au.get("unit") or au.get("provision"), why))
        r["checks"]["Q_quotes"] = f"{sum(ok for _, ok, _ in qres)}/{len(qres)}"
        r["authority_units"] = [f"{au.get('src')}:{au.get('unit')}" for au, ok, _ in qres if ok]

        jres = [(ju, *self.check_judicial(ju)) for ju in c.get("judicial") or []]
        for ju, ok, why in jres:
            if not ok:
                f.append(("J", ju.get("doc_id"), ju.get("line"), why))
        r["checks"]["J_judgment_quotes"] = f"{sum(ok for _, ok, _ in jres)}/{len(jres)}"
        r["checks"]["J_court_own_reasoning"] = "NOT_MACHINE_CHECKED" if jres else None

        mres = [self.check_anchor(mu) for mu in c.get("manual") or []] if (self.U or self.P1) else []
        for (ok, info), mu in zip(mres, c.get("manual") or []):
            if not ok:
                f.append(("M", mu))
        r["checks"]["M_manual_anchors"] = f"{sum(ok for ok, _ in mres)}/{len(mres)}"
        r["manual_locators"] = [info for ok, info in mres if ok]

        # D: modality discipline
        mod, basis, verdict = c.get("modality"), c.get("modality_basis"), c.get("verdict")
        B = self.MR["bases"].get(basis)
        d = []
        if B is None:
            d.append("UNKNOWN_BASIS")
        else:
            if B.get("available") is False:
                d.append("BASIS_NOT_AVAILABLE")
            if mod not in B["allowed_modalities"]:
                d.append(f"MODALITY_{mod}_NOT_ALLOWED_ON_{basis}")
            req = B["requires"]
            good = [au for au, ok, _ in qres if ok and (not req.get("authority_src") or au.get("src") in ([req["authority_src"]] if isinstance(req["authority_src"], str) else req["authority_src"]))]
            if len(good) < req.get("min_verified_quotes", 0):
                d.append("BASIS_EVIDENCE_MISSING")
            if any(not ok for _, ok, _ in qres) and req.get("min_verified_quotes", 0):
                d.append("BASIS_EVIDENCE_HAS_FAILED_QUOTE")
            if sum(ok for _, ok, _ in jres) < req.get("min_verified_judicial_quotes", 0):
                d.append("JUDICIAL_EVIDENCE_MISSING")
            if (self.U or self.P1) and sum(ok for ok, _ in mres) < req.get("min_manual_anchors", 0):
                d.append("MANUAL_ANCHOR_MISSING")
            if mod in ("MUST", "MUST_NOT"):
                ow = self.MR["obligation_words"]["MUST"]
                if not any(any(w in ws(au["quote"]).lower() for w in ow) for au in good):
                    d.append("NO_OBLIGATION_WORD_IN_QUOTES")
                if mod == "MUST_NOT" and not any(re.search(r"\b(not|no|nor|unless|without)\b", ws(au["quote"]).lower()) for au in good):
                    d.append("NO_PROHIBITION_WORD_IN_QUOTES")
            allowed_v = self.MR["basis_verdict_consistency"].get(basis)
            if allowed_v and verdict not in allowed_v:
                d.append(f"VERDICT_{verdict}_INCONSISTENT_WITH_BASIS_{basis}")
            if mod == "INTERPRETS" and basis in ("STATUTE", "RULE") and verdict not in self.MR["interprets_on_law_basis_needs_verdict"]:
                d.append("INTERPRETS_ON_LAW_BASIS_NEEDS_FOLLOWS_OR_DIFFERENCE_VERDICT")
        for x in d:
            f.append(("D", x))
        r["checks"]["D_modality_discipline"] = not d

        v = verdict in self.VERDICTS
        if not v:
            f.append(("V", verdict))
        r["checks"]["V_verdict_vocabulary"] = v

        leak = 0
        if self.manual_grams:
            for fld in ("statement", "note", "topic", "searched"):
                w = words(c.get(fld) or "")
                leak += sum(tuple(w[i:i + 9]) in self.manual_grams for i in range(len(w) - 8))
        if leak:
            f.append(("W", "MANUAL_WORDING_RUN_OF_9_WORDS", leak))
        r["checks"]["W_no_manual_wording"] = leak == 0 if self.manual_grams else "NOT_CHECKED_NO_PRIVATE_UNITS"

        # L: links are typed pointers to provisions; vocabulary and target form only (a link is a research pointer, never checked for legal truth)
        lt, srcs = set(self.MR.get("link_types", [])), set(self.MR["statute_sources"]) | {"AR"}
        badl = [l for l in c.get("links") or [] if not (isinstance(l, dict) and l.get("type") in lt and re.match(r"(%s):[sr]\.\d+[A-Z]?(\([0-9A-Za-z]+\))*$" % "|".join(sorted(srcs)), l.get("target") or ""))]
        for l in badl:
            f.append(("L", "BAD_LINK", json.dumps(l)[:80]))
        if c.get("links") is not None:
            r["checks"]["L_links"] = f"{len(c['links']) - len(badl)}/{len(c['links'])}"
            r["links"] = [l for l in c["links"] if l not in badl]

        r["failures"] = [list(x) for x in f]
        r["pass"] = not f
        r["statement_sha256_16"] = sha(c.get("statement") or "")[:16]
        return r

    def run(self, C: dict) -> dict:
        rows, seen = [], set()
        for c in C["candidates"]:
            r = self.check(c)
            if c.get("id") in seen:
                r["failures"].append(["S", "DUPLICATE_ID"]); r["pass"] = False
            seen.add(c.get("id"))
            rows.append(r)
        cnt = lambda k: dict(collections.Counter(r[k] for r in rows).most_common())
        return {"note": "Deterministic checks only. A pass means the cited evidence exists at the exact place stated and the labels obey modality_rules.json. It is not a finding of legal correctness, completeness or currency.",
                "modality_rules_version": self.MR["version"], "held_rules_document_sha256_16": self.rules_sha,
                "rules_not_located_in_held_text": self.R.not_located,
                "candidates": len(rows), "passed": sum(r["pass"] for r in rows),
                "failures": [[r["id"]] + x for r in rows for x in r["failures"]],
                "by_verdict": cnt("verdict"), "by_modality_basis": cnt("modality_basis"), "by_kind": cnt("kind"), "rows": rows}


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True); ap.add_argument("--units", help="private manual units folder; without it M and W are not checked")
    ap.add_argument("--candidates", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Checker(a.corpus, a.units).run(json.load(open(a.candidates, encoding="utf-8")))
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in ("candidates", "passed", "failures", "by_verdict", "by_modality_basis")}, indent=1, ensure_ascii=False))
    return 0 if out["passed"] == out["candidates"] else 1


if __name__ == "__main__":
    sys.exit(main())
