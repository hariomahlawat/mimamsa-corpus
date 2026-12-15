"""Increment 2. Two further tests on copies that increment 1 left NOT_ESTABLISHED. Read-only, single process.

Usage: python -I qualify2.py <cache_root> <increment1 QUALIFICATION_RECORDS.jsonl> <fetch_plan.json> <out_dir>

SC-1b  printed total with one unlabelled page: exactly one physical page prints no "Page i of N"; every other
       physical page i prints "Page i of N"; N equals the physical page count. The count is the document's own, so a
       missing page still shows as a mismatch; the single unlabelled page is accounted for by position.
SC-4   SIG-1 holds and the signing certificate names an issuing body (a High Court, the Government of India Press)
       as the signer's organisation: the copy is whole as that body signed it. A carrier statement in the contract's
       sense, limited by the fact that the certificate chain is not validated here.
SIG-1  signed-as-issued (NOT a completeness state by itself): an embedded CMS signature whose byte range spans the
       whole file, whose signed message digest equals the digest of those bytes, and whose signature over the signed
       attributes verifies with the certificate embedded in it. Establishes that the bytes are exactly what the
       named signer signed. The certificate chain, revocation and the signer's authority are NOT checked.
"""
import sys, re, json, hashlib, collections
from pathlib import Path
import fitz
from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, rsa, ec
sys.path.insert(0, str(Path(__file__).parent))
from lib import Cache
TOOL = "fable-qualify2/2"
PXN = re.compile(r"Page\s+(\d{1,4})\s+of\s+(\d{1,4})", re.I)
BR = re.compile(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]")
ISSUER_ORG = re.compile(r"(?i)\bhigh court\b|\bgov(ernmen)?t\.? of india press\b|\bsupreme court\b|armed forces tribunal")
OID_MD = bytes.fromhex("2a864886f70d010904")
HASH = {"2b0e03021a": ("sha1", hashes.SHA1), "608648016503040201": ("sha256", hashes.SHA256),
        "608648016503040202": ("sha384", hashes.SHA384), "608648016503040203": ("sha512", hashes.SHA512)}

def rule_sc1b(pt):
    n = len(pt)
    if n < 3: return False, {"reason": "fewer than three pages"}
    bad = [i for i, t in enumerate(pt, 1) if (i, n) not in [(int(a), int(b)) for a, b in PXN.findall(t)]]
    if len(bad) != 1: return False, {"reason": "not exactly one page without its own label", "pages_without_matching_label": len(bad)}
    if PXN.search(pt[bad[0] - 1]): return False, {"reason": "the odd page prints a different label", "page": bad[0]}
    return True, {"pages": n, "declared_total": n, "unlabelled_page": bad[0]}

def tlv(b, o):
    """One BER/DER element at offset o: (tag, header_len, content_len, trailer_len). Indefinite lengths (BER) are
    resolved by walking the children to the end-of-contents octets; trailer_len is then 2."""
    tag = b[o]; l = b[o + 1]
    if l < 0x80: return tag, 2, l, 0
    k = l & 0x7F
    if k > 4: raise ValueError("oversized length")
    if k: return tag, 2 + k, int.from_bytes(b[o + 2:o + 2 + k], "big"), 0
    p = o + 2
    while b[p:p + 2] != b"\x00\x00":
        t, hh, ll, tr = tlv(b, p); p += hh + ll + tr
        if p > len(b): raise ValueError("indefinite length overruns")
    return tag, 2, p - (o + 2), 2
def kids(b, o):
    tag, h, l, _ = tlv(b, o); out = []; p = o + h; end = p + l
    while p < end:
        t, hh, ll, tr = tlv(b, p); out.append((t, p, hh, ll)); p += hh + ll + tr
    if p != end: raise ValueError("children overrun parent")
    return out
def octets(b, e):
    """Content of an OCTET STRING, joining the pieces of a constructed (BER) one."""
    return body(b, e) if e[0] == 0x04 else b"".join(octets(b, k) for k in kids(b, e[1]))
def body(b, e): return b[e[1] + e[2]: e[1] + e[2] + e[3]]
def whole(b, e): return b[e[1]: e[1] + e[2] + e[3]]   # definite-length elements only

