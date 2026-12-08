// V3 H1 (Tier B experiment, off by default): embedding order over the provision units of a ProvisionIndex.
// Each unit (heading + provision text, whitespace collapsed) is cut into up to three chunks of 900 characters; a unit's
// score is its best chunk's cosine similarity with the query (the research set-up, M_manual/retrieval/experiments2.py).
// Vectors are kept in a VectorStore keyed by model, token limit and chunk text, so only new or changed chunks are
// embedded. Uses a model already held locally; nothing is downloaded. Not a legal relevance judgment.
using System.Diagnostics;
using Mimamsa.Core.Search;

namespace Mimamsa.Hybrid;

public sealed class ProvisionDenseIndex : IProvisionSemantic, IDisposable
{
    public const int ChunkChars = 900, MaxChunks = 3, MaxTokens = 256;
    readonly E5Embedder _emb;
    readonly float[] _vec;
    readonly int[] _owner;
    readonly int _units;
    public string Description { get; }
    public TimeSpan BuildTime { get; }
    public int Embedded { get; }
    public int Chunks => _owner.Length;

    ProvisionDenseIndex(E5Embedder emb, float[] vec, int[] owner, int units, string label, TimeSpan t, int embedded)
    { _emb = emb; _vec = vec; _owner = owner; _units = units; Description = label; BuildTime = t; Embedded = embedded; }

    public static IEnumerable<string> ChunksOf(string text)
    {
        if (text.Length == 0) { yield return ""; yield break; }
        for (int i = 0, k = 0; i < text.Length && k < MaxChunks; i += ChunkChars, k++) yield return text.Substring(i, Math.Min(ChunkChars, text.Length - i));
    }

    public static ProvisionDenseIndex Build(ProvisionIndex pi, E5Embedder emb, string? cacheDir, string modelLabel, int batch = 8, Action<string>? log = null)
    {
        var sw = Stopwatch.StartNew();
        var texts = new List<string>();
        var owner = new List<int>();
        for (int u = 0; u < pi.Count; u++)
            foreach (var c in ChunksOf(pi.UnitText(u))) { texts.Add(emb.PassagePrefix + c); owner.Add(u); }
        string? path = cacheDir is null ? null : Path.Combine(cacheDir, $"prov-{emb.ModelSha256[..12]}.mvs");
        if (path is not null) Directory.CreateDirectory(cacheDir!);
        var store = path is null ? new VectorStore(emb.Dim) : VectorStore.Load(path, emb.Dim);
        var keys = texts.Select(t => VectorStore.Key(emb.ModelSha256, MaxTokens, t)).ToArray();
        var missing = Enumerable.Range(0, texts.Count).Where(i => !store.TryGet(keys[i], out _)).ToList();
        log?.Invoke($"provision hybrid: {texts.Count - missing.Count}/{texts.Count} chunk vectors reused; {missing.Count} to embed");
        int since = 0;
        for (int s = 0; s < missing.Count; s += batch)
        {
            var idx = missing.Skip(s).Take(batch).ToList();
            var e = emb.Embed(idx.Select(i => texts[i]).ToList(), MaxTokens);
            for (int j = 0; j < idx.Count; j++) store.Put(keys[idx[j]], e[j]);
            since += idx.Count;
            if (path is not null && since >= 500) { store.Save(path, keys.Where(k => store.TryGet(k, out _))); since = 0; log?.Invoke($"provision hybrid: {s + idx.Count}/{missing.Count} embedded (checkpoint)"); }
        }
        if (path is not null && missing.Count > 0) store.Save(path, keys.Distinct());
        var vec = new float[(long)texts.Count * emb.Dim];
        for (int i = 0; i < texts.Count; i++) { store.TryGet(keys[i], out var v); Array.Copy(v, 0, vec, (long)i * emb.Dim, emb.Dim); }
        log?.Invoke($"provision hybrid: {pi.Count} units, {texts.Count} chunks ready in {sw.Elapsed.TotalSeconds:0.0} s ({emb.Device})");
        return new ProvisionDenseIndex(emb, vec, owner.ToArray(), pi.Count, $"{modelLabel} ({emb.Device})", sw.Elapsed, missing.Count);
    }

    public IReadOnlyList<(int Unit, double Score)> TopK(string query, int k)
    {
        if (string.IsNullOrWhiteSpace(query) || k <= 0) return Array.Empty<(int, double)>();
        var q = _emb.Embed(new[] { _emb.QueryPrefix + query }, MaxTokens)[0];
        int d = _emb.Dim;
        var best = Enumerable.Repeat(float.NegativeInfinity, _units).ToArray();
        for (int i = 0; i < _owner.Length; i++)
        {
            float s = 0; long o = (long)i * d;
            for (int j = 0; j < d; j++) s += q[j] * _vec[o + j];
            if (s > best[_owner[i]]) best[_owner[i]] = s;
        }
        return Enumerable.Range(0, _units).Where(u => !float.IsNegativeInfinity(best[u]))
            .OrderByDescending(u => best[u]).ThenBy(u => u).Take(k).Select(u => (u, (double)best[u])).ToList();
    }

    public void Dispose() => _emb.Dispose();
}
