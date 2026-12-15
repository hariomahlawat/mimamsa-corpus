"""C16 Stage 4 (CG-1): DEVELOPMENT load test of the B1 web service. Not an acceptance test.

Extends the PR #80 pool probe (pool_probe.py) from one request type and 10 clients to concurrency profiles
(default 1, 10 and 25 simulated users) with a request mix that resembles a reader's session:

  sign_in   POST /api/login (each user signs in at the start and again on ~5% of iterations)
  search    GET  /api/search?q=...
  text      GET  /api/documents/{doc}/text?from=&to=           (a page window of a document seen in search results)
  citation  GET  /api/documents/{doc}/citation?page=&para=     (citation of a hit)
  graph     GET  /api/graph/resolve + /api/graph/node           (counted as one "graph" operation each)
  statutes  GET  /api/statutes, /api/documents/{statute}/sections

Users are closed-loop (no think time unless --think-ms), so the 25-user profile is a saturation profile on this host,
not a model of 25 real readers. For every profile the script reports, per operation and overall: count, p50/p95/p99
latency (ms) of successful responses, errors by status, connection-pool errors (5xx bodies and service-log lines that
name the Npgsql pool), and the service's memory sampled from /api/diag/memory (Mimamsa__Diagnostics__Enabled=true).

Run inside a disposable service (b1server.py test mode; seeded reader/admin test accounts only):

  python -I app/b1/tests/b1server.py --site <site> --db "<dsn>" --port 5881 --log <svc.log> -- \
      python -I app/b1/bench/load_test.py --label REAL-SAMPLE --profiles 1,10,25 --seconds 60 --warmup 10 \
          --service-log <svc.log> --out <result.json>

Writes numbers only: no document text, titles or query results are stored. Queries are fixed generic legal phrases.
"""
from __future__ import annotations

import argparse
import http.client
import json
import os
import random
import re
import sys
import threading
import time
import urllib.parse
from datetime import datetime, timezone

QUERIES = ["court martial", "disability pension", "s.69 Army Act", "summary of evidence", "invalided out of service",
           "desertion", "Armed Forces Tribunal jurisdiction", "release medical board", "field general court martial",
           "attributable to military service", "Section 125", "dismissal from service", "punishment", "limitation"]
MIX = [("search", 40), ("text", 20), ("citation", 15), ("graph", 10), ("statutes", 10), ("sign_in", 5)]
POOL_RE = re.compile(r"connection pool|pool has been exhausted|timeout while getting a connection|too many clients|"
                     r"remaining connection slots", re.IGNORECASE)


class Conn:
    def __init__(self, host: str, port: int):
        self.host, self.port, self.c, self.cookie = host, port, None, ""

    def call(self, method: str, path: str, body: dict | None = None) -> tuple[int | str, bytes]:
        for attempt in (0, 1):
            try:
                if self.c is None:
                    self.c = http.client.HTTPConnection(self.host, self.port, timeout=120)
                hdr = {"Cookie": self.cookie} if self.cookie else {}
                data = None
                if body is not None:
                    data = json.dumps(body)
                    hdr.update({"Content-Type": "application/json", "Origin": f"http://{self.host}:{self.port}"})
                self.c.request(method, path, data, hdr)
                r = self.c.getresponse()
                payload = r.read()
                if method == "POST" and path == "/api/login":
                    ck = "; ".join(h.split(";")[0] for k, h in r.getheaders() if k.lower() == "set-cookie")
                    if ck:
                        self.cookie = ck
                return r.status, payload
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError) as e:
                self.c = None
                if attempt:
                    return type(e).__name__, b""
            except Exception as e:  # timeouts and others: one attempt
                self.c = None
                return type(e).__name__, b""
        return "unreachable", b""

    def login(self) -> tuple[int | str, bytes]:
        return self.call("POST", "/api/login", {"username": "reader", "password": "reader-password-1"})


