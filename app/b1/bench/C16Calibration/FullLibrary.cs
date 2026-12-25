// Calibration on a full library (docs/architecture/c16/CALIBRATION_METHOD_R11.md). One section per run, so that each can be repeated alone:
//   dotnet C16Calibration.dll --full strata|lexical|graph|meaning|batches --site <site> --out <json> [section options]
// The shipped files are read, never rebuilt or changed; corrupted copies are made under --work. The output holds counts, digests and
// differences, never a text. It proposes nothing by itself and writes no contract value.
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.Data.Sqlite;
using Mimamsa.Core.ComponentVerification;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Graph;
using Mimamsa.Core.Knowledge;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;

static class FullLibrary
{
    static string[] _a = [];
    static string? Opt(string n) { var i = Array.IndexOf(_a, n); return i >= 0 && i + 1 < _a.Length ? _a[i + 1] : null; }
    static int Int(string n, int d) => Opt(n) is { } s ? int.Parse(s) : d;
    static void Log(string m) => Console.Error.WriteLine($"[{DateTime.Now:HH:mm:ss}] {m}");
    static string Sha(string p) { using var f = File.OpenRead(p); return Convert.ToHexStringLower(SHA256.HashData(f)); }

    public static int Run(string[] args)
    {
        _a = args;
        try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch (Exception) { }
        var sw = Stopwatch.StartNew();
        if (Opt("--full") == "recipe") return Recipe();
        var g = GenerationStore.Load(Opt("--site")!, null, TextStoreOptions.Memory, null);
        var gdir = Path.Combine(Opt("--site")!, "generations", g.GenerationId);
        var section = Opt("--full")!;
        var o = new JsonObject
        {
            ["section"] = section, ["generation"] = g.GenerationId, ["documents"] = g.Documents.Count, ["logical_cpus"] = Environment.ProcessorCount,
            ["cpu"] = Environment.GetEnvironmentVariable("PROCESSOR_IDENTIFIER"), ["os"] = Environment.OSVersion.ToString(), ["commit"] = Opt("--commit"),
            ["note"] = "Proposal only; no contract value changed.",
        };
        Log($"{section}: {g.Documents.Count} documents loaded");
        switch (section)
        {
            case "strata": Strata(g, o); break;
            case "lexical": Lexical(g, gdir, o); break;
            case "graph": Graph(g, gdir, o); break;
            case "meaning": Meaning(g, gdir, o); break;
            case "batches": Batches(g, gdir, o); break;
            default: throw new ArgumentException("unknown section " + section);
        }
        o["seconds"] = Math.Round(sw.Elapsed.TotalSeconds); o["peak_memory_mb"] = Process.GetCurrentProcess().PeakWorkingSet64 >> 20;
        File.WriteAllText(Opt("--out")!, o.ToJsonString(new JsonSerializerOptions { WriteIndented = true }));
        SqliteConnection.ClearAllPools();
        Log("written " + Opt("--out"));
        return 0;
    }

    // ------------------------------------------------------------------ sizes: the weakest type decides, not the total
    /// P(at least one of k faulty documents among n is drawn when m are drawn).
    static double Hit(int n, int k, int m) { if (n - k < m) return 1; double p = 1; for (int i = 0; i < m; i++) p *= (double)(n - k - i) / (n - i); return 1 - p; }
    static int Faults(int n) => n >= 100 ? n / 100 : 1;
    static int Needed(int n) { for (int m = 1; m <= n; m++) if (Hit(n, Faults(n), m) >= 0.99) return m; return n; }
    /// How many each type gets from a total of S (B04Sampling.Stratified: round robin over the types in name order).
    static Dictionary<string, int> Share(SortedDictionary<string, int> n, int S)
    {
        var got = n.Keys.ToDictionary(k => k, _ => 0, StringComparer.Ordinal);
        for (int left = S; left > 0;) { int before = left; foreach (var k in n.Keys) if (left > 0 && got[k] < n[k]) { got[k]++; left--; } if (left == before) break; }
        return got;
    }

