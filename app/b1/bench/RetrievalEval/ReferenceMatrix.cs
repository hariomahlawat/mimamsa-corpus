// V3A reference resolution: corpus inventory and matrix run over a generation's held statutes, without loading the
// whole generation (only the Act/Rules/Regulations records and their verified derived text are read).
//   RetrievalEval --provision-inventory --generation <site>/generations/<release> --out inventory.json
//       Writes, per Act/Rules/Regulations document: id, type, title, language, number, issue date, whether it is the
//       English unsuffixed copy the provision index splits, the splitter's state and diagnostics, and the provision
//       numbers with their printed-omission flag. No provision text or heading is written.
//   RetrievalEval --reference-matrix --generation <dir> --matrix provision_reference_matrix.json --out result.json
//       Runs every matrix row through ProvisionReferences (the application's resolver) over the real split and writes
//       per-row pass/fail with the observed outcome.
// Derived text is re-hashed against the generation's text_sha256 before use; a mismatch stops the run.
using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Legal;
using Mimamsa.Core.Search;

static class ReferenceMatrix
{
    sealed record Held(List<DocumentRecord> Docs, ProvisionCatalog Catalog, LegalIdentifierResolver Resolver);

    static Held Load(string gen)
    {
        var docs = new List<DocumentRecord>();
        foreach (var line in File.ReadLines(Path.Combine(gen, "records", "documents.jsonl")))
        {
            var o = JsonNode.Parse(line)!.AsObject();
            var type = (string?)o["doc_type"];
            if (type is not ("act" or "rules" or "regulations")) continue;
            docs.Add(new DocumentRecord
            {
                DocId = (string)o["doc_id"]!, DocType = type, Title = (string?)o["title"], Language = (string?)o["language"], Number = (string?)o["number"],
                IssueDate = (string?)o["issue_date"], CopySha = (string)o["source_copy"]!["sha256"]!,
                Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new(),
            });
        }
        docs = docs.OrderBy(d => d.DocId, StringComparer.Ordinal).ToList();
        var byId = docs.Select((d, i) => (d, i)).ToDictionary(x => x.d.DocId, x => x.i);
        var units = new List<ProvisionUnit>();
        var structure = new Dictionary<int, ProvisionStructure>();
        foreach (var line in File.ReadLines(Path.Combine(gen, "records", "derived_text.jsonl")))
        {
            var t = JsonNode.Parse(line)!.AsObject();
            if (!byId.TryGetValue((string)t["doc_id"]!, out var di)) continue;
            var doc = docs[di];
            if (ProvisionSegmenter.KindOf(doc) is not { } kind || LegalIdentifierResolver.PrimaryRank(doc) != 0) continue;
            var sha = (string)t["text_sha256"]!;
            var bytes = File.ReadAllBytes(Path.Combine(gen, "derived", sha + ".txt"));
            if (Convert.ToHexStringLower(SHA256.HashData(bytes)) != sha) throw new InvalidDataException($"derived text of {doc.DocId} does not match its text_sha256");
            var pages = GenerationStore.SplitPages(System.Text.Encoding.UTF8.GetString(bytes)) ?? throw new InvalidDataException($"malformed derived text: {doc.DocId}");
            foreach (var (p, text) in pages) doc.Pages[p] = new PageText(p, text, "pdf_text", false, null);
            var seg = ProvisionSegmenter.Segment(doc);
            foreach (var sp in seg.Provisions)
                units.Add(new ProvisionUnit($"{doc.DocId}#{kind}{sp.Number}", di, doc.DocId, doc.Title ?? doc.DocId, kind, sp.Number, sp.Heading, sp.Omitted, sp.StartPage, 0, new[] { 0 }, false));
            structure[di] = new ProvisionStructure(di, doc.DocId, seg.Provisions.Count > 0 ? "split" : "not_split", seg.Provisions.Count, seg.Diagnostics);
            doc.Pages.Clear();
        }
        var resolver = new LegalIdentifierResolver(docs, docs.Select(d => Text.Tokenize(d.Title ?? "").Select(x => x.Term).ToHashSet()).ToList());
        return new Held(docs, new ProvisionCatalog(units, structure), resolver);
    }

