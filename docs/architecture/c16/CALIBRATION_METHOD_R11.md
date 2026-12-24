# Calibration of the sampled checks: method for R1.1

**Written before any measurement on the full library (25 December 2026).** It fixes what is measured, how a value is derived and which result
leads to which recommendation. It approves nothing: every contract value stays `UNCALIBRATED` until the owner decides, and production keeps refusing.
It adds to `CALIBRATION_EVIDENCE_PLAN.md` and corrects one derivation in the study of November 2026.

## 1. What a sampled check is for
Every file is compared with the signed inventory in full. A sampled check is for a fault made *before* signing: a builder that treats some documents
wrongly. Such a fault is systematic, and it often touches one kind of document only.

**Correction.** The earlier proposal (460 documents in total) detects a fault in 1% of *all* documents with probability 0.99. The sample is shared
equally between the document types, so a large type gets far fewer than 460. The measure here is therefore the weakest type, not the total.

## 2. Word index and graph (exact checks)
| Item | Fixed rule |
| --- | --- |
| Fault to be found | 1% of the documents of any one type; for a type with fewer than 100 documents, one document |
| Wanted | probability at least 0.99 in every type |
| Size by formula | the smallest total S whose equal shares reach, in every type, the hypergeometric size for that fault |
| All instead of a sample | recommended when the complete check takes at most 30 minutes and 4 GB of memory on the computer measured |
| Query check | Q queries find an engine fault that touches 1% of queries with probability 1 - 0.99^Q; measured at 32, 64, 256 and 459 |
| False alarms | an exact check has no tolerance: one false alarm on a clean library is a defect, not a calibration value |
| Detection once drawn | 20 faults of each kind, in documents that are in the sample; any miss is reported |

## 3. Meaning vectors (int8 model, one text at a time)
Measured as the largest difference in any one component between the stored vector and a fresh one.

| Item | Fixed rule |
| --- | --- |
| Population | every provision text of the library, not a sample |
| Conditions | same settings again; 1, 2, 4 and 6 threads; another order; a new process |
| Tolerance | 1e-4 is the standing ceiling and is not raised. A value is recommended only if every measured difference is at most one tenth of it |
| If any difference is larger | no value is recommended; the cause is named |
| Positive control | the vectors made in batches of 16 must fail; so must swapped vectors and another model's |
| Causes of batch differences | the same text alone, with neighbours of equal length (no padding), with longer neighbours (padding), and the same batch twice |

A value holds for one model file, one runtime build and one processor family. **Only a run on the second computer can show the last of these.**

## 4. What is reported
Every value with its host, commit, library and time; the misses and false alarms; the peak memory; and what was not measured.
Recommendations carry the words "proposal only; no contract value changed".