def discover(host: str, port: int) -> dict:
    """Untimed: collect document ids, (doc, page, para) hits, statute ids and graph node ids for the mix."""
    c = Conn(host, port)
    st, _ = c.login()
    if st != 200:
        sys.exit(f"sign-in failed during discovery: {st}")
    hits, docs = [], set()
    for q in QUERIES:
        st, b = c.call("GET", "/api/search?" + urllib.parse.urlencode({"q": q}))
        if st != 200:
            continue
        for p in (json.loads(b).get("passages") or [])[:10]:
            hits.append({"doc": p["doc_id"], "page": p.get("page") or 1, "para": p.get("paragraph_label")})
            docs.add(p["doc_id"])
    st, b = c.call("GET", "/api/statutes")
    statutes = [s["doc_id"] for s in (json.loads(b).get("statutes") or [])] if st == 200 else []
    nodes, resolvable = [], []
    for d in sorted(docs)[:40] + statutes[:10]:
        st, b = c.call("GET", "/api/graph/resolve?" + urllib.parse.urlencode({"doc": d}))
        if st == 200 and (nid := json.loads(b).get("node_id")):
            nodes.append(nid); resolvable.append(d)   # documents not in the graph answer 404 by design: not used
    return {"hits": hits, "docs": sorted(docs), "statutes": statutes, "graph_nodes": nodes, "graph_docs": resolvable}


def memory(host: str, port: int) -> dict | None:
    try:
        c = http.client.HTTPConnection(host, port, timeout=10)
        c.request("GET", "/api/diag/memory")
        r = c.getresponse()
        b = r.read()
        c.close()
        return json.loads(b) if r.status == 200 else None
    except Exception:
        return None


def pct(xs: list[float], f: float):
    if not xs:
        return None
    return round(xs[min(len(xs) - 1, int(f * len(xs)))], 1)


def summarise(lat: list[float]) -> dict:
    lat = sorted(lat)
    return {"ok": len(lat), "p50_ms": pct(lat, .50), "p95_ms": pct(lat, .95), "p99_ms": pct(lat, .99),
            "max_ms": round(lat[-1], 1) if lat else None}


