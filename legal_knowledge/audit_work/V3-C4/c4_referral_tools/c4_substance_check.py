"""Proof that the C4 disclosure remediation (f848806c, 0b6e58e5; 2026-12-09) removed only the recorded Manual-derived
wording and changed nothing else (owner condition 1 for the AUTH-LEDGER version-0 re-pin, PR #123).

For each file named in MIML_REMEDIATION_REPLACEMENTS_2026-12-09.csv it compares the pre-remediation blob (the parent of
f848806c) with the blob at --rev (default HEAD), from git objects only:

1. Every difference is a remediation token, "[MML locator ... span-sha256 <12>]" or "[cont.]". Splitting the later
   text at those tokens gives literal pieces, and the earlier text must be exactly those pieces with one gap per
   token, in order. So everything outside the replaced spans is byte-identical.
2. Each run (a locator and the "[cont.]" tokens that follow it) removed exactly the words the remediation tool hashed:
   the gap words, tokenised as c4_remediate.py does (lower case, [a-z0-9]+), hash to the locator's span sha256, and
   their count equals run_words in the replacement record. Every record row is matched once.
3. The structure is unchanged. A CSV keeps its rows and cells, and a changed cell is reported by column name. A JSON
   file keeps its key paths, and a changed string is reported by key path. Changed columns and keys are checked
   against a list of protected fields (status, verdict, classification, authority, effective dates, decisions and
   identifiers). A change in a protected field is a failure.

Output: JSON with counts, column names, key paths and hash prefixes only. The removed wording is never printed or
written. Exit code 0 means every check passed; 1 means a check failed.

    python -I -B legal_knowledge/audit_work/V3-C4/c4_referral_tools/c4_substance_check.py [--rev HEAD]
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import re
import subprocess
import sys

RECORD = "legal_knowledge/audit_work/V3-C4/MIML_REMEDIATION_REPLACEMENTS_2026-12-09.csv"
REMEDIATION = "f848806cef420604ab08be03e9fd32cb4d0ceab0"
WORD = re.compile(r"[a-z0-9]+")
TOKEN = re.compile(r"\[MML locator [^\]]*?span-sha256 ([0-9a-f]{12})\]|\[cont\.\]")
# a field whose name contains one of these is protected: its value must not change
PROTECTED = re.compile(r"status|verdict|classif|authority|effective|decision|outcome|finding_id|^id$|_id$|doc_id|"
                       r"severity|result|approv|valid|date|section|rule|provision|sha256", re.I)
# reviewed exemptions: free-text columns whose names only resemble a protected field
EXEMPT = {"mml_locators_manual_not_authority": "free-text Manual locator column; the name records that the Manual is not authority"}
# an identifier-only value (a paragraph, chapter or rule number): not wording, but a locator the remediation may have swept
IDENT = re.compile(r"\s*(?:[0-9]{1,4}[A-Za-z]?(?:\.[0-9]{1,3})*|[IVXLC]{1,7})\s*")


def blob(rev, path):
    r = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, check=True)
    return r.stdout.decode("utf-8")


def gaps(before, after):
    """The gap strings of `before` under the token split of `after`, with each token's span hash (None for [cont.])."""
    pieces, toks, last = [], [], 0
    for m in TOKEN.finditer(after):
        pieces.append(after[last:m.start()])
        toks.append(m.group(1))
        last = m.end()
    pieces.append(after[last:])
    pat = "(.+?)".join(re.escape(p) for p in pieces)
    m = re.fullmatch(pat, before, re.S)
    if m is None:
        return None, toks
    return list(m.groups()), toks


def csv_changes(before, after):
    b, a = list(csv.reader(io.StringIO(before))), list(csv.reader(io.StringIO(after)))
    if len(b) != len(a) or any(len(x) != len(y) for x, y in zip(b, a)):
        return None
    head = b[0]
    cols, idents = collections.Counter(), collections.Counter()
    for x, y in zip(b[1:], a[1:]):
        for i, (u, v) in enumerate(zip(x, y)):
            if u != v:
                name = head[i] if i < len(head) else f"#{i}"
                cols[name] += 1
                if IDENT.fullmatch(u):
                    idents[name] += 1
    if b[0] != a[0]:
        cols["<header>"] += 1
    return dict(cols), dict(idents)


def json_changes(before, after):
    out = collections.Counter()

    def walk(u, v, path):
        if type(u) is not type(v):
            out["<type>" + path] += 1
        elif isinstance(u, dict):
            if set(u) != set(v):
                out["<keys>" + path] += 1
            for k in u:
                if k in v:
                    walk(u[k], v[k], f"{path}.{k}")
        elif isinstance(u, list):
            if len(u) != len(v):
                out["<len>" + path] += 1
            for i, (x, y) in enumerate(zip(u, v)):
                walk(x, y, f"{path}[]")
        elif u != v:
            out[path] += 1

    walk(json.loads(before), json.loads(after), "$")
    return dict(out)


