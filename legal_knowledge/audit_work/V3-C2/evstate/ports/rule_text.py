"""PORT of V3-FABLE/M_manual/knowledge_lib/rule_text.py at 9eb55bd5, logic unchanged (parity-tested).


The held document is an ANNOTATED edition: after many rules it prints NOTES, after some an ORDER, and before some a
heading for the next group of rules. None of that is rule text. This module cuts each rule at its own start and at the
first of: a NOTE/NOTES marker, an ORDER marker, the next rule. It then splits the rule into sub-rules "(1)", "(2)" ...
and clauses.

Addressing:  r.27  r.27(3)  r.27(3)(i)  r.22(1)
A quote is verified only against the text of the unit it names. Nothing outside that unit, and no editorial note, can
satisfy the check.

The held text is irregular (a rule number is missing in places; some sub-rules are printed as "2." not "(2)"). The
scan therefore fails closed: a rule it cannot locate, or cannot tell from a numbered note, is reported and callers must
refuse quotes from it. No model is called. A located boundary is not a finding about the rule's current legal text.
"""
from __future__ import annotations

import re

PAGE = re.compile(r"\[\[page \d+\]\]")
NUM = re.compile(r"\n[ \t]*(\d{1,3}(?:-?[A-Z])?)[ \t]*\.(?:[ \t]*\n|[ \t]+(?=[A-Z]))")
NOTES = re.compile(r"\n[ \t]*(NOTES?|ORDER)[ \t]*\n")
SUB = re.compile(r"\n[ \t]*\((\d{1,2}[A-Z]?)\)\.?[ \t]*\n")
CLAUSE = re.compile(r"\n[ \t]*\(([ivxl]{1,5}|[a-z]{1,2})\)[ \t]*\n")
BARE = re.compile(r"\n[ \t]*(\d{1,2})\.[ \t]*\n")
NOTE_START = re.compile(r"(See|For|Under|This|These|If|In|As|When|Where|Sub|Clause|It|An?)\b")
HEADING = re.compile(r"[ \t]*([A-Z“](?:etc\.|[^.\n]){2,110}(?:\n[^.\n]{1,60})?)(?:\.(?:\s{2,}|\s*\n)|\s*\n\s*\n(?=[ \t]*\())")
OMITTED = re.compile(r"[ \t]*(Omitted|\[?Omitted|Deleted)\b[^\n]*\n")
MAX_GAP = 6
ws = lambda s: re.sub(r"\s+", " ", s).strip()


def _num(k: str) -> tuple[int, str]:
    m = re.match(r"(\d+)([A-Z]?)$", k)
    return int(m.group(1)), m.group(2)


def _after(cur: str | None, k: str) -> int:
    """How far k lies after rule cur in rule order: 1 = immediate successor; 0 or less = not after."""
    if cur is None:
        return _num(k)[0]
    (a, sa), (b, sb) = _num(cur), _num(k)
    if b == a:
        return 1 if sb > sa else 0
    return b - a


def _heading_like(after: str) -> bool:
    """A rule heading: a short capitalised phrase ending in a full stop, then a break or the rule's first sentence."""
    if OMITTED.match(after):
        return True
    m = HEADING.match(after)
    if not m:
        return False
    h = m.group(1)
    return not NOTE_START.match(h) and not re.search(r"\bAA\b|\bARs?\b|, (if|it|he|the) ", h)


def _trim_tail(body: str) -> str:
    """Drop trailing lines that are group headings printed before the next rule (short, no terminal punctuation)."""
    lines = body.rstrip().split("\n")
    while lines:
        last = lines[-1].strip()
        if last == "":
            lines.pop()
            continue
        prev = next((l.strip() for l in reversed(lines[:-1]) if l.strip()), "")
        short_title = len(last) < 70 and not re.search(r"[.;:,)\]]$|—$", last)
        if short_title and (not prev or re.search(r"[.;:]\]?$", prev)):
            lines.pop()
        else:
            break
    return "\n".join(lines)


