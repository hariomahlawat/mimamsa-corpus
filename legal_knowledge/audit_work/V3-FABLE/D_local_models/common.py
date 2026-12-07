"""Shared pieces for the offline model experiments: tokeniser, lexical ranker, glossary expansion (the deterministic fallback), question sets.
Same tokeniser and ranker as M_manual/retrieval/experiments2.py so numbers are comparable. Standard library only."""
import collections, json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
RET = os.path.join(HERE, "..", "M_manual", "retrieval")
STOP = set("a an the of to in on at by for and or is are was be been has have had it its this that these those with as from his her he she they them their what who whom which can must may do does did not no any such shall will would should if when where how there than then so but about into out up over after before under again also him i we you your our my me".split())
STAGES = ["ARREST_CUSTODY", "HEARING_SOE", "SUMMARY_PUNISHMENT", "COURT_OF_INQUIRY", "SCM", "ADMIN_DISCHARGE", "LIMITATION_JURISDICTION", "ABSENCE_DESERTION", "OTHER"]


def tok(s):
    out = []
    for w in re.findall(r"[a-z0-9]+", s.lower().replace("-", " ")):
        if w in STOP or len(w) < 2:
            continue
        for suf in ("ings", "ing", "ies", "ied", "ed", "es", "s"):
            if w.endswith(suf) and len(w) - len(suf) >= 4:
                w = w[: -len(suf)]
                break
        out.append(w)
    return out


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        self.ids = list(docs)
        self.tf = [collections.Counter(tok(docs[i])) for i in self.ids]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = (sum(self.len) / len(self.len)) or 1.0
        df = collections.Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(self.ids)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}
        self.k1, self.b = k1, b

    def rank(self, q):
        qt = tok(q)
        sc = []
        for i, t in enumerate(self.tf):
            s = 0.0
            for w in qt:
                f = t.get(w, 0)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            if s > 0:
                sc.append((s, self.ids[i]))
        sc.sort(key=lambda x: (-x[0], x[1]))
        return [k for _, k in sc]


def load(units_dir):
    U = json.load(open(os.path.join(units_dir, "provision_units.private.json"), encoding="utf-8"))
    J = lambda f: json.load(open(os.path.join(RET, f), encoding="utf-8"))
    S1 = [{"id": q["id"], "question": q["question"], "primary": [g for g in q["gold_author"] if g in U], "consequential": [], "stage": None} for q in J("dev_questions.json")["questions"]]
    S2 = [{"id": q["id"], "question": q["question"], "primary": [g for g in q["primary"] if g in U],
           "consequential": [c["provision"] for c in q["consequential"] if c["provision"] in U and c["provision"] not in q["primary"]], "stage": q.get("stage")}
          for q in J("dev_questions_set2.json")["questions"]]
    gloss = J("legal_glossary.json")["entries"]
    law = {k: (u["heading"] or "") + ". " + (u["statute_text_held"] if u["statute_text_held"] is not None else (u["manual_reproduced_text"] or "")) for k, u in U.items()}
    return U, S1, S2, gloss, law


def gloss_terms(gloss, q):
    qt = set(tok(q))
    out = []
    for key, terms in gloss.items():
        if set(tok(key)) <= qt:
            out += terms
    return out


def norm_ids(text, U):
    """Provision ids found in model output, in order, normalised to 's.N' / 'r.N'. Returns (valid ids, count of id-like strings not in the contents)."""
    out, bad = [], 0
    for m in re.finditer(r"\b(s|r|section|rule|sec|AA|AR)\.?\s*(?:s\.|r\.)?\s*(\d{1,3}[A-Z]?)\b", text, flags=re.I):
        pre = m.group(1).lower()
        k = ("r." if pre in ("r", "rule", "ar") else "s.") + m.group(2).upper()
        if k in U:
            if k not in out:
                out.append(k)
        else:
            bad += 1
    return out, bad