    static void Strata(GenerationStore g, JsonObject o)
    {
        foreach (var (name, check, strata) in new[] { ("word_index", LexicalIndexVerifier.Postings, SearchIndex.IndexedDocuments(g).GroupBy(d => d.DocType).ToDictionary(x => x.Key, x => x.Select(d => d.DocId).ToList(), StringComparer.Ordinal)),
                                                      ("graph", GraphVerifier.Check, GraphVerifier.Strata(g)) })
        {
            var n = new SortedDictionary<string, int>(strata.ToDictionary(kv => kv.Key, kv => kv.Value.Count), StringComparer.Ordinal);
            int total = n.Values.Sum(), S = 1;
            while (S < total && Share(n, S).Any(kv => kv.Value < Needed(n[kv.Key]))) S++;
            var rows = new JsonArray();
            var now = Share(n, S); var old = Share(n, 460);
            foreach (var (t, c) in n)
                rows.Add(new JsonObject { ["type"] = t, ["documents"] = c, ["faulty"] = Faults(c), ["needed"] = Needed(c), ["drawn_at_S"] = now[t], ["found_at_S"] = Math.Round(Hit(c, Faults(c), now[t]), 4),
                                          ["drawn_at_460"] = old[t], ["found_at_460"] = Math.Round(Hit(c, Faults(c), old[t]), 4) });
            // the formula against the real sampler
            var rnd = new Random(20261225); int runs = Int("--runs", 200); var measured = new JsonObject();
            var weakest = n.OrderBy(kv => Hit(kv.Value, Faults(kv.Value), old[kv.Key])).First().Key;
            foreach (var size in new[] { 460, S })
            {
                int hit = 0;
                for (int r = 0; r < runs; r++)
                {
                    var bad = strata[weakest].OrderBy(_ => rnd.Next()).Take(Faults(n[weakest])).ToHashSet();
                    if (B04Sampling.Stratified($"study-{r}", check, strata, size).Any(bad.Contains)) hit++;
                }
                measured[$"S={size}"] = Math.Round((double)hit / runs, 3);
            }
            o[name] = new JsonObject { ["population"] = total, ["S"] = S, ["types"] = rows, ["weakest_type"] = weakest, ["measured_with_the_sampler_in_the_weakest_type"] = measured, ["runs"] = runs };
            Log($"{name}: S={S} of {total}; weakest {weakest} {measured.ToJsonString()}");
        }
    }

    // ------------------------------------------------------------------ word index
    static void Put(List<byte> b, uint v) { while (v >= 0x80) { b.Add((byte)(v | 0x80)); v >>= 7; } b.Add((byte)v); }
    static uint Get(byte[] b, ref int i) { uint v = 0; int s = 0; while (true) { byte x = b[i++]; v |= (uint)(x & 0x7F) << s; if (x < 0x80) return v; s += 7; } }

