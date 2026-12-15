"""C6-01 v1 r3: ledger-form conversion (review F-01, reviewer A A1/A2). PROPOSAL ONLY.

Converts the 32 r3 rows with the repository's own conversion, AUTH-LEDGER/tranches/tools/build_tranche1.py to_entry()
(imported, not modified), and writes:

1. C6_V1_R3_LEDGER_FORM_PROPOSED_2026-12-09.csv: exactly the 25 ledger columns (AUTH-LEDGER/schema/ledger_entry.schema.json),
   ids AL-v0001-001..032 in r3 row order, entry_version 0001, rule_version 1, owner_decision EMPTY (as the tranche-1 builder
   leaves it), reviewer and decision record columns empty. The court T: references point at AUTH-LEDGER/evidence/copy_facts.csv.
2. C6_V1_R3_LEDGER_FORM_NOTES_2026-12-09.csv: per entry, the carrier and its basis, the class dependency on the open owner
   decisions (P-D2, P-D3), the entry_digest with owner_decision empty and with APPROVED (the value a decided entry would
   carry), the alternative-class digests where P-D2 or P-D3 applies, and the result of the entry-level ledger checks
   (schema_check, _association, _evidence_checks, rules_v1.copy_status) called directly.

This is NOT a ledger version: nothing is written under AUTH-LEDGER (no ledger/v0001.csv, manifest line, D-/R- record or BIND
line). The digests cover entry_id, so they hold only for this numbering. The V3-C4 recheck/check files are cited in
identity_refs but the ledger tool does not resolve them (strength.py): D6 is therefore discharged by documentary record only;
registering them as identity inputs is a separate tools proposal (C6_V1_R3_TOOLS_CHANGE_PROPOSAL_2026-12-09.md).

Windows: AUTH-LEDGER common.read_regular_bytes fails closed without os.O_NOFOLLOW/os.O_NONBLOCK. With --windows-read-shim
this process (only) sets O_NOFOLLOW=O_BINARY and O_NONBLOCK=0 so the tools can read; the symlink-refusal guard is then NOT
exercised, and the run says so. Without the flag the tool stops on such a platform. Run with -I -B (no bytecode is written).
`--check` rebuilds and compares with the committed outputs."""
import argparse, csv, io, os, sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
V3C4 = HERE.parent
AW = V3C4.parent
R3 = V3C4 / "C6_V1_ADDENDUM_R3_DRAFT_2026-12-09.csv"
OUT = V3C4 / "C6_V1_R3_LEDGER_FORM_PROPOSED_2026-12-09.csv"
NOTES = V3C4 / "C6_V1_R3_LEDGER_FORM_NOTES_2026-12-09.csv"
VERSION = 1
PD3 = {"ed7cf31f", "eb442080", "3b753548"}            # JUDIS database prints
PD2 = {"138c1da0", "7c12a7ec"}                        # born-digital files kept primary provisionally
ALT = {"PRIMARY_OFFICIAL_COURT_COPY": "NON_PRIMARY_OFFICIAL_COURT_RENDITION",
       "PRIMARY_GAZETTE_ARCHIVAL_FACSIMILE": "NON_PRIMARY_OFFICIAL_PUBLICATION_COPY"}
NOTE_COLS = ["entry_id", "sha8", "r3_row_entry_id", "copy_id", "proposed_class", "carrier", "carrier_basis",
             "class_depends_on", "entry_digest_owner_empty", "entry_digest_APPROVED", "alt_class",
             "alt_entry_digest_owner_empty", "alt_entry_digest_APPROVED", "schema_check", "association", "evidence_checks",
             "first_class_kind", "copy_status", "alt_evidence_checks", "identity_refs_resolved_by_ledger_tool",
             "identity_refs_not_resolved_by_ledger_tool"]


