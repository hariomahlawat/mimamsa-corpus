# Recovery register: 34 Delhi High Court PDF originals truncated at source (MKR-2 corrected build)

Date: 2026-12-08. Scope: a read-only recovery register. Network use was metadata only: one HTTP HEAD per recorded
source_url, 34 in total. No body was downloaded, and no other host was contacted. There were no Hugging Face writes and
no git commits. Nothing under `app/`, the build trees or the HF caches was changed.

Files in this folder:

- `TRUNCATED_RECOVERY_REGISTER.jsonl`: one row per original (34 rows), with all evidence.
- `build_recovery_register.py`: the script that produces the register (see Method).
- This report.

## 1. Summary

| Disposition | Originals | Distinct judgments |
| --- | --- | --- |
| RECOVERED_IN_CORPUS | 9 | 2 common judgments, already served complete |
| MIRROR_CHANGED_NEEDS_GOVERNED_FETCH | **0** | - |
| OFFICIAL_SOURCE_MANUAL | 25 | 22 (three pairs are common judgments) |
| NO_KNOWN_COMPLETE_SOURCE | 0 | - |
| **Total** | **34** (22 `PDF_TRUNCATED_AT_SOURCE` + 12 `PDF_UNOPENABLE`) | |

- **Source host.** All 34 were recorded from the third-party AWS Open Data mirror
  (`indian-high-court-judgments.s3.ap-south-1.amazonaws.com`, `source_record.system =
  aws-open-data:indian-high-court-judgments`). None came from an official court or government host. The corpus holds
  no official per-document URL for any of them.
- **Truncated in the mirror itself.** The mirror still serves exactly the truncated bytes. For all 34 URLs the HEAD
  returned `200`, a `Content-Length` equal to the recorded byte count, and a single-part S3 `ETag` equal to the MD5 of
  the bytes the corpus holds. The mirror's `Last-Modified` dates are all before our retrieval (22 Feb 2026 for 32 of
  them, 29 Apr 2026 for W.P.(C) 800/2025 and 31 Aug 2026 for W.P.(C) 9615/2026), so the mirror has not been refreshed
  since. Fetching these mirror URLs again would return the same truncated files.
- **Integrity.** For every row the sha256 of the local bytes matches `data/meta`, `data/manifest*.csv`,
  `data/raw_manifest*.csv` and (for the 22) the bundle's `source_copy.sha256`. The sha256 and bytes of all 12 dropped
  rows match the MKR-1 record `app/b1/evidence/c16_mkr1/UNOPENABLE_ORIGINALS.json`.
- **Completeness rule.** All 34 are TRUNCATED under the F-2 rule (`pdf_completeness.classify`):
  - the 22 have an unterminated signature update after the last `%%EOF`;
  - the 12 have no `%%EOF` at all, and PDFium cannot open them.

## 2. Method

1. **Inputs.** The script reads these inputs, all read only:
   - the 34 doc_ids from `<BUILD>/corrected-r3/build/B-20261208-mkr2c-78d21136/S2/CONVERTED.json`
     (`report.canonical.completeness_flagged` and `report.canonical.dropped`);
   - the HF cache index for revision `2a9eeef413b85f845af8b34748a2db59d4754906`, specifically
     `data/meta/*.json`, `data/manifest.csv` with the `manifest_additions`, every `*raw_manifest.csv`, and
     `data/text/<doc_id>.txt`;
   - the bundle `S8/bundle/data/documents.jsonl` (including `alternate_copy_sha256`) and `S8/bundle/originals`;
   - the CAS blobs in `<BUILD>/cache/cas` and `<SCRATCH>/v3exec/hfcache/cas`.
2. **Hash check.** Each original was hashed (SHA-256 and MD5) and classified with the F-2 rule. The rule module was
   executed from source, so no bytecode was written into `app/`; its sha256 is recorded in every row. Each original
   was also opened with pypdfium2, the build's reader, to get page counts and per-page text. The size of the complete
   signed file was read from the last signature `/ByteRange` (`c + d`) where one exists.
3. **Finding candidate complete copies.** Every distinct original in the corpus (bundle originals plus canonical
   `data/raw/*`, 5,164 files) was a candidate when any of these held:
   - (i) its first 8 KiB equal the target's (the byte-prefix test);
   - (ii) a Delhi High Court document with the same `issue_date` carries the target's case number in its metadata;
   - (iii) a Delhi High Court document with the same `issue_date` contains the target's case number in its text;
   - (iv) it is linked through `alternate_copy_sha256`.
4. **Verification.** A candidate counts as a **verified complete copy** only when all of these hold:
   - F-2 class `COMPLETE_TAIL`: a `%%EOF` exists and nothing but whitespace follows the last one;
   - PDFium opens it;
   - legal identity: the target's case number and order date are found in the candidate's metadata or text. Filenames
     were not used;
   - content: the target is a strict byte prefix of the candidate, or the PDFium page count and every page's
     normalised text agree.
5. **HEAD requests.** These were sent with Python httpx from the data venv (`-I`):
   - one HEAD per recorded source_url, at least 2 s apart, with no redirects followed;
   - User-Agent `MimamsaCorpusRecoveryCheck/1.0 (metadata-only HEAD; offline legal research corpus integrity audit)`;
   - the script refuses any host other than the recorded mirror host.

   The raw HEAD evidence is kept at `<SCRATCH>/v3exec/recovery/head_evidence.json` and embedded in each row.
6. **Disposition**, in this order:
   - a verified complete copy exists (preferring one served in the bundle): `RECOVERED_IN_CORPUS`;
   - else the HEAD shows a different length or ETag: `MIRROR_CHANGED_NEEDS_GOVERNED_FETCH`;
   - else, when the mirror is unchanged, the only remaining source is the official Delhi High Court or eCourts
     judgment search. Project records (the `crawler/opendata.py` docstring and the `config/sources.yaml` phase-4 note)
     say those searches are CAPTCHA-gated and off the allow-list, so: `OFFICIAL_SOURCE_MANUAL`.

   This run did not re-check the CAPTCHA status of the official portals, because it sent no request to them.

