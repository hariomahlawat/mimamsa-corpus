# MIML_TARGETED_ACQUISITION: report

- V3A finding IDs addressed: none directly. This is the owner-approved (2026-12-09) targeted acquisition for the C4
  R4 target list, which covers the 401 outstanding MIML runs. No finding is marked closed.
- Branch: `claude/v3-miml-targeted-acquisition`. Base: `4546814b`. Commit: see `git log` on the branch; the
  coordinator's report gives the SHA.
- Full record: `legal_knowledge/audit_work/V3-C4/ACQUISITION_R4/README.md`, together with `ACQUISITION_RECORD_R4.csv`,
  `FILES_R4.csv`, `REQUEST_LOG_R4.csv` and the dry-run plans and output.

## Summary

- 42 requests in total:
  - indiacode.gov.in: 39 requests, 14.7 MB
  - egazette.gov.in: 3 requests, 68 KB
- 12 documents stored by sha256 under `<DATA>/v3-fable/acquisition/miml-r4-2026-12-09/`, each with a provenance JSON:
  - 7 are new
  - 5 are byte-identical to copies already held
- Target results:
  - 6 targets OBTAINED (60 runs; 26 of them come only from held-identical bytes)
  - 2 targets OBTAINED_IDENTITY_UNVERIFIED (15 runs)
  - 21 targets NOT_OBTAINED (326 runs)

## Stop conditions met

- **Hosts not on the allow-list.** The 1956-1974 Army Rules amendment Gazettes exist only on archive.org storage
  nodes. These hosts were not contacted.
- **Form submission needed.** egazette search works only through ASP.NET session form post-backs. No form was
  submitted.
- **Identification needs the MIML page.** Some targets can only be identified from the MIML page. The private store
  was not opened.

No login, CAPTCHA, paywall or access marking was met.

## What was deliberately not done

- The acquired texts were not added to the MIML public comparison set.
- No index was rebuilt.
- No Hugging Face write and no push.
- No legal-identity inference from filenames. Identity was read from each document's own text.

## Tests

- Dry-run of every plan: 37 rows, `WOULD_FETCH`.
- Negative host checks, all refused:
  - blocked hosts: indiankanoon.org, scconline.com
  - hosts not on the allow-list: an archive.org storage node, indianarmy.nic.in
  - a plain http:// URL
- `python -I tools/build_record.py --root <DATA>/... --targets ../C4_ACQUISITION_TARGETS_R4_2026-12-09.csv --out . --check`:
  12 of 12 files re-hash correctly.