def run_profile(host: str, port: int, users: int, seconds: float, warmup: float, think_ms: int, seed: int, cat: dict) -> dict:
    lock = threading.Lock()
    lat: dict[str, list[float]] = {op: [] for op, _ in MIX}
    errors: dict[str, dict[str, int]] = {op: {} for op, _ in MIX}
    pool_bodies = 0
    measuring = threading.Event()
    stop = threading.Event()
    ops = [op for op, _ in MIX]
    weights = [w for _, w in MIX]

    def record(op: str, t0: float, st, body: bytes):
        nonlocal pool_bodies
        ms = (time.perf_counter() - t0) * 1000
        if not measuring.is_set():
            return
        with lock:
            if st == 200:
                lat[op].append(ms)
            else:
                errors[op][str(st)] = errors[op].get(str(st), 0) + 1
                if isinstance(st, int) and st >= 500 and POOL_RE.search(body.decode("utf-8", "replace")):
                    pool_bodies += 1

    def worker(k: int):
        rnd = random.Random(seed * 1000 + k)
        c = Conn(host, port)
        t0 = time.perf_counter(); st, b = c.login(); record("sign_in", t0, st, b)
        while not stop.is_set():
            op = rnd.choices(ops, weights)[0]
            t0 = time.perf_counter()
            if op == "sign_in":
                st, b = c.login()
            elif op == "search":
                st, b = c.call("GET", "/api/search?" + urllib.parse.urlencode({"q": rnd.choice(QUERIES)}))
            elif op == "text" and cat["hits"]:
                h = rnd.choice(cat["hits"])
                a = max(1, h["page"] - 1)
                st, b = c.call("GET", f"/api/documents/{urllib.parse.quote(h['doc'])}/text?from={a}&to={a + 4}")
            elif op == "citation" and cat["hits"]:
                h = rnd.choice(cat["hits"])
                q = {"page": h["page"], **({"para": h["para"]} if h["para"] else {})}
                st, b = c.call("GET", f"/api/documents/{urllib.parse.quote(h['doc'])}/citation?" + urllib.parse.urlencode(q))
            elif op == "graph" and cat["graph_nodes"]:
                if rnd.random() < 0.7:
                    st, b = c.call("GET", "/api/graph/node?" + urllib.parse.urlencode({"id": rnd.choice(cat["graph_nodes"]), "depth": 1, "limit": 100}))
                else:
                    st, b = c.call("GET", "/api/graph/resolve?" + urllib.parse.urlencode({"doc": rnd.choice(cat["graph_docs"])}))
            elif op == "statutes":
                if cat["statutes"] and rnd.random() < 0.5:
                    st, b = c.call("GET", f"/api/documents/{urllib.parse.quote(rnd.choice(cat['statutes']))}/sections")
                else:
                    st, b = c.call("GET", "/api/statutes")
            else:
                continue
            record(op, t0, st, b)
            if think_ms:
                time.sleep(rnd.uniform(0.5, 1.5) * think_ms / 1000)

    mem_samples: list[dict] = []

    def sampler():
        while not stop.is_set():
            if measuring.is_set() and (m := memory(host, port)):
                mem_samples.append(m)
            stop.wait(2)

    base = memory(host, port)
    threads = [threading.Thread(target=worker, args=(k,), daemon=True) for k in range(users)]
    sm = threading.Thread(target=sampler, daemon=True)
    for t in threads:
        t.start()
    sm.start()
    time.sleep(warmup)
    measuring.set()
    t_start = time.perf_counter()
    time.sleep(seconds)
    measuring.clear()
    elapsed = time.perf_counter() - t_start
    stop.set()
    for t in threads:
        t.join(150)
    sm.join(15)
    every = [x for op in lat for x in lat[op]]
    n_err = sum(v for e in errors.values() for v in e.values())
    ws = [m["working_set_mb"] for m in mem_samples if "working_set_mb" in m]
    priv = [m["private_mb"] for m in mem_samples if "private_mb" in m]
    heap = [m["managed_heap_mb"] for m in mem_samples if "managed_heap_mb" in m]
    return {
        "users": users, "seconds": round(elapsed, 1), "warmup_s": warmup, "think_ms": think_ms,
        "requests": len(every) + n_err, "throughput_rps": round((len(every) + n_err) / elapsed, 1),
        "overall": summarise(every), "errors": n_err,
        "error_rate": round(n_err / max(1, len(every) + n_err), 4),
        "pool_error_responses": pool_bodies,
        "operations": {op: {**summarise(lat[op]), "errors": errors[op]} for op, _ in MIX},
        "memory_mb": {
            "before_profile_working_set": base.get("working_set_mb") if base else None,
            "working_set_max": max(ws) if ws else None, "working_set_mean": round(sum(ws) / len(ws), 1) if ws else None,
            "private_max": max(priv) if priv else None, "managed_heap_max": max(heap) if heap else None,
            "samples": len(ws),
            "gc_gen2_during": (mem_samples[-1]["gc_count_gen2"] - mem_samples[0]["gc_count_gen2"]) if len(mem_samples) > 1 else None,
            "threads_max": max((m.get("threads", 0) for m in mem_samples), default=None),
        },
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True, help="level label, e.g. REAL-SAMPLE or SYNTHETIC")
    ap.add_argument("--profiles", default="1,10,25")
    ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--warmup", type=float, default=10)
    ap.add_argument("--think-ms", type=int, default=0)
    ap.add_argument("--seed", type=int, default=16)
    ap.add_argument("--service-log")
    ap.add_argument("--note", default="", help="host conditions (priority, CPU cap, concurrent load)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    u = urllib.parse.urlparse(os.environ["B1_URL"])
    host, port = u.hostname, u.port
    cat = discover(host, port)
    if not cat["hits"]:
        sys.exit("discovery found no search hits; the site or service is not usable for this test")
    log_lines_before = 0
    if a.service_log and os.path.exists(a.service_log):
        with open(a.service_log, encoding="utf-8", errors="replace") as f:
            log_lines_before = sum(1 for _ in f)
    profiles = []
    for n in [int(x) for x in a.profiles.split(",")]:
        print(f"[{datetime.now():%H:%M:%S}] profile {n} users ({a.seconds:g}s + {a.warmup:g}s warm-up)", file=sys.stderr, flush=True)
        profiles.append(run_profile(host, port, n, a.seconds, a.warmup, a.think_ms, a.seed, cat))
        print(json.dumps({k: profiles[-1][k] for k in ("users", "requests", "throughput_rps", "overall", "errors", "pool_error_responses")}), file=sys.stderr, flush=True)
    pool_log, err_log = 0, 0
    if a.service_log and os.path.exists(a.service_log):
        with open(a.service_log, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if i < log_lines_before:
                    continue
                pool_log += bool(POOL_RE.search(line))
                err_log += ("fail:" in line.lower() or "exception" in line.lower())
    res = {
        "record_kind": "c16_s4_development_load_test", "level": a.label,
        "label": "DEVELOPMENT LOAD TEST - not acceptance, not a capacity claim for any production host",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "host": {"logical_cpus": os.cpu_count(), "platform": sys.platform, "note": a.note},
        "mix_weights": dict(MIX), "closed_loop": a.think_ms == 0,
        "catalogue": {"hits": len(cat["hits"]), "documents": len(cat["docs"]), "statutes": len(cat["statutes"]), "graph_nodes": len(cat["graph_nodes"])},
        "profiles": profiles,
        "service_log": {"pool_error_lines": pool_log, "error_or_exception_lines": err_log} if a.service_log else None,
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