Reproduce, from the repository root, with no new network requests:

    <DATA>/venv/Scripts/python.exe -I legal_knowledge/audit_work/V3-STREAM-A/RECOVERY/build_recovery_register.py \
        --build <BUILD> --scratch <SCRATCH> --extra-cas <SCRATCH>/v3exec/hfcache/cas \
        --head-evidence <SCRATCH>/v3exec/recovery/head_evidence.json

To send the HEAD requests again, use `--head` in place of `--head-evidence` (one HEAD per URL, at least 2 s apart).
The run takes about 2.5 minutes and holds at most two PDFs in memory at a time.

## 3. Per-item table

"Complete copy" means a verified complete copy, as defined in section 2.

| # | doc_id | Case; CNR; date | Build reason | Bytes | sha256 (first 12) | F-2 class (follows) | PDFium pages | `/ByteRange` complete size | Complete copy in corpus | HEAD: status, Content-Length = bytes, ETag = MD5 | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | hc-delhi-2025-w-p-c-1019-2025-dlhc010029062025-1-2025-08-05 | W.P.(C)/1019/2025; DLHC010029062025; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 860,056 | `ef700c5dc063` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 2 | hc-delhi-2025-w-p-c-10779-2025-dlhc010490312025-1-2025-07-25 | W.P.(C)/10779/2025; DLHC010490312025; 2025-07-25 | PDF_TRUNCATED_AT_SOURCE | 257,704 | `31e7ddead4a8` | TRUNCATED (INDIRECT_OBJECT 38 0) | 8 | 1,367,722 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 3 | hc-delhi-2025-w-p-c-11223-2025-dlhc010513192025-1-2025-07-31 | W.P.(C)/11223/2025; DLHC010513192025; 2025-07-31 | PDF_TRUNCATED_AT_SOURCE | 999,304 | `610c2bfd2e71` | TRUNCATED (INDIRECT_OBJECT 139 0) | 3 | 1,491,245 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 4 | hc-delhi-2025-w-p-c-11227-2025-dlhc010513232025-1-2025-07-31 | W.P.(C)/11227/2025; DLHC010513232025; 2025-07-31 | PDF_TRUNCATED_AT_SOURCE | 540,608 | `33811c34df74` | TRUNCATED (INDIRECT_OBJECT 321 0) | 8 | 1,622,493 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 5 | hc-delhi-2025-w-p-c-11300-2025-dlhc010513972025-1-2025-07-31 | W.P.(C)/11300/2025; DLHC010513972025; 2025-07-31 | PDF_TRUNCATED_AT_SOURCE | 1,245,032 | `7fbf3e5736d1` | TRUNCATED (INDIRECT_OBJECT 323 0) | 8 | 1,622,746 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 6 | hc-delhi-2025-w-p-c-11442-2025-dlhc010522202025-1-2025-08-01 | W.P.(C)/11442/2025; DLHC010522202025; 2025-08-01 | PDF_TRUNCATED_AT_SOURCE | 241,666 | `1ec6da41fcaa` | TRUNCATED (INDIRECT_OBJECT 188 0) | 4 | 1,535,623 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 7 | hc-delhi-2025-w-p-c-1279-2025-dlhc011044222024-1-2025-08-05 | W.P.(C)/1279/2025; DLHC011044222024; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 671,690 | `03439ba04b14` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 8 | hc-delhi-2025-w-p-c-13403-2025-dlhc010633642025-1-2025-09-01 | W.P.(C)/13403/2025; DLHC010633642025; 2025-09-01 | PDF_TRUNCATED_AT_SOURCE | 788,410 | `b0e55ad712c2` | TRUNCATED (INDIRECT_OBJECT 38 0) | 8 | 1,372,932 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 9 | hc-delhi-2025-w-p-c-13409-2025-dlhc010634592025-1-2025-09-01 | W.P.(C)/13409/2025; DLHC010634592025; 2025-09-01 | PDF_TRUNCATED_AT_SOURCE | 1,135,506 | `fdd7c7ab9012` | TRUNCATED (INDIRECT_OBJECT 313 0) | 8 | 1,618,564 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 10 | hc-delhi-2025-w-p-c-13815-2025-dlhc010663582025-1-2025-09-24 | W.P.(C)/13815/2025; DLHC010663582025; 2025-09-24 | PDF_TRUNCATED_AT_SOURCE | 53,274 | `b2698d44f4d8` | TRUNCATED (INDIRECT_OBJECT 21 0) | 1 | 1,346,828 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 11 | hc-delhi-2025-w-p-c-1472-2025-dlhc010050772025-1-2025-08-05 | W.P.(C)/1472/2025; DLHC010050772025; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 393,194 | `50ed026f70e7` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 12 | hc-delhi-2025-w-p-c-14906-2025-dlhc010732812025-1-2025-09-25 | W.P.(C)/14906/2025; DLHC010732812025; 2025-09-25 | PDF_TRUNCATED_AT_SOURCE | 196,584 | `b76d5486dbea` | TRUNCATED (INDIRECT_OBJECT 40 0) | 9 | 1,377,128 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 13 | hc-delhi-2025-w-p-c-16646-2024-dlhc010881022024-1-2025-07-17 | W.P.(C)/16646/2024; DLHC010881022024; 2025-07-17 | PDF_TRUNCATED_AT_SOURCE | 1,048,576 | `b17da38647e0` | TRUNCATED (INDIRECT_OBJECT 2398 0) | 35 | 1,806,406 | `e1eafb46003e` (1,806,406 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 14 | hc-delhi-2025-w-p-c-1885-2025-dlhc010071512025-1-2025-08-05 | W.P.(C)/1885/2025; DLHC010071512025; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 802,816 | `fd7076a43faa` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 15 | hc-delhi-2025-w-p-c-1907-2025-dlhc011067402024-1-2025-08-05 | W.P.(C)/1907/2025; DLHC011067402024; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 1,519,616 | `3416aeebaa66` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 16 | hc-delhi-2025-w-p-c-2011-2025-dlhc010076222025-1-2025-08-05 | W.P.(C)/2011/2025; DLHC010076222025; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 1,445,888 | `2e14a2a0aafd` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 17 | hc-delhi-2025-w-p-c-2318-2025-dlhc011080072024-1-2025-07-17 | W.P.(C)/2318/2025; DLHC011080072024; 2025-07-17 | PDF_TRUNCATED_AT_SOURCE | 524,288 | `b4320988beeb` | TRUNCATED (INDIRECT_OBJECT 312 0) | 8 | 1,614,550 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 18 | hc-delhi-2025-w-p-c-3004-2025-dlhc011098562024-1-2025-07-17 | W.P.(C)/3004/2025; DLHC011098562024; 2025-07-17 | PDF_TRUNCATED_AT_SOURCE | 720,896 | `9f299cc2467f` | TRUNCATED (INDIRECT_OBJECT 2398 0) | 35 | 1,806,406 | `e1eafb46003e` (1,806,406 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 19 | hc-delhi-2025-w-p-c-3525-2025-dlhc010148212025-1-2025-08-07 | W.P.(C)/3525/2025; DLHC010148212025; 2025-08-07 | PDF_TRUNCATED_AT_SOURCE | 466,944 | `c038752cf4da` | TRUNCATED (INDIRECT_OBJECT 332 0) | 9 | 1,632,046 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 20 | hc-delhi-2025-w-p-c-4596-2022-dlhc010111202022-1-2025-08-27 | W.P.(C)/4596/2022; DLHC010111202022; 2025-08-27 | PDF_TRUNCATED_AT_SOURCE | 745,384 | `9809fac1c661` | TRUNCATED (INDIRECT_OBJECT 545 0) | 12 | 1,669,025 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 21 | hc-delhi-2025-w-p-c-7153-2025-dlhc010329542025-1-2025-08-28 | W.P.(C)/7153/2025; DLHC010329542025; 2025-08-28 | PDF_TRUNCATED_AT_SOURCE | 217,088 | `b602cdf555e0` | TRUNCATED (INDIRECT_OBJECT 81 0) | 1 | 1,474,649 | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 22 | hc-delhi-2025-w-p-c-990-2025-dlhc011027202024-1-2025-08-05 | W.P.(C)/990/2025; DLHC011027202024; 2025-08-05 | PDF_TRUNCATED_AT_SOURCE | 917,504 | `ce6748620bee` | TRUNCATED (INDIRECT_OBJECT 1171 0) | 17 | 1,687,604 | `ce55eaab30f4` (1,687,604 bytes; byte prefix: yes) | 200, yes, yes | RECOVERED_IN_CORPUS |
| 23 | hc-delhi-2025-arb-p-1129-2025-dlhc010522572025-1-2025-09-19 | ARB.P./1129/2025; DLHC010522572025; 2025-09-19 | PDF_UNOPENABLE | 40,960 | `2137dd14d58a` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 24 | hc-delhi-2025-la-app-18-2016-dlhc010097512016-1-2025-09-26 | LA.APP./18/2016; DLHC010097512016; 2025-09-26 | PDF_UNOPENABLE | 270,304 | `928d53398c77` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 25 | hc-delhi-2025-la-app-316-2010-dlhc010467072010-1-2025-09-26 | LA.APP./316/2010; DLHC010467072010; 2025-09-26 | PDF_UNOPENABLE | 237,544 | `38bd54ea27ee` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 26 | hc-delhi-2025-o-m-p-comm-151-2024-dlhc010180002024-1-2025-07-31 | O.M.P. (COMM)/151/2024; DLHC010180002024; 2025-07-31 | PDF_UNOPENABLE | 262,144 | `268ee3d706ea` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 27 | hc-delhi-2025-w-p-c-13219-2025-dlhc010623652025-1-2025-09-16 | W.P.(C)/13219/2025; DLHC010623652025; 2025-09-16 | PDF_UNOPENABLE | 114,680 | `e04a2422b792` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 28 | hc-delhi-2025-w-p-c-14312-2025-dlhc010688322025-1-2025-09-16 | W.P.(C)/14312/2025; DLHC010688322025; 2025-09-16 | PDF_UNOPENABLE | 57,344 | `fb634cc630f8` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 29 | hc-delhi-2025-w-p-c-274-2023-dlhc010004012023-1-2025-09-08 | W.P.(C)/274/2023; DLHC010004012023; 2025-09-08 | PDF_UNOPENABLE | 32,768 | `b1aa2d028bf8` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 30 | hc-delhi-2025-w-p-c-3447-2025-dlhc010142802025-1-2025-08-07 | W.P.(C)/3447/2025; DLHC010142802025; 2025-08-07 | PDF_UNOPENABLE | 188,400 | `30cf7d583e01` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 31 | hc-delhi-2025-w-p-c-3631-2022-dlhc010089442022-1-2025-08-27 | W.P.(C)/3631/2022; DLHC010089442022; 2025-08-27 | PDF_UNOPENABLE | 217,088 | `d992ac2bb73a` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 32 | hc-delhi-2025-w-p-c-792-2025-dlhc010019982025-1-2025-08-01 | W.P.(C)/792/2025; DLHC010019982025; 2025-08-01 | PDF_UNOPENABLE | 32,768 | `ed1344e0d571` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 33 | hc-delhi-2025-w-p-c-800-2025-dlhc010020062025-1-2025-08-01 | W.P.(C)/800/2025; DLHC010020062025; 2025-08-01 | PDF_UNOPENABLE | 35,866 | `f841d3fb6761` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |
| 34 | hc-delhi-2026-w-p-c-9615-2026-dlhc010306612026-1-2026-08-25 | W.P.(C)/9615/2026; DLHC010306612026; 2026-08-25 | PDF_UNOPENABLE | 941,968 | `8189c602ff49` | TRUNCATED (NO_EOF_MARKER) | fails | - | none verified | 200, yes, yes | OFFICIAL_SOURCE_MANUAL |