    static bool Corrupt(SearchIndex ix, string db, string kind, int di, Random rnd)
    {
        var ps = ix.DocPassages[di]; if (ps.Length == 0) return false;
        int p = ps[rnd.Next(ps.Length)];
        using var c = new SqliteConnection(new SqliteConnectionStringBuilder { DataSource = db, Mode = SqliteOpenMode.ReadWrite, Pooling = false }.ToString()); c.Open();
        if (kind == "LENGTH")
        {
            var blob = (byte[])new SqliteCommand($"SELECT lens FROM docs WHERE di = {di}", c).ExecuteScalar()!;
            var lens = new List<uint>(); for (int i = 0; i < blob.Length;) lens.Add(Get(blob, ref i));
            lens[rnd.Next(lens.Count)]++;
            var nb = new List<byte>(); foreach (var x in lens) Put(nb, x);
            using var u = new SqliteCommand("UPDATE docs SET lens = $b WHERE di = $d", c); u.Parameters.AddWithValue("$b", nb.ToArray()); u.Parameters.AddWithValue("$d", di);
            return u.ExecuteNonQuery() == 1;
        }
        var toks = Text.Tokenize(ix.Passages[p].Text); if (toks.Count == 0) return false;
        var have = toks.Select(t => t.Term).ToHashSet();
        string term = toks[rnd.Next(toks.Count)].Term;
        if (kind == "EXTRA")
            do term = (string)new SqliteCommand($"SELECT term FROM terms LIMIT 1 OFFSET {rnd.Next(ix.VocabularySize)}", c).ExecuteScalar()!; while (have.Contains(term));
        var list = new List<(int P, int[] Pos)>();
        using (var q = new SqliteCommand("SELECT df, postings FROM terms WHERE term = $t", c))
        {
            q.Parameters.AddWithValue("$t", term);
            using var r = q.ExecuteReader(); if (!r.Read()) return false;
            var b = (byte[])r[1]; int df = r.GetInt32(0);
            for (int i = 0, at = 0, k = 0; k < df; k++) { at += (int)Get(b, ref i); var pos = new int[(int)Get(b, ref i)]; for (int j = 0, pr = 0; j < pos.Length; j++) pos[j] = pr += (int)Get(b, ref i); list.Add((at, pos)); }
        }
        int hit = list.FindIndex(x => x.P == p);
        if (kind == "EXTRA") { list.Add((p, [0])); list.Sort((x, y) => x.P.CompareTo(y.P)); }
        else if (hit < 0) return false;
        else if (kind == "DROP") list.RemoveAt(hit);
        else list[hit] = (p, list[hit].Pos.Select(x => x + 1).ToArray());
        var enc = new List<byte>();
        for (int k = 0, at = 0; k < list.Count; k++) { Put(enc, (uint)(list[k].P - at)); at = list[k].P; Put(enc, (uint)list[k].Pos.Length); int pr = 0; foreach (var x in list[k].Pos) { Put(enc, (uint)(x - pr)); pr = x; } }
        using var w = new SqliteCommand("UPDATE terms SET df = $d, postings = $b WHERE term = $t", c);
        w.Parameters.AddWithValue("$d", list.Count); w.Parameters.AddWithValue("$b", enc.ToArray()); w.Parameters.AddWithValue("$t", term);
        return w.ExecuteNonQuery() == 1;
    }

    static void Lexical(GenerationStore g, string gdir, JsonObject o)
    {
        var shipped = Path.Combine(gdir, "accelerators", "search-index");
        ComponentEvidence V(string dir, string rid, int s, int q) =>
            LexicalIndexVerifier.Verify(g, dir, rid, null, B04Sampling.Override(LexicalIndexVerifier.Postings, s), B04Sampling.Override(LexicalIndexVerifier.Queries, q));
        var clean = new JsonArray(); o["clean"] = clean;
        void Clean(int s, int q, int runs)
        {
            int bad = 0; var ms = new List<double>(); ComponentEvidence? ev = null;
            for (int r = 0; r < runs; r++) { var sw = Stopwatch.StartNew(); ev = V(shipped, $"study-{r}", s, q); ms.Add(sw.Elapsed.TotalMilliseconds); if (!ev.Verified(LexicalIndexVerifier.Required)) bad++; }
            ms.Sort();
            clean.Add(new JsonObject { ["documents"] = s, ["queries"] = q, ["runs"] = runs, ["false_alarms"] = bad, ["median_seconds"] = Math.Round(ms[ms.Count / 2] / 1000, 1),
                ["postings_seconds"] = ev!.TimingsMs["postings"] / 1000, ["queries_seconds"] = ev.TimingsMs["queries"] / 1000 });
            Log($"clean S={s} Q={q}: {bad} false alarms in {runs}, {ms[ms.Count / 2] / 1000:0.0} s");
        }
        int all = SearchIndex.IndexedDocuments(g).Count, S = Int("--size", all);
        if (_a.Contains("--clean")) { Clean(64, 32, Int("--reps", 100)); foreach (var q in new[] { 64, 256, 459 }) Clean(64, q, 3); Clean(S, 32, 3); }
        if (_a.Contains("--all")) Clean(all, 459, 1);
        if (!_a.Contains("--detect")) return;
        var strata = SearchIndex.IndexedDocuments(g).GroupBy(d => d.DocType, StringComparer.Ordinal).ToDictionary(x => x.Key, x => x.Select(d => d.DocId).ToList(), StringComparer.Ordinal);
        var ix = SearchIndex.OpenForVerification(g, Path.Combine(shipped, IndexStore.DbFile));
        var di = Enumerable.Range(0, ix.Docs.Count).ToDictionary(i => ix.Docs[i].DocId, i => i, StringComparer.Ordinal);
        var det = new JsonObject(); o["detected_when_drawn"] = det;
        int DS = Int("--detect-size", 64); o["detected_with_documents"] = DS;
        foreach (var (kind, n) in new[] { "DROP", "SHIFT", "LENGTH", "EXTRA" }.Select((k, i) => (k, i)).Where(x => Opt("--kind") is not { } only || only == x.k))
        {
            var rnd = new Random(1000 + n); int made = 0, post = 0, query = 0, any = 0;
            for (int i = 0; made < Int("--instances", 20); i++)
            {
                var rid = $"study-fault-{kind}-{i}";
                var drawn = B04Sampling.Stratified(rid, LexicalIndexVerifier.Postings, strata, DS);
                var d = Path.Combine(Opt("--work")!, "lex-" + kind); SqliteConnection.ClearAllPools(); if (Directory.Exists(d)) Directory.Delete(d, true); Directory.CreateDirectory(d);
                foreach (var f in Directory.GetFiles(shipped)) { var t = Path.Combine(d, Path.GetFileName(f)); File.Copy(f, t); File.SetAttributes(t, FileAttributes.Normal); }
                var db = Path.Combine(d, IndexStore.DbFile);
                if (!Corrupt(ix, db, kind, di[drawn[rnd.Next(drawn.Count)]], rnd)) continue;
                SqliteConnection.ClearAllPools();
                var mp = Path.Combine(d, "MANIFEST.json"); var m = JsonNode.Parse(File.ReadAllText(mp))!; m["file_sha256"] = Sha(db); m["file_bytes"] = new FileInfo(db).Length; File.WriteAllText(mp, m.ToJsonString());
                var ev = V(d, rid, DS, 32); made++;
                if (ev.Checks.GetValueOrDefault(LexicalIndexVerifier.Postings) == "FAIL") post++;
                if (ev.Checks.GetValueOrDefault(LexicalIndexVerifier.Queries) == "FAIL") query++;
                if (!ev.Verified(LexicalIndexVerifier.Required)) any++;
                SqliteConnection.ClearAllPools(); Directory.Delete(d, true);
            }
            det[kind] = new JsonObject { ["faults"] = made, ["found_by_postings"] = post, ["found_by_queries"] = query, ["found"] = any };
            Log($"{kind}: found {any} of {made} (postings {post}, queries {query})");
        }
        ix.Release();
    }

