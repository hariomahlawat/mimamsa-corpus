# Calibration of the sampled checks on the full library

**Proposals only; no contract value changed.** Every value stays `UNCALIBRATED` and production keeps refusing until the owner decides.
Method, fixed before the measurements: `docs/architecture/c16/CALIBRATION_METHOD_R11.md`.

| | |
| --- | --- |
| Library | R16-mkr3d-exp-18g-20261224-277ce6f4 (5,168 documents; experimental, not a production library) |
| Computer | the development computer: Intel64 Family 6 Model 165, 12 logical processors, Windows 10.0.26200 |
| Harness | `C16Calibration --full`; see "Which code made which result" |
| Date | 25 December 2026 |

**This is not the target computer.** The owner's decision of 5 December 2026 asks for full scale and the target computer. The second half is open.

## 1. Sample sizes
The sample is shared equally between the document types. The largest type, judgments, is therefore the weakest.

| | Population | Earlier proposal: 460 | For 0.99 in every type |
| --- | ---: | --- | ---: |
| Word index | 5,163 | finds a 1% fault in judgments in 0.87 of 200 draws | 989 (0.995 of 200 draws) |
| Graph | 5,168 | 0.745 of 200 draws | 994 (0.99 of 200 draws) |

The proposal of 460 from November does not reach its stated aim and is withdrawn.

## 2. Graph
| | Result |
| --- | --- |
| False alarms on the clean library | 0 of 100 runs at 64 documents, 0 of 5 at 994, 0 of 2 with everything |
| Planted faults found | 100 of 100 (five kinds, 20 each) |
| Checking everything | 6.5 seconds; peak memory of the whole study 2,820 MB |

**Recommendation:** check every document. No sample is needed.

## 3. Word index
| | Result |
| --- | --- |
| False alarms on the clean library | 0 of 30 runs at 64 documents, 0 at 989 (3 runs), 0 with everything (1 run before the rule below was added, 1 run with it) |
| Dropped, shifted or wrongly counted entries, sample of 64 containing the faulty document | 60 of 60 found |
| **Entries that should not be there**, same sample | **8 of 20 found** |
| Checking everything, with 459 queries | 67 seconds before the rule was added, 44 with it (a less busy computer); peak memory 1,990 MB |

**The miss.** The sampled check goes from the text to the index: it looks up the words the sampled documents contain. An entry for a word the
document does not contain is noticed only when that word is looked up for another reason. The complete check now also compares every word's count,
and names a word that no document contains. Under the complete check **20 of 20** are found.

**Recommendation:** check every document. A sample alone, of any size, is not recommended for this file.

## 4. Meaning vectors
Every one of the 15,476 texts of the library was computed again with the pinned model and compared with the stored vector (largest
difference in any of the 1,024 numbers of a vector). Tolerance in the contract: 1e-4. It is not changed here.

| Condition | Texts | Identical to the last bit | Largest difference |
| --- | ---: | ---: | ---: |
| One text at a time, 6 threads, library order | 15,476 | **15,476** | 0 |
| One text at a time, 4 threads, shuffled order (stopped at 4,000) | 4,000 | **4,000** | 0 |
| Control: the evaluated vectors, computed in batches | 15,476 | 1 | 0.038 (median 0.019) |
| Control: each text compared with another text's vector | 15,476 | 0 | 0.171 (median 0.082) |

**The cause of the discrepancy** is how the model file stores its numbers. It is an 8-bit version of the search model (`model_int8.onnx`)
with 96 steps (`DynamicQuantizeLinear`) that set the number scale from the smallest and largest value of everything computed
together. The other texts in a batch therefore change a text's vector. Tested on 24 groups:

| Computed together | Texts | Identical to the text alone | Median difference |
| --- | ---: | ---: | ---: |
| The same text alone, twice | 96 | 96 | 0 |
| 16 copies of one text | 24 | 24 | 0 |
| 16 different texts **of equal length** (no padding) | 384 | 0 | 0.019 |
| One text with the 15 longest | 24 | 0 | 0.020 |
| One text with one long neighbour | 24 | 0 | 0.018 |
| The same batch, twice | 384 | 384 (to its first run) | 0 |

It is not padding, as was assumed before this test, nor chance, the library or the text.

**The evaluated vectors can be checked after all.** Their batches were reconstructed in full from the libraries the file was built over
(961 batches of the first library, 10 of the 155 texts added next, one single text: 15,522 of 15,522 vectors). Repeating whole batches
gives the stored vectors to the last bit:

| Condition | Batches | Vectors | Identical | Largest difference |
| --- | ---: | ---: | ---: | ---: |
| Random batches, 6 threads | 40 | 640 | **640** | 0 |
| **All** batches, 4 threads, shuffled order | 971 | 15,521 | **15,521** | 0 |
| The one text made alone, 6 threads | 1 | 1 | **1** | 0 |
| Control: the first text of 200 of these batches, alone | 200 | 200 | 0 | 0.033 (median 0.019) |

A site can therefore check the approved vectors if the release also carries the list of batches (pull request 211, optional; the
tolerance stays 1e-4, search does not change). On the real library the site's own check, sampling 20 texts, compared 319 vectors with
difference 0 in 165 s; a check of every batch takes about an hour on an otherwise idle computer (estimate from the time per batch).

**What this settles, and what not.** On this computer a sampled check with the present tolerance raises no false alarm and refuses a
vector that belongs to another text, for single-text vectors and, with the list of batches, for the evaluated ones. Another processor
may round differently: that is for the second computer. The single-text vectors were **not** accepted for search (owner, 24 December:
no exception); with the list of batches they are no longer needed for checking.

## 5. Which code made which result
The `commit` field in the result files is the commit checked out at the time, 95238c56. That commit holds the method only: the harness was
run from the working folder and committed afterwards. The table goes by the times of the files; it was not recorded separately.

| Result file (`full_…`) | Written | First commit that holds the code |
| --- | --- | --- |
| `sample_sizes`, `graph`, `word_index_clean`, `word_index_everything` | 00:12 to 00:33 | 93172dd5 (00:31) |
| `word_index_planted_sample` | 00:53 | 93172dd5 |
| `word_index_planted_everything` | 01:17 | 1155a793 (00:58), with the rule that names a word no document contains |
| `vectors_single_6_threads`, `vectors_causes` | 02:25, 02:32 | 71646293 (03:03) at the latest |
| `vectors_groups` | 03:52 | 71646293 |

The run with 4 threads that was stopped at 4,000 texts wrote no result file; its figure comes from the log.
The clean run with the new rule, `word_index_everything_new_rule`, was made at 05:59 from a57048f3, committed code.