Full sha256 values and titles (metadata), in the same order:

1. `ef700c5dc063a979376585c49565a1d756d1910366f95b5b9ffef27ba2f10ecc` - W.P.(C)/1019/2025 of UNION OF INDIA & ORS. Vs EX MWO VIJENDER SINGH TEOTIA
2. `31e7ddead4a8cc84e734a6797909bd3d05b0a243fa27aa0fa078cbf2ba7af2f0` - W.P.(C)/10779/2025 of UNION OF INDIA & ORS. Vs EX CPL DILIP KUMAR ROY
3. `610c2bfd2e711c9e4c7024f82c2f787c10c724ebbdedd41c3fa47c13e5d266f0` - W.P.(C)/11223/2025 of MAJOR NUPUR SHEKHWAT SERVICE NO SS 47131W DISCHARGED Vs UNION OF INDIA & ORS.
4. `33811c34df7484ea4cae74bd2895e405ed8ee082f23c1284f7c2bac1768e4286` - W.P.(C)/11227/2025 of UNION OF INDIA  ORS & ORS. Vs EX SEP KARTAR SINGH  NO 10495550W
5. `7fbf3e5736d1445b89a800126c6d0cc6fc1e7849d0dc270f1b3f1d24db5f89b0` - W.P.(C)/11300/2025 of UNION OF INDIA AND ORS Vs EX PO EL P RAJ KUMAR SAH
6. `1ec6da41fcaabe7c5393fd26dfd937f0b7851c1453af02c4c94601fe48b25c85` - W.P.(C)/11442/2025 of UNION OF INDIA  & ORS. Vs COL MUKESH KUMAR KHATTAR (RETD)
7. `03439ba04b14b9f079f8da49bb6cfe17a9e9af2ae4decf44109096563efffc6d` - W.P.(C)/1279/2025 of UNION OF INDIA & ORS. Vs EX MWO HFL AMRIT LAL SEKHRI
8. `b0e55ad712c2d100736ec8ba160afb57ec43545bec8c3225846219d1223ae47e` - W.P.(C)/13403/2025 of UNION OF INDIA, & ORS. Vs  LT. COL DEVENDRA SINGH (RETD.)
9. `fdd7c7ab9012438a72ee658f7b4ad91a89a87456b350f1fa115ddd217eebbb0e` - W.P.(C)/13409/2025 of UNION OF INDIA AND ORS Vs CAPT TS ASHISH CHOPRA RETD
10. `b2698d44f4d8a3a5527de282d8f3547aa295a09e8639f95e81e967d14697c178` - W.P.(C)/13815/2025 of JASHVIR SINGH Vs UNION OF INDIA & ORS.
11. `50ed026f70e7be0aaf287cb6d4b42781b53c09de90348f1559ae456ab192851d` - W.P.(C)/1472/2025 of UNION OF INDIA AND ORS  Vs EX WO SURENDRA KUMAR SINGH 676264
12. `b76d5486dbea9b3f562ca3ba71a90536016f1d49f6469ecce2ed3d19bbaf432e` - W.P.(C)/14906/2025 of UNION OF INDIA AND ORS  Vs EX HAV PADAM SINGH RAJPUT
13. `b17da38647e077ffd20a00134695dbbc27d795259c4297736a0591fe82079f47` - W.P.(C)/16646/2024 of UNION OF INDIA & ORS. Vs EX HAV RAM PRAKASH SINGH NO. 15414518Y
14. `fd7076a43faa7fba5d579c13c53901484a50d09787008673b73d70750f19b7b8` - W.P.(C)/1885/2025 of UNION OF INDIA & ORS. Vs EX WO DUBEY AWDHASH NARAYAN SERVICE NO 662681
15. `3416aeebaa66be5b6e2ffff63ec69c0ec893746c8fd672f8b13df720ddb5c16e` - W.P.(C)/1907/2025 of UNION OF INDIA & ORS. Vs HFO RAMANAND SAINI
16. `2e14a2a0aafdd50ec685c5b860b70155466b63745b2baa6aa5610eb0008c2645` - W.P.(C)/2011/2025 of UNION OF INDIA AND ORS Vs JWO MADAN LAL KAUSHIK
17. `b4320988beebe7ea24795b73a073f57730517f258abe45d4bc2a17b092ec9f90` - W.P.(C)/2318/2025 of UNION OF INDIA AND ORS. & ORS. Vs EX SUB RAJENDER SINGH
18. `9f299cc2467f2a6ab49d508813fae3da2a79e0bfe39c457cfae27b00a75f55fd` - W.P.(C)/3004/2025 of UNION OF INDIA THROUGH ITS SECRETARY & ORS. Vs EX NK KULDEEP SINGH S. NO. 15395180F
19. `c038752cf4daddeb5dd4cab31b860720c8130ebccb9f85421b748e2fee54c8de` - W.P.(C)/3525/2025 of UNION OF INDIA AND ORS  Vs MWO (HFL) MANOJ KUMAR  SINGH (RETD) (691690-B)
20. `9809fac1c6611f508e9ea6218e547671b780068fba627ecf0d5460aa1584b2c7` - W.P.(C)/4596/2022 of NIDHI PARIHAR Vs  UNION OF INDIA  & ORS.
21. `b602cdf555e04f1cc39709c798a1837c4b3d6b83e624bc72ce0adc52650a6bac` - W.P.(C)/7153/2025 of MR05741F MAJ GEN DEVENDRA ARORA RETD REPRESENTED THROUGH HIS WIFE MRS GEETANJALI ARORA Vs UNION OF INDIA  & ORS.
22. `ce6748620beeadf66ae07c04d3275d536d5a38af8fe12cd956ffdde809fa08f6` - W.P.(C)/990/2025 of UNION OF INDIA & ORS. Vs EX SGT MUKESH KUMAR PANDEY (SER NO 795766-A)
23. `2137dd14d58a2c7269e2a36e6d0f00683150e2441d8903c833ca27d7c2cfc9ab` - ARB.P./1129/2025 of INDO AUTO TECH LTD Vs GOVT OF INDIA INTEGRATED HQ  OF MOD ARMY
24. `928d53398c7716f84ff7c1ee867f469152bcdf79847511bab62a5e6e8f9f6698` - LA.APP./18/2016 of MAHIPAL (DECEASED) THR LRS Vs UNION OF INDIA & ANR
25. `38bd54ea27ee36969e80a3ca0661a68cbeb1e7fdec46eb6cdef31e27519cb74e` - LA.APP./316/2010 of RAMESH DECD THR LRS & ORS Vs UNION OF INDIA & ORS
26. `268ee3d706eadcd48f7db0029c28259c248a6114325ab8533156b06f8bdd92a0` - O.M.P. (COMM)/151/2024 of DAULAT RAM BRAKE MFG CO Vs UNION OF INDIA (THROUGH MINISTRY OF RAILWAYS) FOR NORTHERN RAILWAYS (NR) & ORS.
27. `e04a2422b7927c2d39b0ccea511a6afebd9c8a36593d7c12fc91c19c29fdf201` - W.P.(C)/13219/2025 of UNION OF INDIA & ORS. Vs EX HAV BIRENDRA KUMAR SINGH
28. `fb634cc630f8c4e473c9723af855a3d783a3739ec79b37bd6fd9b052cc95ba2b` - W.P.(C)/14312/2025 of UNION OF INDIA & ORS. Vs WG CDR RAJ RANJAN PATNAIK (RETD)(DECEASED) THROUGH LR SMT. CHAMPA THAKUR
29. `b1aa2d028bf8282d81fd8262c0b73e6a356f12932f36970641016be42ebf4c6e` - W.P.(C)/274/2023 of AVANTHA HOLDINGS LIMITED & ANR. Vs UNION OF INDIA & ORS.
30. `30cf7d583e0151f35e3e05a5c25dad6df9388ac60b206e203de419e294a25574` - W.P.(C)/3447/2025 of UNION OF INDIA & ORS. Vs WG CDR KAMESHWAR PRASAD MISHRA RETD
31. `d992ac2bb73a90d1e2cc1c11a60e53faae290301ad851d94708b79fe43842826` - W.P.(C)/3631/2022 of ANUPAM BHANDARI  Vs  UNION OF INDIA  & ORS.
32. `ed1344e0d571e662cf43379a3ef3297832c388fbfe685360c7b9993ef59d368c` - W.P.(C)/792/2025 of CISS SERVICES LTD Vs UNION OF INDIA  & ORS.
33. `f841d3fb6761bd279293822254d0c66000262379a1c9f381a2a507e554b7321c` - W.P.(C)/800/2025 of CISS SERVICES LTD Vs UNION OF INDIA  & ORS.
34. `8189c602ff49bd414c6b33b983fb98070bedc41f9a85338218652ae64db28154` - W.P.(C)/9615/2026 of TARUN KUMAR TRIPATHI Vs UNION OF INDIA  AND ORS