def verify_sig(pdf_bytes):
    """Returns (ok, detail) for the first signature that spans the whole file and verifies."""
    last = {"reason": "no byte range spans the whole file"}
    for m in BR.finditer(pdf_bytes):
        a, b_, c, d = (int(x) for x in m.groups())
        if a != 0 or c + d != len(pdf_bytes) or b_ >= c: continue
        gap = pdf_bytes[b_:c].strip()
        if not (gap.startswith(b"<") and gap.endswith(b">")): last = {"reason": "signature contents not a hex string"}; continue
        try:
            der = bytes.fromhex(gap[1:-1].decode("ascii"))
            ci = kids(der, 0); sd = kids(der, kids(der, ci[1][1])[0][1])       # SignedData children
            certs_e = [e for e in sd if e[0] == 0xA0]; si_set = [e for e in sd if e[0] == 0x31][-1]
            sis = kids(der, si_set[1])
            if len(sis) != 1: last = {"reason": "not exactly one signer"}; continue
            si = kids(der, sis[0][1])
            sid, dalg = si[1], si[2]
            hoid = body(der, kids(der, dalg[1])[0]).hex()
            if hoid not in HASH: last = {"reason": "digest algorithm not supported"}; continue
            hname, hcls = HASH[hoid]
            ranged = pdf_bytes[a:a + b_] + pdf_bytes[c:c + d]
            # what the signer's digest is taken over: the file bytes (detached), or an embedded SHA-1 of them
            enc = kids(der, [e for e in sd if e[0] == 0x30][0][1])
            form = "detached"; content = ranged
            if len(enc) > 1:
                econtent = octets(der, kids(der, enc[1][1])[0])
                if econtent != hashlib.sha1(ranged).digest():
                    last = {"reason": "DIGEST_MISMATCH: file bytes are not the bytes that were signed"}; continue
                form = "embedded-sha1"; content = econtent
            sattr = [e for e in si if e[0] == 0xA0]
            sig = [e for e in si if e[0] == 0x04][0]
            if sattr:
                sattr = sattr[0]; md = None
                for at in kids(der, sattr[1]):
                    parts = kids(der, at[1])
                    if body(der, parts[0]) == OID_MD: md = body(der, kids(der, parts[1][1])[0])
                if md is None: last = {"reason": "no message digest attribute"}; continue
                if hashlib.new(hname, content).digest() != md:
                    last = {"reason": "DIGEST_MISMATCH: file bytes are not the bytes that were signed"}; continue
                signed = b"\x31" + whole(der, sattr)[1:]
            else:
                signed = content; form += ", no signed attributes"
            serial = int.from_bytes(body(der, kids(der, sid[1])[1]), "big", signed=True) if sid[0] == 0x30 else None
            cert_els = [e for e in kids(der, certs_e[0][1]) if e[0] == 0x30]
            certs = [x509.load_der_x509_certificate(whole(der, e)) for e in cert_els]
            cert = next((x for x in certs if x.serial_number == serial), None)
            if cert is None: last = {"reason": "signer certificate not embedded"}; continue
            pk = cert.public_key()
            try:
                if isinstance(pk, rsa.RSAPublicKey): pk.verify(octets(der, sig), signed, padding.PKCS1v15(), hcls())
                elif isinstance(pk, ec.EllipticCurvePublicKey): pk.verify(octets(der, sig), signed, ec.ECDSA(hcls()))
                else: last = {"reason": "key type not supported"}; continue
            except InvalidSignature:
                last = {"reason": "SIGNATURE_INVALID: digest matches but the signature does not verify with the embedded certificate"}; continue
            def attr(name, oid):
                v = name.get_attributes_for_oid(oid); return v[0].value if v else None
            from cryptography.x509.oid import NameOID as N
            return True, {"digest": hname, "form": form, "signed_bytes": b_ + d, "file_bytes": len(pdf_bytes),
                          "signer_common_name": attr(cert.subject, N.COMMON_NAME), "signer_organisation": attr(cert.subject, N.ORGANIZATION_NAME),
                          "signer_organisational_unit": attr(cert.subject, N.ORGANIZATIONAL_UNIT_NAME),
                          "issuer_common_name": attr(cert.issuer, N.COMMON_NAME), "certificate_serial": format(cert.serial_number, "x"),
                          "certificate_sha256": hashlib.sha256(whole(der, cert_els[certs.index(cert)])).hexdigest(),
                          "certificate_not_after": cert.not_valid_after_utc.date().isoformat(),
                          "chain_validated": False, "revocation_checked": False}
        except Exception as e:
            last = {"reason": "signature could not be parsed", "error": type(e).__name__}
    return False, last

