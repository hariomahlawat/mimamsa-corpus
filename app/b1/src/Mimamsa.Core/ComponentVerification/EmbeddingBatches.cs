// The groups in which a set of vectors was embedded (optional file beside provision-meaning vectors, contract 2.2).
// The int8 meaning model sets its number scale from everything in one call, so a text embedded with fifteen others gets a slightly
// different vector than the same text alone, and a check that embeds it alone refuses correct vectors. With the groups recorded a
// site repeats the call exactly as it was made. The tolerance does not change, and every vector of the site in a repeated group is
// compared, not only the sampled one. Without the file the check embeds one text at a time, as before.
//   { "format": …, "model_sha256": …, "max_tokens": 256, "batches": [["<key>", …], …], "others": { "<key>": { "doc": …, "why": …, "text": … }, … } }
// `others` are texts that stood in a group but are no longer among this library's provisions: needed to repeat the call, never served.
// Each names its document and why it left the library, and that document must still be one of the library's: an earlier reading of a page
// may travel, the text of a withdrawn or excluded document may not.
using System.Text.Json;

namespace Mimamsa.Core.ComponentVerification;

public sealed class EmbeddingBatches
{
    public const string Format = "mimamsa-embedding-batches/1";
    public const int MaxBatch = 64;
    /// `others` may be at most this share of the site's own texts (one in twenty): the groups must be groups of this library.
    public const int OthersOneIn = 20;

    readonly List<UInt128[]> _batches; readonly Dictionary<UInt128, int> _of; readonly Dictionary<UInt128, string> _others;
    EmbeddingBatches(List<UInt128[]> b, Dictionary<UInt128, int> of, Dictionary<UInt128, string> o) { _batches = b; _of = of; _others = o; }

    public int Count => _batches.Count;
    public int Others => _others.Count;
    public int BatchOf(UInt128 key) => _of[key];
    public IReadOnlyList<UInt128> Keys(int batch) => _batches[batch];
    public string Text(UInt128 key, IReadOnlyDictionary<UInt128, string> site) => site.TryGetValue(key, out var t) ? t : _others[key];

    /// Reads the file against the site's own texts. Throws FormatException unless every site text stands in exactly one group.
    public static EmbeddingBatches Parse(byte[] json, string modelSha256, int maxTokens, IReadOnlyDictionary<UInt128, string> site, IReadOnlySet<string> siteDocuments)
    {
        static FormatException Bad(string s) => new("embedding batches: " + s);
        try
        {
            using var doc = JsonDocument.Parse(json); var r = doc.RootElement;
            if (r.GetProperty("format").GetString() != Format) throw Bad("unknown format");
            if (r.GetProperty("model_sha256").GetString() != modelSha256 || r.GetProperty("max_tokens").GetInt32() != maxTokens) throw Bad("made with another model or length");
            static UInt128 K(string? s) => s is { Length: 32 } ? System.Buffers.Binary.BinaryPrimitives.ReadUInt128LittleEndian(Convert.FromHexString(s)) : throw new FormatException("embedding batches: a key is not 16 bytes");
            var others = new Dictionary<UInt128, string>();
            foreach (var o in r.GetProperty("others").EnumerateObject())
            {
                var k = K(o.Name); var t = o.Value.GetProperty("text").GetString()!;
                if (o.Value.GetProperty("why").GetString() is not { Length: > 0 }) throw Bad("a further text does not say why it left the library");
                if (!siteDocuments.Contains(o.Value.GetProperty("doc").GetString()!)) throw Bad("a further text belongs to a document this library does not hold");
                if (VectorPackVerifier.Key(modelSha256, maxTokens, t) != k) throw Bad("a further text does not have the key it is listed under");
                if (site.ContainsKey(k) || !others.TryAdd(k, t)) throw Bad("a further text is one of the library's own, or listed twice");
            }
            if (others.Count > site.Count / OthersOneIn) throw Bad("too many texts that are not of this library");
            var batches = new List<UInt128[]>(); var of = new Dictionary<UInt128, int>();
            foreach (var b in r.GetProperty("batches").EnumerateArray())
            {
                var keys = b.EnumerateArray().Select(x => K(x.GetString())).ToArray();
                if (keys.Length is 0 or > MaxBatch) throw Bad("a group is empty or too large");
                foreach (var k in keys)
                    if (!site.ContainsKey(k) && !others.ContainsKey(k)) throw Bad("a group names a text that is neither the library's nor listed");
                    else if (!of.TryAdd(k, batches.Count)) throw Bad("a text stands in two groups");
                batches.Add(keys);
            }
            if (site.Keys.Any(k => !of.ContainsKey(k))) throw Bad("a text of the library stands in no group");
            return new(batches, of, others);
        }
        catch (Exception e) when (e is JsonException or KeyNotFoundException or InvalidOperationException) { throw Bad("unreadable"); }
    }
}