## 4. HEAD evidence (one request per URL, 2026-12-07T23:33-23:34Z, all to the recorded mirror host)

Every ETag below is a single-part S3 ETag and equals the MD5 of the preserved bytes (`md5` in the register). Every Content-Length equals the recorded byte count. Mirror URL prefix: `https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/`.

| # | Recorded source_url (all on the mirror host) | Retrieved | HEAD time (UTC) | Content-Length | ETag | Last-Modified |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010029062025_1_2025-08-05.pdf` | 2026-11-21T17:44:02+00:00 | 2026-12-07T23:33:12+00:00 | 860,056 | `ff1498db528e099c0b629058fb69011c` | Sun, 22 Feb 2026 10:51:09 GMT |
| 2 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010490312025_1_2025-07-25.pdf` | 2026-11-21T17:44:49+00:00 | 2026-12-07T23:33:14+00:00 | 257,704 | `82dcadfa26adf41e6ee1758d08c4469b` | Sun, 22 Feb 2026 10:54:20 GMT |
| 3 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010513192025_1_2025-07-31.pdf` | 2026-11-21T17:44:31+00:00 | 2026-12-07T23:33:16+00:00 | 999,304 | `fce5b6a23d47a721ae3b916d845123c3` | Sun, 22 Feb 2026 10:54:26 GMT |
| 4 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010513232025_1_2025-07-31.pdf` | 2026-11-21T17:45:36+00:00 | 2026-12-07T23:33:18+00:00 | 540,608 | `374f7868302725ab0ba9b3204d54602c` | Sun, 22 Feb 2026 10:54:26 GMT |
| 5 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010513972025_1_2025-07-31.pdf` | 2026-11-21T17:45:52+00:00 | 2026-12-07T23:33:20+00:00 | 1,245,032 | `c5a621064e6704b34badff0743408f80` | Sun, 22 Feb 2026 10:54:26 GMT |
| 6 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010522202025_1_2025-08-01.pdf` | 2026-11-21T17:44:13+00:00 | 2026-12-07T23:33:22+00:00 | 241,666 | `08072522a4f24a7b57145858d43bc412` | Sun, 22 Feb 2026 10:54:28 GMT |
| 7 | `…/year=2025/court=7_26/bench=dhcdb/DLHC011044222024_1_2025-08-05.pdf` | 2026-11-21T17:44:22+00:00 | 2026-12-07T23:33:24+00:00 | 671,690 | `0fb3efa0736bff5b90f35e7cd6782e56` | Sun, 22 Feb 2026 10:55:55 GMT |
| 8 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010633642025_1_2025-09-01.pdf` | 2026-11-21T17:43:36+00:00 | 2026-12-07T23:33:26+00:00 | 788,410 | `dfb9cf777a6bdc17393cf538310fdfe5` | Sun, 22 Feb 2026 10:54:57 GMT |
| 9 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010634592025_1_2025-09-01.pdf` | 2026-11-21T17:44:31+00:00 | 2026-12-07T23:33:28+00:00 | 1,135,506 | `8ffc26df5dabbacef3ae121f4893428d` | Sun, 22 Feb 2026 10:54:57 GMT |
| 10 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010663582025_1_2025-09-24.pdf` | 2026-11-21T17:43:53+00:00 | 2026-12-07T23:33:30+00:00 | 53,274 | `3c6840834fd59e1a0260da1dc6d65e3d` | Sun, 22 Feb 2026 10:55:04 GMT |
| 11 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010050772025_1_2025-08-05.pdf` | 2026-11-21T17:45:44+00:00 | 2026-12-07T23:33:32+00:00 | 393,194 | `a041ea761562168ccb1c926c5097dacf` | Sun, 22 Feb 2026 10:51:18 GMT |
| 12 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010732812025_1_2025-09-25.pdf` | 2026-11-21T17:43:53+00:00 | 2026-12-07T23:33:34+00:00 | 196,584 | `daa4479f2e4cf30af303e03753c7dacb` | Sun, 22 Feb 2026 10:55:18 GMT |
| 13 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010881022024_1_2025-07-17.pdf` | 2026-11-21T17:45:36+00:00 | 2026-12-07T23:33:36+00:00 | 1,048,576 | `80376c385f9c792d86838308ba666212` | Sun, 22 Feb 2026 10:55:35 GMT |
| 14 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010071512025_1_2025-08-05.pdf` | 2026-11-21T17:45:52+00:00 | 2026-12-07T23:33:38+00:00 | 802,816 | `81ae8500ca3bc8c50c60dd07baa950cf` | Sun, 22 Feb 2026 10:51:27 GMT |
| 15 | `…/year=2025/court=7_26/bench=dhcdb/DLHC011067402024_1_2025-08-05.pdf` | 2026-11-21T17:43:45+00:00 | 2026-12-07T23:33:40+00:00 | 1,519,616 | `e2cb7256e58188a98c9b29f76bf05627` | Sun, 22 Feb 2026 10:55:56 GMT |
| 16 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010076222025_1_2025-08-05.pdf` | 2026-11-21T17:43:07+00:00 | 2026-12-07T23:33:42+00:00 | 1,445,888 | `bc94b236307e6b2e5c31ad491c7f7499` | Sun, 22 Feb 2026 10:51:29 GMT |
| 17 | `…/year=2025/court=7_26/bench=dhcdb/DLHC011080072024_1_2025-07-17.pdf` | 2026-11-21T17:44:49+00:00 | 2026-12-07T23:33:44+00:00 | 524,288 | `fb9b79efa37c050efef755424836597a` | Sun, 22 Feb 2026 10:55:56 GMT |
| 18 | `…/year=2025/court=7_26/bench=dhcdb/DLHC011098562024_1_2025-07-17.pdf` | 2026-11-21T17:44:22+00:00 | 2026-12-07T23:33:46+00:00 | 720,896 | `250ef3c223797bf52071fa4672c0e6dc` | Sun, 22 Feb 2026 10:55:57 GMT |
| 19 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010148212025_1_2025-08-07.pdf` | 2026-11-21T17:44:31+00:00 | 2026-12-07T23:33:48+00:00 | 466,944 | `b7090e849d54630fb5986494e30b7a22` | Sun, 22 Feb 2026 10:52:03 GMT |
| 20 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010111202022_1_2025-08-27.pdf` | 2026-11-21T17:43:53+00:00 | 2026-12-07T23:33:50+00:00 | 745,384 | `e3ae551ee8ff02244197872ed0fb31d7` | Sun, 22 Feb 2026 10:51:45 GMT |
| 21 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010329542025_1_2025-08-28.pdf` | 2026-11-22T04:56:20+00:00 | 2026-12-07T23:33:52+00:00 | 217,088 | `2322b4ce38d1bc012f33353bdd784716` | Sun, 22 Feb 2026 10:53:20 GMT |
| 22 | `…/year=2025/court=7_26/bench=dhcdb/DLHC011027202024_1_2025-08-05.pdf` | 2026-11-21T17:45:52+00:00 | 2026-12-07T23:33:54+00:00 | 917,504 | `f0a473df6a94c773be0d3dadcff3e29d` | Sun, 22 Feb 2026 10:55:54 GMT |
| 23 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010522572025_1_2025-09-19.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:33:56+00:00 | 40,960 | `481168a602199e44b4bae7edf9687436` | Sun, 22 Feb 2026 10:54:28 GMT |
| 24 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010097512016_1_2025-09-26.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:33:58+00:00 | 270,304 | `4e8db187292385e65831b0e5c6bd26e1` | Sun, 22 Feb 2026 10:51:39 GMT |
| 25 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010467072010_1_2025-09-26.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:34:00+00:00 | 237,544 | `25f23b1e63e2bc52445ff7ea58afebd7` | Sun, 22 Feb 2026 10:54:12 GMT |
| 26 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010180002024_1_2025-07-31.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:34:02+00:00 | 262,144 | `eaf5acd790fe9aa9e6b2231b9f60dd90` | Sun, 22 Feb 2026 10:52:18 GMT |
| 27 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010623652025_1_2025-09-16.pdf` | 2026-11-21T17:43:07+00:00 | 2026-12-07T23:34:04+00:00 | 114,680 | `03ab15936b3e7cb9ea2e430aaba24faa` | Sun, 22 Feb 2026 10:54:55 GMT |
| 28 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010688322025_1_2025-09-16.pdf` | 2026-11-21T17:43:16+00:00 | 2026-12-07T23:34:06+00:00 | 57,344 | `7b104deba8a7cac8e2d859e562d15a99` | Sun, 22 Feb 2026 10:55:09 GMT |
| 29 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010004012023_1_2025-09-08.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:34:08+00:00 | 32,768 | `fbaec40f4ccb992feab6ba743ba89526` | Sun, 22 Feb 2026 10:50:55 GMT |
| 30 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010142802025_1_2025-08-07.pdf` | 2026-11-21T17:44:22+00:00 | 2026-12-07T23:34:10+00:00 | 188,400 | `41668a5a62b53b36c955f2049e1ae986` | Sun, 22 Feb 2026 10:52:00 GMT |
| 31 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010089442022_1_2025-08-27.pdf` | 2026-11-21T17:44:49+00:00 | 2026-12-07T23:34:12+00:00 | 217,088 | `934be1acc01ad128aa2cc30f2b64e17a` | Sun, 22 Feb 2026 10:51:35 GMT |
| 32 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010019982025_1_2025-08-01.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:34:14+00:00 | 32,768 | `28c8d3a972cf9c17f8f4048faaa73819` | Sun, 22 Feb 2026 10:51:04 GMT |
| 33 | `…/year=2025/court=7_26/bench=dhcdb/DLHC010020062025_1_2025-08-01.pdf` | 2026-11-22T03:25:25+00:00 | 2026-12-07T23:34:16+00:00 | 35,866 | `5c12e3b9ae0509a62a9d6402f7602fa0` | Wed, 29 Apr 2026 05:18:15 GMT |
| 34 | `…/year=2026/court=7_26/bench=dhcdb/DLHC010306612026_1_2026-08-25.pdf` | 2026-11-21T17:41:13+00:00 | 2026-12-07T23:34:18+00:00 | 941,968 | `c4f710ea4bc1c543aebe87b6a371e715` | Mon, 31 Aug 2026 08:28:20 GMT |

