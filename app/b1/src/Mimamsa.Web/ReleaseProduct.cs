// Contract 2.2 at serving time: what an evaluated product adds to a knowledge release is read from THAT release, for the start-up
// generation and for every generation swapped in, never from this site's configuration
// (docs/release/R11_SIGNED_PRODUCT_BINDING_PROPOSAL.md, step 5). Under activation only; a development instance keeps its settings.
//   QUOTATION_REGISTER, RESEARCH_PROFILE   authoritative: any fault throws, so the generation is not served (a swap is refused and the
//                                          serving one stays);
//   PROVISION_MEANING_PACK                 an accelerator: used only when staging recorded it VERIFIED and it was made with the installed
//                                          model; otherwise provisions are found by words, with the reason logged.
// The files are hashed here against the release's signed inventory, which the staging marker binds.
using System.Security.Cryptography;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;

namespace Mimamsa.Web;

public sealed record ReleaseProduct(QuotationPolicy? Register, AgentExperiment? Research, ReleaseProduct.Vectors? Meaning, bool ShipsMeaning, string? MeaningWhy,
                                    IReadOnlyDictionary<string, string> Digests)
{
    public sealed record Vectors(string File, string Sha256, MeaningPackParams Params);
    public static readonly ReleaseProduct None = new(null, null, null, false, null, new Dictionary<string, string>());

    static InvalidOperationException Refused(string why) => new("RELEASE_PRODUCT_REFUSED: " + why);

    public static ReleaseProduct Load(string siteRoot, string generation, Func<string, string?> conf)
    {
        var site = new SiteLayout(siteRoot);
        var gdir = Path.Combine(site.GenerationsDir, SiteLayout.CheckId(generation));
        var manifest = Path.Combine(gdir, "KNOWLEDGE_RELEASE.json");
        if (!System.IO.File.Exists(manifest)) return None;
        var comps = JsonNode.Parse(System.IO.File.ReadAllBytes(manifest))!["components"]!.AsArray().Select(c => c!.AsObject()).ToList();
        JsonObject? Comp(string kind) => comps.FirstOrDefault(c => (string?)c["kind"] == kind);
        var (register, profile, meaning) = (Comp(ProductComponents.Register), Comp(ProductComponents.Profile), Comp(ActivationOutcome.Meaning));
        if (register is null && profile is null && meaning is null) return None;
        // the marker binds KNOWLEDGE_RELEASE.json by hash and records what staging decided
        if (new GenerationCatalog(site).MarkerProblem(generation, full: false, out var marker) is { } problem) throw Refused("staging marker: " + problem);

        var digests = new Dictionary<string, string>(StringComparer.Ordinal);
        (string Path, string Sha) Signed(JsonObject comp, string rel)
        {
            var sha = (string?)comp["files"]!.AsArray().FirstOrDefault(f => (string?)f!["path"] == rel)?["sha256"] ?? throw Refused($"{rel} is not in the signed inventory");
            return (Path.Combine(gdir, rel.Replace('/', Path.DirectorySeparatorChar)), sha);
        }
        byte[] Read(JsonObject comp, string rel)
        {
            var (path, sha) = Signed(comp, rel);
            var bytes = System.IO.File.Exists(path) ? System.IO.File.ReadAllBytes(path) : throw Refused($"{rel} is missing");
            return Convert.ToHexStringLower(SHA256.HashData(bytes)) == sha ? bytes : throw Refused($"{rel} differs from the signed inventory");
        }

        QuotationPolicy? policy = null;
        if (register is not null)
        {
            var bytes = Read(register, ProductComponents.RegisterPath);
            policy = QuotationPolicy.Parse(bytes, digests["quotation_register"] = Signed(register, ProductComponents.RegisterPath).Sha);
        }

        AgentExperiment? research = null;
        if (profile is not null)
        {
            foreach (var f in profile["files"]!.AsArray()) Read(profile, (string)f!["path"]!);
            var (path, sha) = Signed(profile, ProductComponents.ProfilePath);
            digests["research_profile"] = sha;
            // the site's configuration with this release's files laid over it: a research setting of the site's own beside them is refused by
            // ResearchProfile, and what the profile needs is met by what the release ships
            string? Of(string k) => k switch
            {
                ResearchProfile.FileKey => path, ResearchProfile.ShaKey => sha, ResearchProfile.DataKey => Path.GetDirectoryName(path),
                QuotationPolicySettings.FileKey => policy is null ? null : ProductComponents.RegisterPath,
                MeaningSettings.Prefix + "VectorsFile" or MeaningSettings.Prefix + "VectorsSha256" => meaning is null ? null : ProductComponents.MeaningPath,
                // the model belongs to the vectors, an accelerator: without it provisions are found by words, and the release is still served
                MeaningSettings.Prefix + "ModelDir" => conf(k) is { Length: > 0 } dir ? dir : meaning is null ? null : "not installed",
                _ => conf(k),
            };
            research = AgentExperiment.From(Of, activationEnabled: false);   // evaluated, signed and staged with this release: no longer an experiment here
        }

        Vectors? vectors = null; string? why = null;
        if (meaning is not null)
        {
            digests["provision_meaning"] = Signed(meaning, ProductComponents.MeaningPath).Sha;
            if ((string?)marker?["components"]?["state:" + ActivationOutcome.Meaning] != "VERIFIED") why = "the release's vectors were not verified when it was staged";
            else
                try
                {
                    var (path, sha) = Signed(meaning, ProductComponents.MeaningPath);
                    vectors = new(path, sha, MeaningPackParams.Parse(Read(meaning, ProductComponents.MeaningParamsPath)));   // the vectors are hashed when they are read
                }
                catch (Exception e) when (e is InvalidOperationException or FormatException or System.Text.Json.JsonException or NullReferenceException or ArgumentNullException) { why = "the release's vectors are unusable: " + e.GetType().Name; }
        }
        return new(policy, research, vectors, meaning is not null, why, digests);
    }
}