    // ------------------------------------------------------------------ graph
    static void Graph(GenerationStore g, string gdir, JsonObject o)
    {
        byte[] nodes = File.ReadAllBytes(Path.Combine(gdir, "accelerators", "graph", "graph_nodes.jsonl")), edges = File.ReadAllBytes(Path.Combine(gdir, "accelerators", "graph", "graph_edges.jsonl"));
        ComponentEvidence V(byte[] n, byte[] e, string rid, int s)
        {
            var r = GraphVerifier.Parse(n, e);
            return GraphVerifier.Verify(g, n, e, GraphVerifier.DigestOfRows(GraphBuilder.Version, r.Nodes.Keys, r.Edges.Keys), GraphBuilder.Version, rid, B04Sampling.Override(GraphVerifier.Check, s));
        }
        var clean = new JsonArray(); o["clean"] = clean; int all = g.Documents.Count;
        foreach (var (s, runs) in new[] { (64, Int("--reps", 100)), (Int("--size", all), 5), (all, 2) })
        {
            int bad = 0; var ms = new List<double>();
            for (int r = 0; r < runs; r++) { var sw = Stopwatch.StartNew(); if (!V(nodes, edges, $"study-{r}", s).Verified(GraphVerifier.Required)) bad++; ms.Add(sw.Elapsed.TotalMilliseconds); }
            ms.Sort(); clean.Add(new JsonObject { ["documents"] = s, ["runs"] = runs, ["false_alarms"] = bad, ["median_seconds"] = Math.Round(ms[ms.Count / 2] / 1000, 2) });
            Log($"clean S={s}: {bad} false alarms in {runs}, {ms[ms.Count / 2] / 1000:0.00} s");
        }
        var fw = Stopwatch.StartNew(); o["full_rebuild_issues"] = GraphVerifier.FullRebuildParity(GraphVerifier.Parse(nodes, edges), g).Count; o["full_rebuild_seconds"] = Math.Round(fw.Elapsed.TotalSeconds, 2);
        var el = Encoding.UTF8.GetString(edges).Split('\n').Where(l => l.Length > 0).ToList(); var nl = Encoding.UTF8.GetString(nodes).Split('\n').Where(l => l.Length > 0).ToList();
        static byte[] Join(List<string> ls) => Encoding.UTF8.GetBytes(string.Concat(ls.Select(l => l + "\n")));
        var det = new JsonObject(); o["detected_when_drawn"] = det; var strata = GraphVerifier.Strata(g);
        foreach (var (kind, n) in new[] { "FIELD", "DATE", "DROP", "REVIEWED", "NODE_LABEL" }.Select((k, i) => (k, i)))
        {
            var rnd = new Random(2000 + n); int made = 0, structural = 0, parity = 0, any = 0;
            for (int i = 0; made < Int("--instances", 20) && i < 2000; i++)
            {
                var rid = $"study-fault-{kind}-{i}"; var drawn = B04Sampling.Stratified(rid, GraphVerifier.Check, strata, 64).ToHashSet();
                var from = kind == "NODE_LABEL" ? nl : el; var key = kind == "NODE_LABEL" ? "doc_id" : "source_doc_id";
                var cand = Enumerable.Range(0, 400).Select(_ => rnd.Next(from.Count)).Where(x => JsonNode.Parse(from[x])![key] is { } v && drawn.Contains((string)v!)).Take(1).ToList();
                if (cand.Count == 0) continue;
                var copy = from.ToList(); var row = JsonNode.Parse(copy[cand[0]])!.AsObject();
                if (kind == "NODE_LABEL" && (row["held"]?.GetValue<bool>()) != true) continue;
                switch (kind) { case "FIELD": row["uncertainty"] = "rewritten"; break; case "DATE": row["temporal_from"] = "1900-01-01"; break; case "REVIEWED": row["verification"] = "LEGAL_REVIEWED"; break; case "NODE_LABEL": row["label"] = row["label"] + " (rewritten)"; break; }
                if (kind == "DROP") copy.RemoveAt(cand[0]); else copy[cand[0]] = Encoding.UTF8.GetString(CanonicalJson.Bytes(row));
                var ev = kind == "NODE_LABEL" ? V(Join(copy), edges, rid, 64) : V(nodes, Join(copy), rid, 64); made++;
                if (ev.Checks.GetValueOrDefault("GRAPH_STRUCTURAL_RECHECK") == "FAIL") structural++;
                if (ev.Checks.GetValueOrDefault(GraphVerifier.Check) == "FAIL") parity++;
                if (!ev.Verified(GraphVerifier.Required)) any++;
            }
            det[kind] = new JsonObject { ["faults"] = made, ["found_by_structure"] = structural, ["found_by_rebuild"] = parity, ["found"] = any };
            Log($"{kind}: found {any} of {made}");
        }
    }