## 5. RECOVERED_IN_CORPUS: the verified complete copies (9 originals)

| Complete copy (sha256) | Bytes | F-2 / PDFium | Truncated originals that are strict byte prefixes of it | Served in the bundle under |
| --- | --- | --- | --- | --- |
| `ce55eaab30f497c4d5e55f8af4d6f074ddca2789971d438a2467c772ae541e06` | 1,687,604 (= `/ByteRange` total of every prefix) | COMPLETE_TAIL, 17 pages | #1 W.P.(C) 1019/2025, #7 1279/2025, #11 1472/2025, #14 1885/2025, #15 1907/2025, #16 2011/2025, #22 990/2025 (all 2025-08-05) | 6 doc_ids, all `completeness NOT_CHECKED`, issue_date 2025-08-05 (e.g. `hc-delhi-2025-w-p-c-13731-2024-…`, `…-2524-2025-…`, `…-2732-2025-…`) |
| `e1eafb46003e5324578fe7f60d20008d799b11852d7a60388ad5d2e29d8d8eba` | 1,806,406 (= `/ByteRange` total) | COMPLETE_TAIL, 35 pages | #13 W.P.(C) 16646/2024, #18 3004/2025 (both 2025-07-17) | 31 doc_ids, issue_date 2025-07-17 (e.g. `hc-delhi-2025-w-p-c-11561-2024-…`, `…-116-2025-…`, `…-13008-2024-…`) |

