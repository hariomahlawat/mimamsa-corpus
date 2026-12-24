"""Writes the record of the groups in which provision-meaning vectors were embedded (EmbeddingBatches, contract 2.2, optional).

The build (ProvisionMeaning.Embed) takes the texts a vector file lacks, each once, orders them by length (stable) and embeds
them sixteen at a time. So the groups follow from the text listings of the libraries the file was built over, in build order.

  python tools/meaning/embedding_batches.py --listing first.jsonl --listing second.jsonl --site site.jsonl \
         --vectors meaning.mvs --model-sha256 <sha> --out batches.json [--pack-out meaning.mvs]

--listing   one library's texts in index order, one {"t": text} per line; repeat in the order the file was extended
--site      the texts of the library the vectors will travel with
--pack-out  the vector file reduced to the site's own texts (a site refuses vectors of texts it does not hold)
The outputs hold provision texts and may hold private notes: never commit or publish them. Only counts are printed.
"""
import argparse, hashlib, json, sys

BATCH, DIM_HEADER = 16, 20


def key(model, max_tokens, text):
    return hashlib.sha256(f"{model}|{max_tokens}|{text}".encode("utf-8")).digest()[:16]


def utf16(text):
    return len(text.encode("utf-16-le", "surrogatepass")) // 2


def groups(listings, model, max_tokens, batch=BATCH):
    """The groups in build order, as lists of (key, text)."""
    have, out = set(), []
    for texts in listings:
        new = []
        for t in texts:
            k = key(model, max_tokens, t)
            if k not in have:
                have.add(k)
                new.append((k, t))
        new.sort(key=lambda x: utf16(x[1]))
        out += [new[i:i + batch] for i in range(0, len(new), batch)]
    return out


def record(all_groups, site_texts, model, max_tokens):
    """Groups holding no text of the site are left out; texts the site lacks are listed so that a call can be repeated."""
    site = {key(model, max_tokens, t) for t in site_texts}
    kept = [g for g in all_groups if any(k in site for k, _ in g)]
    missing = site - {k for g in kept for k, _ in g}
    if missing:
        raise SystemExit(f"{len(missing)} texts of the site are in no group: a listing is missing or out of order")
    others = {k.hex(): t for g in kept for k, t in g if k not in site}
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


def texts_of(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line)["t"] for line in f if line.strip()]


def main(argv=None):
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--listing", action="append", required=True)
    a.add_argument("--site", required=True)
    a.add_argument("--vectors", required=True)
    a.add_argument("--model-sha256", required=True)
    a.add_argument("--max-tokens", type=int, default=256)
    a.add_argument("--out", required=True)
    a.add_argument("--pack-out")
    o = a.parse_args(argv)
    site = texts_of(o.site)
    r = record(groups([texts_of(p) for p in o.listing], o.model_sha256, o.max_tokens), site, o.model_sha256, o.max_tokens)
    header, _, rows = read_vectors(o.vectors)
    named = {bytes.fromhex(k) for g in r["batches"] for k in g}
    if named - rows.keys():
        raise SystemExit(f"{len(named - rows.keys())} grouped texts have no vector in the file")
    with open(o.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(r, f, ensure_ascii=False)
    own = named - {bytes.fromhex(k) for k in r["others"]}
    if o.pack_out:
        write_vectors(o.pack_out, header, {k: rows[k] for k in own})
    print(f"{len(r['batches'])} groups, {len(own)} texts of the site, {len(r['others'])} other texts, {len(rows) - len(named)} vectors of the file in no group")
    return 0


if __name__ == "__main__":
    sys.exit(main())
