"""Writes the record of the groups in which provision-meaning vectors were embedded (EmbeddingBatches, contract 2.2, optional).

The build (ProvisionMeaning.Embed) takes the texts a vector file lacks, each once, orders them by length (stable) and embeds
them sixteen at a time. So the groups follow from the text listings of the libraries the file was built over, in build order.

  python tools/meaning/embedding_batches.py --listing first.jsonl --listing second.jsonl --site site.jsonl \
         --vectors meaning.mvs --model-sha256 <sha> --out batches.json [--pack-out meaning.mvs] \
         [--allow "<doc id>=<why its earlier text left the library>"]

--listing   one library's texts in index order, one {"t": text, "doc": document} per line; repeat in the order the file was extended
--alone     one library's texts, same form: those in no group yet were added to the file later, each embedded alone (--build-meaning
            with --single). Each is recorded as a group of one, which a site repeats like any other
--site      the texts of the library the vectors will travel with
--allow     a document whose earlier texts may travel for the check. Any other text the site lacks stops the tool, and so does a
            document the site does not hold: withdrawn or excluded text must not be delivered again this way
--held      a document the site holds but does not divide, because it reads another copy of the same Act instead (ProvisionIndex.ReadInstead);
            its earlier texts may travel if --allow names it
--pack-out  the vector file reduced to the site's own texts (a site refuses vectors of texts it does not hold)
The outputs hold provision texts and may hold private notes: never commit or publish them. Only counts are printed.
"""
import argparse, hashlib, json, sys

BATCH, DIM_HEADER = 16, 20
OTHERS_ONE_IN = 20   # EmbeddingBatches.OthersOneIn: a site refuses a record with more texts of others than one for each 20 of its own


def key(model, max_tokens, text):
    return hashlib.sha256(f"{model}|{max_tokens}|{text}".encode("utf-8")).digest()[:16]


def utf16(text):
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def groups(listings, model, max_tokens, batch=BATCH, alone=()):
    """The groups in build order, as lists of (key, text); then the texts of the listings `alone` that are in none, one by one."""
    have, out = set(), []
    for texts, size in [(x, batch) for x in listings] + [(x, 1) for x in alone]:
        new = []
        for t in texts:
            k = key(model, max_tokens, t)
            if k not in have:
                have.add(k)
                new.append((k, t))
        new.sort(key=lambda x: utf16(x[1]))
        out += [new[i:i + size] for i in range(0, len(new), size)]
    return out


def record(all_groups, site_texts, model, max_tokens, docs_of=None, site_docs=(), allow=None):
    """Groups holding no text of the site are left out; texts the site lacks are listed so that a call can be repeated, each with its
    document and why it left. `docs_of`: text -> documents it stood in."""
    docs_of, allow = docs_of or {}, allow or {}
    site = {key(model, max_tokens, t) for t in site_texts}
    kept = [g for g in all_groups if any(k in site for k, _ in g)]
    missing = site - {k for g in kept for k, _ in g}
    if missing:
        raise SystemExit(f"{len(missing)} texts of the site are in no group: a listing is missing or out of order")
    others, refused = {}, {}
    for k, t in (x for g in kept for x in g if x[0] not in site):
        docs = sorted(docs_of.get(t, ()))
        # a text that stood in two documents travels only if both may
        bad = [d for d in docs if d not in allow or d not in site_docs] or ([] if docs else ["(no document named)"])
        for d in bad:
            refused[d] = refused.get(d, 0) + 1
        if not bad:
            others[k.hex()] = {"doc": docs[0], "why": allow[docs[0]], "text": t}
    if refused:
        raise SystemExit("texts the site no longer holds, of documents not allowed or not held by the site: "
                         + ", ".join(f"{d} ({n})" for d, n in sorted(refused.items())))
    return {"format": "mimamsa-embedding-batches/1", "model_sha256": model, "max_tokens": max_tokens,
            "batches": [[k.hex() for k, _ in g] for g in kept], "others": others}


def read_vectors(path):
    raw = open(path, "rb").read()
    if raw[:8] != b"MIMVEC01" or hashlib.sha256(raw[:-32]).digest() != raw[-32:]:
        raise SystemExit("not a vector file, or damaged")
    dim, n = int.from_bytes(raw[8:12], "little"), int.from_bytes(raw[12:16], "little")
    size = 16 + 4 * dim
    if len(raw) != DIM_HEADER + n * size + 32:
        raise SystemExit("the vector file's length does not fit its header")
    return raw[:DIM_HEADER], dim, {raw[o:o + 16]: raw[o + 16:o + size] for o in range(DIM_HEADER, DIM_HEADER + n * size, size)}


def write_vectors(path, header, rows):
    body = header[:12] + len(rows).to_bytes(4, "little") + header[16:DIM_HEADER] + b"".join(k + rows[k] for k in sorted(rows))
    with open(path, "wb") as f:
        f.write(body + hashlib.sha256(body).digest())


def lines_of(path):
    with open(path, encoding="utf-8") as f:
        return [(x["t"], x["doc"]) for x in map(json.loads, filter(str.strip, f))]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--listing", action="append", required=True)
    a.add_argument("--alone", action="append", default=[])
    a.add_argument("--site", required=True)
    a.add_argument("--vectors", required=True)
    a.add_argument("--model-sha256", required=True)
    a.add_argument("--max-tokens", type=int, default=256)
    a.add_argument("--out", required=True)
    a.add_argument("--pack-out")
    a.add_argument("--allow", action="append", default=[])
    a.add_argument("--held", action="append", default=[])
    o = a.parse_args(argv)
    allow = dict(x.split("=", 1) for x in o.allow if "=" in x)
    if len(allow) != len(o.allow) or not all(w.strip() for w in allow.values()):
        raise SystemExit("--allow needs <doc id>=<why>")
    site, listings, alone = lines_of(o.site), [lines_of(p) for p in o.listing], [lines_of(p) for p in o.alone]
    docs_of = {}
    for t, d in (x for one in listings + alone for x in one):
        docs_of.setdefault(t, set()).add(d)
    r = record(groups([[t for t, _ in one] for one in listings], o.model_sha256, o.max_tokens, alone=[[t for t, _ in one] for one in alone]), [t for t, _ in site], o.model_sha256,
               o.max_tokens, docs_of, {d for _, d in site} | set(o.held), allow)
    header, _, rows = read_vectors(o.vectors)
    named = {bytes.fromhex(k) for g in r["batches"] for k in g}
    if named - rows.keys():
        raise SystemExit(f"{len(named - rows.keys())} grouped texts have no vector in the file")
    own = named - {bytes.fromhex(k) for k in r["others"]}
    if len(r["others"]) > len(own) // OTHERS_ONE_IN:
        raise SystemExit(f"{len(r['others'])} other texts for {len(own)} texts of the site, more than one in {OTHERS_ONE_IN}: "
                         "a site would refuse this record. Embed the groups that hold them again without them")
    with open(o.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(r, f, ensure_ascii=False)
    if o.pack_out:
        write_vectors(o.pack_out, header, {k: rows[k] for k in own})
    print(f"{len(r['batches'])} groups, {len(own)} texts of the site, {len(r['others'])} other texts of {len({x['doc'] for x in r['others'].values()})} documents, {len(rows) - len(named)} vectors of the file in no group; {sum(len(g) == 1 for g in r['batches'])} groups of one text")
    return 0


if __name__ == "__main__":
    sys.exit(main())