How identity was established:

- **From text, not filenames.** Each target's own case number appears in the text of the complete copy's documents,
  on the common judgment's cover listing (for example "+ W.P.(C) 1019/2025, CM APPL. 5057/2025" and
  "+ W.P.(C) 3004/2025 & CM APPL. 14179/2025").
- **Same order date.** The complete copy's documents carry the same order date in their metadata.
- **Byte prefix.** Each target is a strict byte prefix of the complete copy.
- **Page text.** All 17 (or 35) pages' PDFium text is equal.

This confirms F-2's "9 of 22".

## 6. Groupings among the 25 OFFICIAL_SOURCE_MANUAL originals (no complete copy anywhere in the corpus)

| Group | Originals | Evidence | Status |
| --- | --- | --- | --- |
| W.P.(C) 3631/2022 & 4596/2022, 2025-08-27 (common judgment) | #31 (dropped, 217,088 bytes), #20 (flagged, 745,384 bytes) | #31 is a strict byte prefix of #20. Each case number appears on the other's cover text ("+ W.P.(C) 3631/2022 ANUPAM BHANDARI", "+ W.P.(C) 4596/2022 NIDHI PARIHAR"). Same date | Both truncated; #20's `/ByteRange` gives a complete size of 1,669,025 bytes. One official copy covers both |
| W.P.(C) 792/2025 & 800/2025, 2025-08-01 (common judgment, per DHC7) | #32 (32,768 bytes), #33 (35,866 bytes) | #32 is a strict byte prefix of #33. Same date. The OCR text is too poor to confirm the case numbers | Both truncated (no `%%EOF`). One official copy covers both |
| LA.APP. 59/2017 & connected, 2025-09-26 (common judgment, per DHC7) | #25 LA.APP. 316/2010 (237,544 bytes), #24 LA.APP. 18/2016 (270,304 bytes) | #25 is a strict byte prefix of #24. Same date and 171 pages by metadata. The OCR text is too poor to confirm the case numbers | Both truncated. Five more connected rows dated 2025-09-26 (LA.APP. 230/2022, 256/2017, 4/2019, 72/2016, 85/2015) have metadata only: their originals are **not in the HF tree at revision `2a9eeef4`**. Their recorded sizes are 65,528, 319,456, 16,384, 176,128 and 16,384 bytes, so none can be verified |