# The owner-approved P3 change (2026-12-10, 8fd5eb9d and 4f4e41f2) rewrote change_summary locators in the C13-A4
# provision-version records. It is the cause of the C13-A8 BUILD_INFO drift, so it is checked here as well.
P3_RECORDS = "legal_knowledge/audit_work/C13-A4-STATUTORY/records/PROVISION_VERSIONS_C13.jsonl"
P3_FIRST = "8fd5eb9d"
P3_ALLOWED = {"change_summary"}


def p3_check(rev):
    def load(r):
        return [json.loads(l) for l in blob(r, P3_RECORDS).splitlines() if l.strip()]
    b, a = load(P3_FIRST + "^"), load(rev)
    out = {"records_before": len(b), "records_after": len(a)}
    if len(b) != len(a) or [x["version_id"] for x in b] != [x["version_id"] for x in a]:
        out["pass"] = False
        out["failures"] = ["record set or order differs"]
        return out
    fields, changed = collections.Counter(), 0
    for x, y in zip(b, a):
        ch = [k for k in set(x) | set(y) if x.get(k) != y.get(k)]
        changed += bool(ch)
        fields.update(ch)
    out.update(records_changed=changed, changed_fields=dict(fields), pass_=set(fields) <= P3_ALLOWED)
    out["pass"] = out.pop("pass_")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rev", default="HEAD")
    rev = ap.parse_args().rev
    base = REMEDIATION + "^"
    rows = list(csv.DictReader(io.StringIO(blob(rev, RECORD))))
    by_path = collections.defaultdict(list)
    for r in rows:
        by_path[r["path"]].append(r)
    report, ok = {"base": subprocess.run(["git", "rev-parse", base], capture_output=True, text=True).stdout.strip(),
                  "rev": subprocess.run(["git", "rev-parse", rev], capture_output=True, text=True).stdout.strip(),
                  "record_rows": len(rows), "files": {}}, True
    for path, rs in sorted(by_path.items()):
        before, after = blob(base, path), blob(rev, path)
        g, toks = gaps(before, after)
        f = {"record_runs": len(rs), "tokens": len(toks)}
        fails = []
        if g is None:
            fails.append("text outside the remediation tokens differs")
        else:
            runs, cur = [], None
            for gap, h in zip(g, toks):
                if h is not None:
                    cur = [h, []]
                    runs.append(cur)
                elif cur is None:
                    fails.append("[cont.] without a preceding locator")
                    continue
                cur[1].extend(WORD.findall(gap.lower()))
            want = collections.Counter((r["replaced_span_sha256_12"], int(r["run_words"])) for r in rs)
            got = collections.Counter()
            for h, words in runs:
                if hashlib.sha256(" ".join(words).encode()).hexdigest()[:12] != h:
                    fails.append(f"run {h}: removed words do not hash to the locator's span sha256")
                got[(h, len(words))] += 1
            if got != want:
                fails.append(f"runs differ from the record (matched {sum((got & want).values())} of {len(rs)})")
            f["runs_verified"] = len(runs)
            f["words_removed"] = sum(len(w) for _, w in runs)
        if path.endswith(".csv"):
            r = csv_changes(before, after)
            if r is None:
                fails.append("CSV rows or cell counts differ")
            else:
                c, idents = r
                f["changed_columns"] = c
                if idents:
                    f["identifier_only_cells_replaced"] = idents   # reported, not a failure: see the evidence record
                bad = sorted(k for k in c if PROTECTED.search(k) and k not in EXEMPT)
                if bad:
                    fails.append(f"protected columns changed: {bad}")
        elif path.endswith(".json"):
            c = json_changes(before, after)
            f["changed_keys"] = c
            bad = sorted(k for k in c if k.startswith("<") or PROTECTED.search(k.rsplit(".", 1)[-1].rstrip("[]")))
            if bad:
                fails.append(f"protected or structural JSON changes: {bad}")
        else:
            f["line_count_equal"] = before.count("\n") == after.count("\n")
            if not f["line_count_equal"]:
                fails.append("line count differs")
        f["pass"] = not fails
        if fails:
            f["failures"] = fails
            ok = False
        report["files"][path] = f
    report["a4_p3_change_summary"] = p3 = p3_check(rev)
    ok = ok and p3["pass"]
    report["pass"] = ok
    print(json.dumps(report, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