    // ------------------------------------------------------------------ meaning vectors
    static (List<string> Texts, UInt128[] Keys) Provisions(GenerationStore g, string gdir, string model)
    {
        var ix = SearchIndex.OpenForVerification(g, Path.Combine(gdir, "accelerators", "search-index", IndexStore.DbFile));
        var texts = ProvisionTexts.For(ProvisionIndex.Build(ix), "", MimlNavigation.NotesByProvision(Opt("--notes")!)).Texts.Distinct(StringComparer.Ordinal).ToList();
        ix.Release();
        return (texts, texts.Select(t => VectorStore.Key(model, ProvisionMeaning.MaxTokens, t)).ToArray());
    }
    static E5Embedder Model(int threads) => new(Opt("--model-dir")!, threads, false, Opt("--model-sha")!, onnxFile: "onnx/model_int8.onnx", pooling: "cls") { QueryPrefix = "", PassagePrefix = "" };
    static double Diff(float[] a, float[] b) => VectorPackVerifier.MaxAbsDifference(a, b);
    static JsonObject Spread(List<double> d)
    {
        if (d.Count == 0) return new JsonObject { ["texts"] = 0, ["note"] = "nothing to compare: no text of this kind has a stored vector" };
        var s = d.Order().ToArray(); double At(double q) => s[(int)Math.Floor(q * (s.Length - 1))];
        return new JsonObject { ["texts"] = s.Length, ["identical"] = s.Count(x => x == 0), ["median"] = At(.5), ["p99"] = At(.99), ["p99_9"] = At(.999), ["max"] = s[^1],
            ["above_1e-5"] = s.Count(x => x > 1e-5), ["above_1e-4"] = s.Count(x => x > 1e-4), ["above_1e-3"] = s.Count(x => x > 1e-3), ["above_1e-2"] = s.Count(x => x > 1e-2) };
    }

