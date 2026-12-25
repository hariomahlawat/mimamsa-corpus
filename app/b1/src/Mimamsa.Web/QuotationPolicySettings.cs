// R1.1 owner policy 2026-12-17 (quotation by default, restriction by demonstrated exception): the source-pinned register
// (Mimamsa.Core.Generation.QuotationPolicy) applied to every generation the instance loads, at start-up and on a swap.
//   Mimamsa:Quotation:PolicyFile     path of the register
//   Mimamsa:Quotation:PolicySha256   its pinned SHA-256 (required with the file; a mismatch refuses start-up)
// Development instances only until the register is bound into the signed release: refused with activation enabled.
using Mimamsa.Core.Generation;

namespace Mimamsa.Web;

public static class QuotationPolicySettings
{
    public const string FileKey = "Mimamsa:Quotation:PolicyFile";
    public const string ShaKey = "Mimamsa:Quotation:PolicySha256";

    public static QuotationPolicy? Load(Func<string, string?> conf, bool activationEnabled)
    {
        var file = conf(FileKey); var sha = conf(ShaKey);
        if (string.IsNullOrWhiteSpace(file) && string.IsNullOrWhiteSpace(sha)) return null;
        if (string.IsNullOrWhiteSpace(file) || string.IsNullOrWhiteSpace(sha))
            throw new InvalidOperationException($"QUOTATION_POLICY_PIN: {FileKey} and {ShaKey} are set together");
        if (activationEnabled)
            throw new InvalidOperationException("QUOTATION_POLICY_REFUSED: the quotation policy register is not yet bound into the signed release; refused with activation enabled");
        return QuotationPolicy.Load(file, sha);
    }

    public static void ApplyTo(QuotationPolicy? policy, GenerationStore g, Action<string> log)
    {
        if (policy is null) return;
        var o = policy.Apply(g.Documents, evaluation: true);   // Load refuses with activation enabled
        log($"quotation policy {policy.Sha256[..12]} on generation {g.GenerationId}: {o.Authorised} copies quoted with completeness not verified, " +
            $"{o.Restricted} pages restricted, {o.PassagesRestricted} passages withheld, {o.NotApplied.Count} entries not applied");
        foreach (var n in o.NotApplied.Take(20)) log("  not applied: " + n);
    }
}