def load_tools(shim):
    if not (hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_NONBLOCK")):
        if not shim:
            raise SystemExit("this platform lacks O_NOFOLLOW/O_NONBLOCK; rerun with --windows-read-shim (see docstring)")
        os.O_NOFOLLOW = os.O_BINARY
        os.O_NONBLOCK = 0
        print("NOTE: process-local read shim active; the AUTH-LEDGER symlink-refusal guard is not exercised in this run")
    sys.path.insert(0, str(AW / "AUTH-LEDGER/tools"))
    sys.path.insert(0, str(AW / "AUTH-LEDGER/tranches/tools"))
    import ledger, strength, pins, reader, rules_v1, build_tranche1, common  # noqa: E401
    pins.EVIDENCE_INPUTS = [x.replace("\\", "/") for x in pins.EVIDENCE_INPUTS]
    return ledger, strength, reader, rules_v1, build_tranche1, common


def csv_text(rows, cols):
    b = io.StringIO()
    w = csv.DictWriter(b, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return b.getvalue()


def carrier_basis(cp_row, s8):
    c = cp_row["copy_carrier_provenance"]
    b = (f"SOURCE-LIBRARY-C5/registers/source_copy_register.csv {cp_row['copy_id']} copy_carrier_provenance, copied verbatim "
         "(ledger.py requires the entry carrier to equal the Cycle 5 copy carrier exactly)")
    if c.startswith("ISSUING_AUTHORITY"):
        b += "; the register itself says 'as reported; retrieval record not documented'"
    if c == "UNKNOWN":
        b += "; carrier unknown, admissible only for a NON_PRIMARY class"
    if c == "GOVERNMENT_HOSTED_COPY":
        b += "; India Code host per the first-class record"
    if s8 in ("138c1da0", "2bdab5b7"):
        b += ("; caution: the archive.org uploader field names a commercial legal publisher's account (review D2) and the file is "
              "born-digital, so 'facsimile' is the register's label, not a finding")
    if s8 == "7c12a7ec":
        b += "; caution: born-digital file; uploader not recorded"
    return b


def attempt(fn, LedgerError):
    try:
        return "PASS", fn()
    except LedgerError as ex:
        return "REJECT: " + str(ex)[:300], None
    except Exception as ex:  # noqa: BLE001
        return "ERROR " + type(ex).__name__ + ": " + str(ex)[:200], None


def build(shim):
    L, strength, reader, rules_v1, T1, common = load_tools(shim)
    rc = common.read_csv
    rows = rc(str(R3))
    cp = {r["sha256"]: r for r in rc(str(AW / "SOURCE-LIBRARY-C5/registers/source_copy_register.csv"))}
    master = {r["source_id"]: r for r in rc(str(AW / "SOURCE-LIBRARY-C5/registers/source_master_register.csv"))}
    baseline = {r["sha256"]: r for r in rc(str(AW / "CALIBRATION-02/registers/source_authentication_register.csv"))}
    facts = {r["sha256"]: r for r in rc(str(AW / "AUTH-LEDGER/evidence/copy_facts.csv"))}
    held = reader._held_index()
    ctx = L.Context(held, baseline, cp, master)
    entries, notes = [], []
    for n, d in enumerate(rows, 1):
        s8 = d["sha256"][:8]
        e = T1.to_entry(d, n, cp, VERSION)
        assert e["owner_decision"] == "" and e["rule_version"] == "1" and list(e) == L.COLS
        entries.append(e)
        ea = dict(e, owner_decision="APPROVED")
        sc, _ = attempt(lambda: L.schema_check(ea, L.COLS), common.LedgerError)
        asc, _ = attempt(lambda: L._association(ea, ctx), common.LedgerError)
        ev, kind = attempt(lambda: L._evidence_checks(ea, ctx, ea["proposed_class"]), common.LedgerError)

        def cs():
            return rules_v1.copy_status(e["sha256"], held.get(e["sha256"], []), L.register_row(ea, ctx, kind or "?"))[0]
        _, cst = attempt(cs, common.LedgerError)
        m = master[e["source_id"]]
        court = m["publication_type"] == "JUDICIAL"
        ok_refs, bad_refs = [], []
        for y in [y for y in e["identity_refs"].split("; ") if y]:
            st, _ = attempt(lambda: strength.identity_ok([y], e["sha256"], court, m["title"],
                                                         facts.get(e["sha256"], {}).get("p1_text_excerpt", "")), common.LedgerError)
            (ok_refs if st == "PASS" else bad_refs).append(y.split("#")[-1] if st == "PASS" else y.split("#")[-1] + " (" + st.split(":")[0] + ")")
        dep, alt = "", ""
        if s8 in PD3:
            dep, alt = "P-D3 (JUDIS renditions court-issued or court-system renditions)", ALT[e["proposed_class"]]
        elif s8 in PD2:
            dep, alt = "P-D2 (born-digital file with signed range kept primary provisionally)", ALT[e["proposed_class"]]
        ae = dict(e, proposed_class=alt) if alt else None
        aev = attempt(lambda: L._evidence_checks(dict(ae, owner_decision="APPROVED"), ctx, alt), common.LedgerError)[0] if ae else ""
        notes.append(dict(zip(NOTE_COLS, [
            e["entry_id"], s8, d["entry_id"], e["copy_id"], e["proposed_class"], e["carrier"], carrier_basis(cp[e["sha256"]], s8),
            dep, L.entry_digest(e), L.entry_digest(ea), alt,
            L.entry_digest(ae) if ae else "", L.entry_digest(dict(ae, owner_decision="APPROVED")) if ae else "",
            sc, asc, ev, kind or "", cst or "", aev, "; ".join(ok_refs), "; ".join(bad_refs)])))
    return entries, notes, L


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--windows-read-shim", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    entries, notes, L = build(a.windows_read_shim)
    et, nt = csv_text(entries, L.COLS), csv_text(notes, NOTE_COLS)
    if a.check:
        ok = OUT.read_text(encoding="utf-8") == et and NOTES.read_text(encoding="utf-8") == nt
    else:
        OUT.write_text(et, encoding="utf-8", newline="")
        NOTES.write_text(nt, encoding="utf-8", newline="")
        ok = True
    bad = [x["entry_id"] for x in notes if not (x["schema_check"] == x["association"] == x["evidence_checks"] == "PASS")]
    print("entries", len(entries), "entry-level checks failing:", bad or "none", "OK" if ok else "MISMATCH")
    for x in notes:
        print(x["entry_id"], x["sha8"], x["entry_digest_owner_empty"], x["entry_digest_APPROVED"], x["copy_status"], x["alt_class"])
    return 0 if ok and not bad else 1


if __name__ == "__main__":
    sys.exit(main())