    static void Meaning(GenerationStore g, string gdir, JsonObject o)
    {
        int threads = Int("--threads", 6); using var emb = Model(threads);
        var (texts, keys) = Provisions(g, gdir, emb.ModelSha256);
        var stored = VectorStore.Load(Opt("--vectors")!, emb.Dim); if (stored.LoadIssue is { } why) throw new InvalidOperationException(why);
        var order = Enumerable.Range(0, texts.Count).ToArray();
        if (Opt("--order") == "shuffled") new Random(7).Shuffle(order);
        if (Int("--limit", 0) is > 0 and var lim) order = order.Take(lim).ToArray();
        o["model"] = emb.ModelSha256; o["runtime"] = typeof(Microsoft.ML.OnnxRuntime.InferenceSession).Assembly.GetName().Version!.ToString(); o["threads"] = threads; o["order"] = Opt("--order") ?? "library";
        o["vectors_sha256"] = Sha(Opt("--vectors")!); o["library_texts"] = texts.Count; o["without_a_vector"] = keys.Count(k => !stored.TryGet(k, out _));
        var fresh = new float[texts.Count][]; var diffs = new List<double>(); var ms = new List<double>();
        foreach (var i in order)
        {
            var t = Stopwatch.StartNew(); fresh[i] = emb.EmbedOne(texts[i], ProvisionMeaning.MaxTokens); ms.Add(t.Elapsed.TotalMilliseconds);
            if (stored.TryGet(keys[i], out var v)) diffs.Add(Diff(v, fresh[i]));
            if (ms.Count % 2000 == 0) Log($"{ms.Count} of {order.Length}, {diffs.Count} compared, largest difference {diffs.DefaultIfEmpty().Max():0.0e0}");
        }
        o["difference"] = Spread(diffs); ms.Sort(); o["ms_per_text_median"] = Math.Round(ms[ms.Count / 2], 1);
        using var h = IncrementalHash.CreateHash(HashAlgorithmName.SHA256);
        foreach (var i in order.OrderBy(i => keys[i])) h.AppendData(System.Runtime.InteropServices.MemoryMarshal.AsBytes<float>(fresh[i]));
        o["digest_of_the_fresh_vectors"] = Convert.ToHexStringLower(h.GetHashAndReset());
        // controls: what the check must refuse
        if (Opt("--batched") is { } bf)
        {
            var b = VectorStore.Load(bf, emb.Dim);
            o["control_made_in_batches"] = Spread(order.Where(i => b.TryGet(keys[i], out _)).Select(i => { b.TryGet(keys[i], out var v); return Diff(v, fresh[i]); }).ToList());
        }
        o["control_swapped"] = Spread(order.Select((i, n) => Diff(fresh[i], fresh[order[(n + 1) % order.Length]])).ToList());
        Log(o["difference"]!.ToJsonString());
    }