def main():
    cache = Cache(sys.argv[1]); recs = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    plan = set(json.load(open(sys.argv[3], encoding="utf-8"))["canonical"]["doc_ids"])
    out = Path(sys.argv[4]); out.mkdir(parents=True, exist_ok=True); q, s, tally = [], [], collections.Counter()
    for r in recs:
        d = r["doc_id"]
        if d not in plan or r["file_integrity"]["state"] != "VERIFIED": continue
        m = json.loads(cache.read(f"data/meta/{d}.json")); b = cache.read(m["raw_path"])
        est = r["source_completeness"]["state"] == "ESTABLISHED"
        text_ok = r["text_fidelity"]["state"] in ("REDERIVED_IDENTICAL", "REDERIVED_NEAR")
        if not est:
            pdf = fitz.open(stream=b, filetype="pdf"); good, ev = rule_sc1b([p.get_text("text") for p in pdf]); pdf.close()
            if good:
                tally["SC-1b complete" + ("" if text_ok else ", text " + r["text_fidelity"]["state"])] += 1
                if text_ok:
                    q.append({"doc_id": d, "original_sha256": r["original_sha256"], "derived_text_sha256": r["derived_text_sha256"],
                              "corpus_revision": r["corpus_revision"], "pages": r["file_integrity"]["pages"], "bytes": len(b),
                              "completeness_rule": "SC-1b", "completeness_evidence": ev, "text_fidelity": r["text_fidelity"]["state"],
                              "legal_validity": "NOT_ASSESSED", "tool": TOOL})
                    est = True
        if b"/ByteRange" in b:
            good, ev = verify_sig(b)
            tally[("SIG-1 verified" if good else "SIG-1 not verified: " + ev.get("reason", "")[:60])] += 1
            if good:
                issuing = bool(ISSUER_ORG.search(ev.get("signer_organisation") or ""))
                if issuing and not est and text_ok:
                    tally["SC-4 complete (new)"] += 1
                    q.append({"doc_id": d, "original_sha256": r["original_sha256"], "derived_text_sha256": r["derived_text_sha256"],
                              "corpus_revision": r["corpus_revision"], "pages": r["file_integrity"]["pages"], "bytes": len(b),
                              "completeness_rule": "SC-4", "completeness_evidence": ev, "text_fidelity": r["text_fidelity"]["state"],
                              "legal_validity": "NOT_ASSESSED", "tool": TOOL})
                elif not issuing: tally["SIG-1 verified, signer organisation not an issuing body: not used"] += 1
                elif not est: tally["SIG-1 verified, text " + r["text_fidelity"]["state"] + ": not used"] += 1
                hint = (r["source_completeness"].get("review_hint") or {}).get("kind")
                if hint: tally["SIG-1 verified on a copy whose page labels do not match its pages"] += 1
                s.append({"doc_id": d, "signer_is_issuing_body": issuing, "original_sha256": r["original_sha256"], "corpus_revision": r["corpus_revision"],
                          "rule": "SIG-1", "evidence": ev, "source_completeness_already_established": est,
                          "completeness_rule_if_any": r["source_completeness"].get("rule") or ("SC-1b" if est else None),
                          "text_fidelity": r["text_fidelity"]["state"], "tool": TOOL})
    for name, rows in (("QUALIFIED_SUBSET_INCREMENT2.jsonl", q), ("SIGNED_AS_ISSUED.jsonl", s)):
        with open(out / name, "w", encoding="utf-8", newline="\n") as f:
            for x in rows: f.write(json.dumps(x, sort_keys=True, ensure_ascii=True) + "\n")
    for k, v in sorted(tally.items(), key=lambda kv: -kv[1]): print(v, k)
    sg = collections.Counter((x["evidence"]["signer_organisation"], x["evidence"]["issuer_common_name"]) for x in s)
    for k, v in sg.most_common(15): print("signer org / issuer:", v, k)
if __name__ == "__main__": main()
