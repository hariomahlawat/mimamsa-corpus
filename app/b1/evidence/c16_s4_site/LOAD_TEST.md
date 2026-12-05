# C16 S4 (CG-1): development load test — REAL-SAMPLE

**DEVELOPMENT LOAD TEST. Not acceptance, not a capacity claim for any production or target host.** Level: **REAL-SAMPLE**
(the real 290-document sample site, generation `R13-b1-sample-20261126-4b31855f`), on the shared development host.
Data: [`load-test-real-sample.json`](load-test-real-sample.json). Harness: `app/b1/bench/load_test.py` (extends the
PR #80 pool probe `app/b1/bench/pool_probe.py`).

## Set-up

| Item | Value |
| --- | --- |
| Commit | service built from `69126629` (this branch: S4-08 and the pooling switch, off); harness as committed in `8243f988` (the graph-resolve selection was the final form for the measured run) |
| Service | `Mimamsa.Web` Release, default mode (activation off), test mode via `app/b1/tests/b1server.py` (seeded test reader only), `Mimamsa:Search:Engine=memory`, hybrid off (the first full knowledge release is lexical-only), `Mimamsa__Diagnostics__Enabled=true` for `/api/diag/memory` |
| Database | disposable `c16s4site_lt_real` on 127.0.0.1:55499, Npgsql `Maximum Pool Size=100`, dropped after the run |
| Host | shared Windows 11 Home, 12 logical CPUs, 15.8 GB RAM; service **and** load generator together at below-normal priority with affinity 6 of 12 CPUs; other work running (host CPU about 37 % before the run, 63 % after; about 3 GB RAM free) |
| Profiles | 1, 10 and 25 concurrent users; 10 s warm-up then 60 s measured per profile |
| Users | closed loop, **no think time**: each user sends its next request as soon as the last returns. The 25-user profile is therefore a saturation profile of this host, not a model of 25 readers |
| Mix (weights) | search 40, document text 20, citation 15, graph 10 (70 % `/api/graph/node` depth 1 limit 100, 30 % `/api/graph/resolve`), statutes 10 (50 % `/api/statutes`, 50 % `/api/documents/{statute}/sections`), sign-in 5 (each user also signs in at start) |
| Catalogue (untimed discovery) | 140 search hits over 40 documents, 64 statutes, 49 graph nodes; generic legal query phrases only; nothing of the responses is stored |

## Results (latency of successful responses, ms)

| Users | Requests | Throughput (req/s) | p50 | p95 | p99 | max | Errors | Pool errors | Working set max (MB) | Managed heap max (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 9,819 | 163.6 | 2.5 | 37.6 | 57.3 | 340.4 | 0 | 0 | 653.4 | 473.6 |
| 10 | 30,533 | 508.9 | 10.4 | 103.5 | 163.1 | 515.1 | 0 | 0 | 654.1 | 502.0 |
| 25 | 33,144 | 552.1 | 32.8 | 132.5 | 219.4 | 770.2 | 0 | 0 | 678.6 | 508.0 |

Per operation, p50 / p95 / p99 (ms):

| Operation | 1 user | 10 users | 25 users |
| --- | --- | --- | --- |
| search | 4.5 / 10.0 / 21.1 | 14.7 / 39.0 / 67.3 | 41.2 / 98.4 / 136.7 |
| document text (5-page window) | 1.4 / 1.9 / 2.2 | 5.6 / 19.0 / 37.3 | 22.9 / 62.1 / 95.7 |
| citation | 1.3 / 1.8 / 2.0 | 5.0 / 17.8 / 33.1 | 21.7 / 58.2 / 95.4 |
| graph | 4.7 / 16.7 / 21.4 | 14.7 / 49.9 / 73.3 | 38.3 / 108.1 / 156.3 |
| statutes | 1.6 / 4.1 / 6.1 | 6.5 / 22.4 / 45.1 | 24.1 / 62.7 / 98.5 |
| sign-in | 49.1 / 67.8 / 83.0 | 128.1 / 221.8 / 300.5 | 158.2 / 322.7 / 525.6 |

- **Errors:** 0 in every profile (no non-200 response in the measured windows).
- **Pool errors:** 0 responses naming the Npgsql pool; 0 pool, error or exception lines in the service log.
- **Memory:** working set 591–679 MB across the run, managed heap ≤ 508 MB, 5–7 gen-2 collections per minute,
  ≤ 36 threads.
- Throughput flattens between 10 and 25 users (509 → 552 req/s) while p50 triples: the service is CPU-bound on its six
  below-normal CPUs, shared with the load generator. Sign-in is the slowest operation by design (password hashing).

## SYNTHETIC (10,000-document site): not run

`E:\Mimamsa-Data\syn` holds only the 14-document SYN fixture site; the 10,000-document synthetic scale site (C14
`build_scale_site.py`) is no longer on the host (`E:\Mimamsa-Data\bench` is empty). Rebuilding it needs about 2 GB of
vault plus import working space and about 10 minutes, on a volume with about 10 GB free that Codex OCR also writes to,
so it was not rebuilt in this window. Open item: rerun `load_test.py --label SYNTHETIC` against a rebuilt 10k site (or
the S4-03 full release, labelled FULL-CORPUS) in an agreed window.

## Limits

- One shared, loaded host; service and load generator compete for the same six CPUs. Figures are upper bounds for this
  host under this load, not properties of the application.
- Default mode only (activation off). Activation-mode serving (response boundary on every surface, journal pin) and the
  disk engine (`Mimamsa:Search:Engine=disk`) were not load-tested here.
- Closed loop without think time; no ramp-up model, no long-soak run.

## Reproduce

```
python -I app/b1/tests/b1server.py --site <sample site> --db "<disposable dsn; Maximum Pool Size=100>" --port 5881 --log <svc.log> -- \
    python -I app/b1/bench/load_test.py --label REAL-SAMPLE --profiles 1,10,25 --seconds 60 --warmup 10 --service-log <svc.log> --out <result.json>
```
with `Mimamsa__Diagnostics__Enabled=true` in the service environment, below-normal priority and at most half the CPUs.