    /// Recomputes recorded batches as they were computed and compares every text with the stored vector.
    /// --recipe: a local file [[text, ...], ...]; its texts carry private notes and are never committed.
    static int Recipe()
    {
        using var emb = Model(Int("--threads", 6)); int M = ProvisionMeaning.MaxTokens;
        var batches = JsonSerializer.Deserialize<string[][]>(File.ReadAllText(Opt("--recipe")!))!;
        var stored = VectorStore.Load(Opt("--vectors")!, emb.Dim); if (stored.LoadIssue is { } why) throw new InvalidOperationException(why);
        var order = Enumerable.Range(0, batches.Length).ToArray(); if (Opt("--order") == "shuffled") new Random(7).Shuffle(order);
        if (Int("--limit", 0) is > 0 and var lim) order = order.Take(lim).ToArray();
        List<double> whole = [], alone = []; int lacking = 0, exact = 0; var ms = new List<double>();
        foreach (var b in order)
        {
            var t = Stopwatch.StartNew(); var e = emb.Embed(batches[b], M); ms.Add(t.Elapsed.TotalMilliseconds); bool all = true;
            for (int i = 0; i < e.Length; i++)
            {
                if (!stored.TryGet(VectorStore.Key(emb.ModelSha256, M, batches[b][i]), out var v)) { lacking++; all = false; continue; }
                whole.Add(Diff(v, e[i])); all &= whole[^1] == 0;
                if (i == 0 && alone.Count < 200) alone.Add(Diff(v, emb.EmbedOne(batches[b][i], M)));
            }
            if (all) exact++;
            if (ms.Count % 50 == 0) Log($"{ms.Count} of {order.Length} batches, {exact} exact, largest difference {whole.DefaultIfEmpty().Max():0.0e0}");
        }
        ms.Sort();
        var o = new JsonObject { ["section"] = "recipe", ["model"] = emb.ModelSha256, ["threads"] = Int("--threads", 6), ["vectors_sha256"] = Sha(Opt("--vectors")!), ["cpu"] = Environment.GetEnvironmentVariable("PROCESSOR_IDENTIFIER"),
            ["batches_recorded"] = batches.Length, ["batches_computed"] = order.Length, ["batches_exact"] = exact, ["texts_without_a_vector"] = lacking,
            ["whole_batch"] = Spread(whole), ["control_first_text_alone"] = Spread(alone), ["ms_per_batch_median"] = Math.Round(ms[ms.Count / 2], 1), ["note"] = "Proposal only; no contract value changed." };
        File.WriteAllText(Opt("--out")!, o.ToJsonString(new JsonSerializerOptions { WriteIndented = true })); Log(o["whole_batch"]!.ToJsonString()); Log("written " + Opt("--out"));
        return 0;
    }

    /// Why vectors made in batches differ: one cause at a time, on the same texts.
    static void Batches(GenerationStore g, string gdir, JsonObject o)
    {
        using var emb = Model(Int("--threads", 6));
        var (texts, _) = Provisions(g, gdir, emb.ModelSha256);
        var by = texts.Select(t => (t, n: emb.TokenCount(t, ProvisionMeaning.MaxTokens))).ToList();
        int M = ProvisionMeaning.MaxTokens; float[][] E(IReadOnlyList<string> b) => emb.Embed(b, M);
        var rnd = new Random(11);
        // groups of 16 different texts of the same length in tokens
        var groups = by.GroupBy(x => x.n).Where(x => x.Count() >= 16).SelectMany(x => x.Select(y => y.t).OrderBy(_ => rnd.Next()).Chunk(16).Where(c => c.Length == 16)).OrderBy(_ => rnd.Next()).Take(Int("--groups", 24)).ToList();
        var longest = by.Where(x => x.n == by.Max(y => y.n)).Select(x => x.t).Take(15).ToList();
        List<double> again = [], copies = [], equal = [], longer = [], twice = [], padded = [];
        foreach (var grp in groups)
        {
            var alone = grp.Select(t => emb.EmbedOne(t, M)).ToArray();
            for (int i = 0; i < 4; i++) again.Add(Diff(alone[i], emb.EmbedOne(grp[i], M)));
            copies.Add(E(Enumerable.Repeat(grp[0], 16).ToList()).Max(v => Diff(v, alone[0])));
            var e1 = E(grp); var e2 = E(grp);
            for (int i = 0; i < 16; i++) { equal.Add(Diff(e1[i], alone[i])); twice.Add(Diff(e1[i], e2[i])); }
            longer.Add(Diff(E([grp[0], .. longest])[0], alone[0]));
            // padding by one copy of itself and one longer neighbour only
            padded.Add(Diff(E([grp[0], longest[0]])[0], alone[0]));
            Log($"group {copies.Count}");
        }
        o["model"] = emb.ModelSha256; o["groups"] = groups.Count;
        o["alone_twice"] = Spread(again); o["sixteen_copies_of_the_same_text"] = Spread(copies); o["sixteen_texts_of_equal_length"] = Spread(equal); o["the_same_batch_twice"] = Spread(twice);
        o["fifteen_longest_neighbours"] = Spread(longer); o["one_longest_neighbour"] = Spread(padded);
    }
}
