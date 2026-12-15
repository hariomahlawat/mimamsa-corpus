# R1 P1 soak campaign: terminated, INCOMPLETE (2026-12-15)

**P1 outcome: INCOMPLETE.** It is neither passed nor failed. No P1 analysis was run, and none will be run on these data.

## What happened, in order

1. Soak 1, attempt 1, was launched at 02:51 under declaration r3 (`21018e4d`). App pin `c6180f0c`. Confirmed at 02:55.
2. At **06:18:05** the harness ended the soak itself with
   `abort_reason: "free RAM 3068 MiB < floor 3072 MiB before switch 203"`.
   That was after **203 of 480 samples** (about 3.4 h). The runner exited 1. At start the host had 5,882 MiB free;
   at the end, 5,515 MiB.
   - Under the declaration a harness abort is **not replaceable**, so P1 was already INCOMPLETE at this point.
   - The abort reflects free host memory, which includes other processes. It is not a measurement of the web
     process, and nothing is inferred from it about growth.
3. Shortly afterwards the owner directed: "Terminate the ongoing P1 soak gracefully now … Record P1 as
   intentionally terminated and INCOMPLETE … Cancel the remaining three scheduled soaks." No soak process was then
   running, so there was nothing to terminate. **Soaks 2–4 are cancelled.**
4. No further soak, statistical calibration or prolonged stress campaign will start without explicit owner
   authorisation.

## Preserved evidence

All files are kept and marked read-only. Nothing was deleted.

- `<SCRATCH>\\v3r2_p1_soak1_a1\\out\\*`: the 203 samples, the summary, the harness log and the counters.
- `<SCRATCH>\\p1run\\launch_soak1_a1\\*`: the launch log and the runner logs. Their hashes are in
  `launch_soak1_a1.SHA256SUMS`.

Output hashes:

```
034f9810d932c1136f60deeb076f9b5d54c9a294fc4f07a23a192425ed3eafcb *samples_Release_corpus_N480.jsonl
674c169a7f862d53f86fe9549603ea463f0056b948ccf637a24f497c13d132d9 *summary_Release_corpus_N480.json
9e7c0536861045fcb8ca8b6db1d87cbdfc8f1cca8a4a9898cf2a551c54e434b9 *harness_Release_corpus_N480.log
ec2b4252f164070c8e11dad439e35368e89076751f1ad166dc0ede390edc2144 *samples_Release_corpus_N480.csv
9f2cf9e8d5073fe51985c2e3ca93b960ce9b6eb5466586c0a8b4b6221e0be47f *counters_Release_corpus_N480.csv
```

## Status of the P1 requirement

The R1 P1 memory requirement stays **unqualified**. The P1a pilot findings (`ee9c618f`) remain the only evidence,
including the adverse outside-GC signal. Any future campaign needs owner authorisation and may reuse declaration r3.
