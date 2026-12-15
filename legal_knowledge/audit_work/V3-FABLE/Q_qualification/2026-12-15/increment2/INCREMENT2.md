# Corpus qualification, increment 2: court-signed copies and one-unlabelled-page prints

Date: 2026-12-15. Same branch, pin (`2a9eeef413b8`) and limits as increment 1: preliminary, read-only, nothing
applied, AUTH-LEDGER at v0, no document text reproduced. Read `../OPUS_INTEGRATION_REQUIREMENTS.md` first; R1 to
R10 apply unchanged to these records.

## 1. Result

**564 more copies qualify, bringing the pool to 2,414 of 5,471.** No copy is in both increments.

| Rule | New copies | Mostly |
|---|---|---|
| **SC-4** signed as issued by an issuing body | 525 | Punjab and Haryana 413, Delhi 51, Allahabad 48 |
| **SC-1b** printed total, one unlabelled page | 39 | J&K 29, Punjab and Haryana 9 |

SC-4 also brings in twelve Gazette copies signed by the Government of India Press. They include the five
post-2022 Army Rules amendment notifications and the BNS, BNSS and BSA commencement notifications.

## 2. SC-4: what was checked

For each original carrying an embedded signature, `tools/qualify2.py` checks, with no network:

1. one signature's byte range starts at 0 and ends at the last byte of the file;
2. the digest the signer signed equals the digest of those bytes;
3. the signature verifies with the certificate embedded beside it;
4. that certificate names an issuing body as the signer's organisation (a High Court, the Government of India Press).

1,058 originals pass 1 to 3 (`records/SIGNED_AS_ISSUED.jsonl`, with signer organisation, issuing CA, certificate
serial and SHA-256). Of these, 502 already had completeness established in increment 1 by their page numbering (and 11 more meet SC-1b here): two unrelated
kinds of evidence agree on those copies. 525 are new. The rest are not used:

| Not used | Copies | Why |
|---|---|---|
| Signer organisation is "Personal" | 21 (J&K) | An individual's certificate; not shown to be the court's |
| Text OCR-derived or divergent | 2 | Text fidelity fails |

**What SC-4 does and does not show.**

- It shows the bytes are exactly what the named signer signed. A copy missing a page the signer signed cannot pass.
- It does **not** validate the certificate chain, revocation or signing time. The organisation name is read from
  the certificate and is only as good as that certificate. Chain validation needs the Indian CCA root
  certificates, which are not held; fetching them is an external download and was not done.
- 992 of the 1,058 use SHA-1. That is adequate against accidental or opportunistic alteration and is recorded per
  copy (`evidence.digest`), but it is not collision-resistant by current standards.
- It does not make `source_authenticity` anything other than `UNKNOWN`. That axis needs the chain.

Recommendation: treat SC-4 as a carrier statement of completeness (contract 6.2), enable it after SC-1, and keep
it flagged for Codex. Chain validation would later support the authenticity axis as well; that is a separate
decision and a separate record.

## 3. SC-1b

Every physical page prints "Page i of N" except exactly one, which prints no such label; N equals the physical
page count. In all 39 copies the unlabelled page is page 1 (a cover sheet). A missing page still breaks the count.

## 4. Probes

| Probe | Result |
|---|---|
| Signature tamper, 300 signed copies, four alterations each (flip a byte before the signature, flip one after, drop the last byte, append bytes) | 1,200 of 1,200 refused |
| Page removal, all 39 SC-1b copies, first, middle and last page | 117 of 117 refused |

A first version of the signature check reported 77 digest mismatches and could not read 474 signatures. Both were
faults in my parser (an embedded-digest signature form, and indefinite-length encoding), not in the corpus. After
the fix none of the copies mismatches.

## 5. Findings for the producer

1. **One signature does not verify with this tool**: `notification-army-amendment-rules-2019-s-r-o-17-e-2019`
   (`138c1da0d3d9`, acquired from an archive). The digest matches the file; the signature check fails. This may
   be a signature scheme the tool does not handle. It is not evidence of tampering, and the copy is not qualified.
2. **44 J&K records each point to a different 260-page PDF** in which only two pages carry a page label, of a
   31-page document. They look like bundles of many orders filed under one case record. They are not qualified,
   and their `content_scope` is likely `COMPILATION`, which matters for whole-work claims and for citation.
3. **40 court-signed copies have page labels that do not match their pages.** Mismatched labels are therefore not
   by themselves a sign of an incomplete copy.
4. Eight signed originals have a signature that does not span the whole file (bytes were added after signing).
   They include three Acts and two rules prints from India Code. Not qualified under SC-4.

## 6. Still not qualified

Army Rules 1954, the AFT rules, the Navy pension regulations, IPC, the Evidence Act and CrPC remain unqualified:
no signature spans the file and the prints have no usable numbering. So do 665 AFT Guwahati orders and 209
Supreme Court copies. These need either manual examination or a carrier listing with a checksum.

## 7. Records

| File | Content |
|---|---|
| `records/QUALIFIED_SUBSET_INCREMENT2.jsonl` | 564 copies, same fields as increment 1; `completeness_rule` is `SC-4` or `SC-1b` |
| `records/SIGNED_AS_ISSUED.jsonl` | All 1,058 verified signatures, including those on copies already qualified |
| `probes/` | Tamper and page-removal probe results |
| `tools/qualify2.py` | `python -I qualify2.py <cache_root> <increment 1 QUALIFICATION_RECORDS.jsonl> <fetch_plan.json> <out_dir>`; about three minutes |