    public static int Inventory(string[] args)
    {
        string? Arg(string n) { var i = Array.IndexOf(args, n); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }
        var h = Load(Arg("--generation") ?? throw new ArgumentException("--generation"));
        var arr = new JsonArray();
        for (int d = 0; d < h.Docs.Count; d++)
        {
            var doc = h.Docs[d];
            var o = new JsonObject
            {
                ["doc_id"] = doc.DocId, ["doc_type"] = doc.DocType, ["title"] = doc.Title, ["language"] = doc.Language, ["number"] = doc.Number,
                ["issue_date"] = doc.IssueDate, ["split_candidate"] = h.Catalog.Structure.ContainsKey(d),
            };
            if (h.Catalog.Structure.TryGetValue(d, out var s))
            {
                o["structure"] = new JsonObject
                {
                    ["state"] = s.State, ["units"] = s.Units, ["failure"] = s.Diagnostics.Failure, ["first_number"] = s.Diagnostics.FirstNumber,
                    ["skipped_for_gap"] = s.Diagnostics.SkippedForGap, ["last_number"] = s.Diagnostics.LastNumber,
                    ["candidates"] = s.Diagnostics.Candidates, ["accepted"] = s.Diagnostics.Accepted,
                };
                var us = h.Catalog.Units.Where(u => u.Doc == d).ToList();
                o["kind"] = ProvisionSegmenter.KindOf(doc);
                o["numbers"] = string.Join(" ", us.Select(u => u.Number));                       // split order
                o["omitted_as_printed"] = string.Join(" ", us.Where(u => u.Omitted).Select(u => u.Number));
            }
            arr.Add(o);
        }
        var outPath = Arg("--out") ?? throw new ArgumentException("--out");
        File.WriteAllText(outPath, new JsonObject
        {
            ["note"] = "Provision numbers and split state of the held Act/Rules/Regulations (RetrievalEval --provision-inventory). Identifiers and titles only; no provision text or heading.",
            ["generation"] = Path.GetFileName(Path.TrimEndingDirectorySeparator(Arg("--generation")!)),
            ["documents"] = arr,
        }.ToJsonString(new JsonSerializerOptions { WriteIndented = true }) + "\n");
        Console.Error.WriteLine($"{h.Docs.Count} statute documents, {h.Catalog.Structure.Count} split candidates, {h.Catalog.Units.Count} units");
        return 0;
    }

    public static int Run(string[] args)
    {
        string? Arg(string n) { var i = Array.IndexOf(args, n); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }
        var h = Load(Arg("--generation") ?? throw new ArgumentException("--generation"));
        var rows = JsonNode.Parse(File.ReadAllText(Arg("--matrix") ?? throw new ArgumentException("--matrix")))!["rows"]!.AsArray();
        var res = new JsonArray();
        int pass = 0;
        foreach (var row in rows)
        {
            var q = (string)row!["query"]!;
            var got = ProvisionReferences.Resolve(q, h.Resolver, h.Catalog, _ => false);
            var fails = MatrixCheck.Compare(row.AsObject(), got);
            if (fails.Count == 0) pass++;
            res.Add(new JsonObject
            {
                ["id"] = (string)row["id"]!, ["query"] = q, ["pass"] = fails.Count == 0, ["failures"] = new JsonArray(fails.Select(f => (JsonNode)f).ToArray()),
                ["observed"] = new JsonArray(got.References.Select(o => (JsonNode)new JsonObject
                {
                    ["state"] = o.State, ["reason"] = o.Reason, ["instrument_state"] = o.InstrumentState,
                    ["units"] = new JsonArray(o.Units.Select(u => (JsonNode)u.Id).ToArray()), ["candidates"] = o.Candidates.Count,
                }).ToArray()),
            });
        }
        File.WriteAllText(Arg("--out") ?? throw new ArgumentException("--out"), new JsonObject { ["rows"] = rows.Count, ["passed"] = pass, ["results"] = res }
            .ToJsonString(new JsonSerializerOptions { WriteIndented = true }) + "\n");
        Console.WriteLine($"{pass}/{rows.Count} rows pass");
        return pass == rows.Count ? 0 : 1;
    }
}