The other 19 originals have no other copy of any kind in the corpus.

## 7. Owner actions

1. **Manual acquisition from the official source (25 originals, 22 judgments).**
   - **Why the owner.** The mirror holds only truncated copies (section 1). The Delhi High Court and eCourts judgment
     searches are CAPTCHA-gated per project records and are not on the crawler allow-list. Acquisition is therefore
     an owner action. It must not be automated, and no CAPTCHA may be bypassed.
   - **Where.** For each judgment below, open `https://delhihighcourt.nic.in/` (judgment search by case type, number
     and year, or by CNR) or `https://hcservices.ecourts.gov.in/` (CNR search), or `https://judgments.ecourts.gov.in/`.
     Download the signed PDF of the order dated as shown.
   - **Acceptance checks for each download:**
     - it passes the F-2 rule (COMPLETE_TAIL) and opens in PDFium;
     - the cover shows the case number and date;
     - where a `/ByteRange` total is listed, the file size should equal it, and the corpus copy should be a byte
       prefix of the official copy. If the official copy is not byte-identical, the page text must agree for the
       pages the corpus copy holds.
   - **Ingesting.** Preserve each download as a new original, with the official URL and retrieval date as provenance
     and the old sha256 kept as an alias. Never overwrite an original. This follows the HF governance standing
     instruction.

   Military matters by metadata (service rank or AFT link; higher priority):

   | Judgment (Delhi HC) | CNR | Order date | Covers register # | Complete size from `/ByteRange` |
   | --- | --- | --- | --- | --- |
   | W.P.(C) 10779/2025, UoI v. Ex Cpl Dilip Kumar Roy | DLHC010490312025 | 25-07-2025 | 2 | 1,367,722 |
   | W.P.(C) 11223/2025, Maj Nupur Shekhwat v. UoI | DLHC010513192025 | 31-07-2025 | 3 | 1,491,245 |
   | W.P.(C) 11227/2025, UoI v. Ex Sep Kartar Singh | DLHC010513232025 | 31-07-2025 | 4 | 1,622,493 |
   | W.P.(C) 11300/2025, UoI v. Ex PO EL P Raj Kumar Sah | DLHC010513972025 | 31-07-2025 | 5 | 1,622,746 |
   | W.P.(C) 11442/2025, UoI v. Col Mukesh Kumar Khattar (Retd) | DLHC010522202025 | 01-08-2025 | 6 | 1,535,623 |
   | W.P.(C) 13403/2025, UoI v. Lt Col Devendra Singh (Retd) | DLHC010633642025 | 01-09-2025 | 8 | 1,372,932 |
   | W.P.(C) 13409/2025, UoI v. Capt TS Ashish Chopra (Retd) | DLHC010634592025 | 01-09-2025 | 9 | 1,618,564 |
   | W.P.(C) 14906/2025, UoI v. Ex Hav Padam Singh Rajput | DLHC010732812025 | 25-09-2025 | 12 | 1,377,128 |
   | W.P.(C) 2318/2025, UoI v. Ex Sub Rajender Singh | DLHC011080072024 | 17-07-2025 | 17 | 1,614,550 |
   | W.P.(C) 3525/2025, UoI v. MWO (HFL) Manoj Kumar Singh (Retd) | DLHC010148212025 | 07-08-2025 | 19 | 1,632,046 |
   | W.P.(C) 7153/2025, Maj Gen Devendra Arora (Retd) v. UoI | DLHC010329542025 | 28-08-2025 | 21 | 1,474,649 |
   | W.P.(C) 13219/2025, UoI v. Ex Hav Birendra Kumar Singh (AFT disability pension, DHC7) | DLHC010623652025 | 16-09-2025 | 27 | - |
   | W.P.(C) 14312/2025, UoI v. Wg Cdr Raj Ranjan Patnaik (Retd) (deceased) through LR | DLHC010688322025 | 16-09-2025 | 28 | - |
   | W.P.(C) 3447/2025, UoI v. Wg Cdr Kameshwar Prasad Mishra (Retd) (AFT disability pension, DHC7) | DLHC010142802025 | 07-08-2025 | 30 | - |

   Undetermined from metadata (relevance by item review, per the owner's 2026-12-06 rule; not decided here):

   | Judgment (Delhi HC) | CNR | Order date | Covers register # | Complete size from `/ByteRange` |
   | --- | --- | --- | --- | --- |
   | W.P.(C) 13815/2025, Jashvir Singh v. UoI | DLHC010663582025 | 24-09-2025 | 10 | 1,346,828 |
   | W.P.(C) 3631/2022 & 4596/2022 (common judgment; Anupam Bhandari / Nidhi Parihar v. UoI; the cover text lists counsel for the Army) | DLHC010089442022, DLHC010111202022 | 27-08-2025 | 31, 20 | 1,669,025 |
   | W.P.(C) 9615/2026, Tarun Kumar Tripathi v. UoI | DLHC010306612026 | 25-08-2026 | 34 | - |
   | ARB.P. 1129/2025, Indo Auto Tech Ltd v. Govt of India, Integrated HQ of MoD (Army) | DLHC010522572025 | 19-09-2025 | 23 | - |
   | LA.APP. 59/2017 & connected (common judgment; includes LA.APP. 18/2016 and 316/2010) | DLHC010097512016, DLHC010467072010 | 26-09-2025 | 24, 25 (and the five metadata-only connected rows) | - |
   | O.M.P. (COMM) 151/2024, Daulat Ram Brake Mfg Co v. UoI (Railways) | DLHC010180002024 | 31-07-2025 | 26 | - |
   | W.P.(C) 274/2023, Avantha Holdings Ltd v. UoI | DLHC010004012023 | 08-09-2025 | 29 | - |
   | W.P.(C) 792/2025 & 800/2025 (common judgment), CISS Services Ltd v. UoI | DLHC010019982025, DLHC010020062025 | 01-08-2025 | 32, 33 | - |

2. **Item-review decision for the 9 RECOVERED_IN_CORPUS originals.** Record each of the 9 as an alternate (truncated)
   copy of `ce55eaab…` or `e1eafb46…` in the next release, or serve the complete copy for those doc_ids. No download
   is needed. This is an item-review or release decision, not a build rule, and nothing was changed here.
3. **No governed mirror fetch is needed.** No mirror object has changed (0 MIRROR_CHANGED). Re-fetching the mirror
   URLs would only return the bytes already preserved.

## 8. Consistency with F2 and DHC7

- **F2 is confirmed.**
  - Exactly 9 of the 22 are strict prefixes of the two complete copies F2 named (7 of `ce55eaab…`, 2 of `e1eafb46…`).
  - The other 13 have no complete copy in the corpus.
  - Every `/ByteRange` total and page count matches F2's table.
  - One detail: F2 counted 13 re-acquisitions. Two of those 13, #20 and the dropped #31, are one common judgment.
- **DHC7's inference is confirmed by HEAD, and extended.**
  - DHC7 inferred that the truncation is in the mirror's stored objects. The HEAD evidence confirms this for all 7 of
    its rows, the other 5 dropped rows, and all 22 flagged rows: the S3 ETag equals the MD5 of the preserved bytes,
    and the length is unchanged.
  - DHC7's same-judgment pairs are confirmed as strict byte prefixes: LA.APP. 316/2010 of LA.APP. 18/2016, and
    W.P.(C) 792/2025 of 800/2025.
- **No contradiction was found.** These refinements go beyond DHC7:
  - **W.P.(C) 3631/2022.** This is one of the 5 dropped rows DHC7 did not examine. Its copy is a byte prefix of the
    flagged W.P.(C) 4596/2022 copy, which is itself truncated, so a common judgment links a dropped row to a flagged
    one.
  - **The five connected LA.APP. rows.** DHC7 described them as "not cached locally". More precisely, their originals
    are absent from the HF tree at revision `2a9eeef4` (only `data/meta` exists), so no cache could hold them.
  - **F2 #20 relevance.** F2 recorded Nidhi Parihar v. UoI as "undetermined" from metadata. The common-judgment cover
    text lists counsel for the Army. Relevance is still left to item review.

## 9. Limits

- The CAPTCHA and login status of the official portals is taken from project records. It was not re-checked, because
  no request was sent to any host other than the recorded mirror URLs.
- The OCR text of the dropped LA.APP. and W.P.(C) 792/800 copies is too poor to confirm case numbers from text. Those
  groupings rest on strict byte prefixes, the same date and DHC7's earlier reading.
- No legal relevance, authenticity or temporal-validity judgment is made here.