class Rules:
    def __init__(self, raw: str):
        t = PAGE.sub("", raw)
        self.t = t
        marks = [(m.start(), "N", m.group(1).replace("-", ""), m.end()) for m in NUM.finditer(t)] + [(m.start(), "X", m.group(1), m.end()) for m in NOTES.finditer(t)]
        marks.sort()
        cur, in_notes, note_expect = None, False, 1
        starts: list[dict] = []
        self.not_located: list[str] = []
        for pos, typ, val, end in marks:
            if typ == "X":
                if cur is not None:
                    in_notes, note_expect = True, 1
                    starts[-1].setdefault("cut", pos)
                continue
            gap = _after(cur, val)
            could_note = in_notes and val == str(note_expect)
            could_rule = 1 <= gap <= MAX_GAP and _heading_like(t[end:end + 260])
            if could_note and not could_rule:
                note_expect += 1
                continue
            if not could_rule:
                continue
            if cur is not None and gap > 1 and _num(val)[1] == "":
                self.not_located += [str(n) for n in range(_num(cur)[0] + 1, _num(val)[0])]
            starts.append({"rule": val, "start": pos, "body_start": end, "ambiguous": could_note})
            cur, in_notes = val, False
        self.rules: dict[str, dict] = {}
        for i, s in enumerate(starts):
            nxt = starts[i + 1]["start"] if i + 1 < len(starts) else len(t)
            cut = min(s.get("cut", nxt), nxt)
            seg = t[s["body_start"]:cut]
            om = OMITTED.match(seg)
            m = None if om else HEADING.match(seg)
            heading, body = (om.group(0), "") if om else (m.group(1), seg[m.end():]) if m else ("", seg)
            body = _trim_tail(body) if cut == nxt else body.rstrip()
            self.rules[s["rule"]] = {"rule": s["rule"], "heading": ws(heading), "body": body, "ambiguous": s["ambiguous"],
                                     "has_editorial_tail": cut < nxt, "editorial_tail": t[cut:nxt].strip(), "omitted": bool(re.match(r"\s*Omitted", heading)),
                                     # a rule that absorbed an unlocated neighbour cannot be trusted either
                                     "swallowed_next": False}
        for n in self.not_located:
            prev = max((k for k in self.rules if _num(k)[0] < int(n)), key=lambda k: _num(k), default=None)
            if prev:
                self.rules[prev]["swallowed_next"] = True

    # ---- addressing ------------------------------------------------------------------------------------------
    @staticmethod
    def parse_ref(ref: str) -> tuple[str, list[str]]:
        m = re.match(r"r\.(\d{1,3}[A-Z]?)((?:\([0-9A-Za-z]+\))*)$", ref)
        if not m:
            raise ValueError(f"bad rule reference: {ref!r}")
        return m.group(1), re.findall(r"\(([0-9A-Za-z]+)\)", m.group(2))

    @staticmethod
    def _split(body: str, pat: re.Pattern) -> dict[str, str]:
        body = "\n" + body
        ms = list(pat.finditer(body))
        out: dict[str, str] = {}
        for i, m in enumerate(ms):
            k = m.group(1)
            if k in out:       # a repeated label belongs to a deeper level; it stays inside the earlier unit
                continue
            j = next((x.start() for x in ms[i + 1:] if x.group(1) not in out and x.group(1) != k), len(body))
            out[k] = body[m.end():j]
        return out

    @staticmethod
    def split_sub_rules(body: str) -> dict[str, str]:
        """Sub-rules of a rule. The held text prints a few sub-rules as "6." instead of "(6)"; such a bare number is
        accepted only where it continues the sequence already begun in brackets (… (5), then "6.")."""
        body = "\n" + body
        marks = [(m.start(), m.end(), m.group(1), True) for m in SUB.finditer(body)]
        marks += [(m.start(), m.end(), m.group(1), False) for m in BARE.finditer(body)]
        marks.sort()
        kept, last = [], None
        for s, e, k, bracketed in marks:
            n = _num(k)
            if last is None:
                ok = bracketed and k in ("1", "2")
            else:
                ok = (n[0] == last[0] + 1 and n[1] == "") or (n[0] == last[0] and n[1] > last[1] and bracketed)
            if ok:
                kept.append((s, e, k)); last = n
        out = {}
        # some rules print no "(1)": the text runs straight on and the first marker is "(2)". The opening text is sub-rule (1).
        if kept and kept[0][2] == "2" and body[:kept[0][0]].strip():
            out["1"] = body[:kept[0][0]]
        elif kept and kept[0][2] != "1":
            return {}
        out.update({k: body[e:(kept[i + 1][0] if i + 1 < len(kept) else len(body))] for i, (s, e, k) in enumerate(kept)})
        return out

    def unit(self, ref: str) -> dict:
        """Text of exactly the addressed unit. Raises KeyError if it does not exist."""
        rule, path = self.parse_ref(ref)
        if rule not in self.rules:
            raise KeyError(f"{ref}: rule not located in held text")
        r = self.rules[rule]
        text = r["body"]
        for depth, label in enumerate(path):
            parts = self.split_sub_rules(text) if depth == 0 else self._split(text, CLAUSE)
            if label not in parts:
                raise KeyError(f"{ref}: no unit ({label}) at depth {depth + 1}; found {sorted(parts)}")
            text = parts[label]
        return {"ref": ref, "heading": r["heading"], "text": ws(text), "ambiguous": r["ambiguous"], "omitted": r["omitted"],
                "swallowed_next": r["swallowed_next"]}

    def sub_rules(self, rule: str) -> list[str]:
        return list(self.split_sub_rules(self.rules[rule]["body"]))

    def contains(self, ref: str, quote: str) -> tuple[bool, str]:
        """(ok, reason). Fails closed on ambiguity, omission, a missing unit, an empty quote."""
        if not ws(quote):
            return False, "EMPTY_QUOTE"
        try:
            u = self.unit(ref)
        except (KeyError, ValueError) as e:
            return False, f"UNIT_NOT_FOUND: {e}"
        if u["ambiguous"]:
            return False, "RULE_BOUNDARY_AMBIGUOUS"
        if u["swallowed_next"]:
            return False, "RULE_BOUNDARY_UNRELIABLE_NEXT_RULE_NOT_LOCATED"
        if u["omitted"]:
            return False, "RULE_OMITTED"
        return (True, "OK") if ws(quote) in u["text"] else (False, "QUOTE_NOT_IN_UNIT")
