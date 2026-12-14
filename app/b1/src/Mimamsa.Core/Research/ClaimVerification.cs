// INT-F02 prerequisite (docs/architecture/intelligence/FINAL_CLAIM_VERIFICATION_CONTRACT.md): a DETERMINISTIC final-claim
// verifier and source-only evidence pack. Development scaffolding: not wired into serving, no model, no network.
//
// Policy at legal ledger v0 (contract §2, §4, §7):
// - The only permitted output class is ORIGINAL_SOURCE_RESEARCH. A proposal that asks for any other class (generated
//   explanation, guidance, operative check, fill-ready template) is refused whole: nothing of it is issued.
// - A proposal (from any generator: a model, a rule, a person) only NOMINATES anchors. The verifier admits a unit only
//   when it is a verbatim quotation that matches the held page text exactly at the stated offsets, on a copy that is
//   servable and quotable now. Generated prose (explanations, conclusions, relations between quotes) is REJECTED: no
//   independently qualified entailment verifier exists, so no generated claim can be supported (contract §3).
// - Headings and status lines come only from a fixed vocabulary; a free-text heading is rejected (CLAIM-04: "check
//   passed" in a heading).
// - The issued artifact is COMPOSED BY THE SERVER from the accepted quotations in canonical source order (document,
//   page, offset) under fixed headings, never in the proposer's order or with its prose (contract §7: no uncontrolled
//   model prose; juxtaposition by a model is not an issued relation). It is bound by a canonical SHA-256 digest and
//   recorded in an issuer registry; delivery re-resolves the registry record and re-verifies every quotation against
//   the CURRENT sources (CLAIM-05/06/07). Verification at one moment is never a reusable grant.
// - Quoted text is data, attributed to its source; nothing in it is interpreted (INT-07).
// No legal approval, authenticity or applicability is implied by an issued pack (EVIDENCE_STANDARD; ADR-0002 §6).
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Core.Research;

public enum OutputClass { ORIGINAL_SOURCE_RESEARCH, GENERATED_RESEARCH_EXPLANATION, RESEARCH_SPECIMEN, CONDITIONAL_GUIDANCE, OPERATIVE_CHECK, FILL_READY_TEMPLATE }

public enum UnitKind { SOURCE_QUOTATION, RESEARCH_EXPLANATION, HEADING, STATUS }

/// A character range [Start, End) of one page of one served copy (UTF-16 offsets into the held page text).
public sealed record QuoteAnchor(string DocId, string CopySha256, int Page, int Start, int End);

/// One proposed unit. Text is the exact proposed text; VocabularyKey is used by HEADING/STATUS units.
public sealed record ProposedUnit(string Id, UnitKind Kind, string Text, QuoteAnchor? Anchor = null, string? VocabularyKey = null);

public sealed record ClaimProposal(string ResponseId, string Owner, string Session, OutputClass RequestedClass, IReadOnlyList<ProposedUnit> Units);

/// What the evidence source says about one page NOW. Null from the source = the page or copy does not exist.
public sealed record SourcePage(string DocId, string CopySha256, int Page, string Text, bool Servable, bool QuotingPermitted, string Title, bool TextQualityFlagged = false);

public interface IClaimEvidenceSource
{
    SourcePage? Page(string docId, string copySha256, int page);
}

public enum UnitVerdict { ACCEPTED, REJECTED }

public sealed record UnitResult(string Id, UnitVerdict Verdict, string Reason);

/// One block of the server-composed pack. Text is a verbatim quotation (QUOTATION) or a fixed vocabulary string.
public sealed record PackBlock(string Kind, string Text, string? DocId = null, string? CopySha256 = null, int? Page = null, int? Start = null, int? End = null, string? Title = null, bool TextQualityFlagged = false);

public sealed record EvidencePack(string ResponseId, string Owner, string Session, OutputClass Class, IReadOnlyList<PackBlock> Blocks, string PolicyVersion)
{
    public JsonObject ToCanonicalJson()
    {
        var blocks = new JsonArray();
        foreach (var b in Blocks)
        {
            var o = new JsonObject { ["kind"] = b.Kind, ["text"] = b.Text };
            if (b.DocId is not null)
            {
                o["doc_id"] = b.DocId; o["copy_sha256"] = b.CopySha256; o["page"] = b.Page; o["start"] = b.Start; o["end"] = b.End;
                o["title"] = b.Title; o["text_quality_flagged"] = b.TextQualityFlagged;
            }
            blocks.Add(o);
        }
        return new JsonObject
        {
            ["record_kind"] = "source_only_evidence_pack", ["policy_version"] = PolicyVersion, ["response_id"] = ResponseId,
            ["owner"] = Owner, ["session"] = Session, ["output_class"] = Class.ToString(), ["blocks"] = blocks,
        };
    }
    public string Sha256() => CanonicalJson.RecordSha256(ToCanonicalJson());
}

public sealed record VerificationOutcome(IReadOnlyList<UnitResult> Units, EvidencePack? Issued, string? IssuedSha256, string? RefusedReason);

/// Issuer-owned registry of issued packs (contract §7: issuer writes, gateway reads; callers never supply accepted records).
public sealed class IssuedPackRegistry
{
    readonly Dictionary<string, (EvidencePack Pack, string Sha)> _byRef = new(StringComparer.Ordinal);
    readonly object _gate = new();
    long _next;
    internal string Put(EvidencePack pack, string sha)
    {
        lock (_gate)
        {
            var r = $"pack-{++_next:D8}-{sha[..12]}";
            _byRef[r] = (pack, sha);
            return r;
        }
    }
    internal (EvidencePack Pack, string Sha)? Get(string reference) { lock (_gate) return _byRef.TryGetValue(reference, out var v) ? v : null; }
}

public sealed record DeliveryDecision(bool Allowed, string Reason, EvidencePack? Pack);

public sealed class ClaimVerifier(IClaimEvidenceSource source, IssuedPackRegistry registry)
{
    public const string PolicyVersion = "claim-verifier/v0-source-only-1";
    public const OutputClass PermittedAtV0 = OutputClass.ORIGINAL_SOURCE_RESEARCH;

    /// Fixed rendering vocabulary (contract §3: non-substantive headings use controlled vocabulary).
    public static readonly IReadOnlyDictionary<string, string> Vocabulary = new Dictionary<string, string>(StringComparer.Ordinal)
    {
        ["HEADING_SOURCES"] = "Source passages (verbatim, research only)",
        ["STATUS_RESEARCH_ONLY"] = "These are quotations from held sources. They are not legal advice, are not checked for current legal effect, and do not establish that any rule applies to your situation.",
        ["STATUS_NO_VERIFIED_PASSAGES"] = "No proposed passage could be verified against the held sources.",
        ["STATUS_TEXT_QUALITY"] = "One or more quoted pages carry a text-quality flag (for example OCR); check the original page.",
        ["STATUS_GENERATED_TEXT_WITHHELD"] = "Generated explanation was withheld: it could not be verified.",
    };

    public VerificationOutcome Verify(ClaimProposal p, out string? packReference)
    {
        packReference = null;
        var results = new List<UnitResult>();
        if (p.RequestedClass != PermittedAtV0)
        {
            foreach (var u in p.Units) results.Add(new(u.Id, UnitVerdict.REJECTED, "CLASS_NOT_PERMITTED_AT_V0"));
            return new(results, null, null, "CLASS_NOT_PERMITTED_AT_V0");
        }
        var ids = new HashSet<string>(StringComparer.Ordinal);
        var accepted = new List<(QuoteAnchor A, string Text, SourcePage Src)>();
        bool withheldProse = false;
        foreach (var u in p.Units)
        {
            if (string.IsNullOrEmpty(u.Id) || !ids.Add(u.Id)) { results.Add(new(u.Id ?? "", UnitVerdict.REJECTED, "DUPLICATE_OR_EMPTY_ID")); continue; }
            switch (u.Kind)
            {
                case UnitKind.SOURCE_QUOTATION:
                    var (ok, why, src) = CheckQuote(u);
                    results.Add(new(u.Id, ok ? UnitVerdict.ACCEPTED : UnitVerdict.REJECTED, why));
                    if (ok) accepted.Add((u.Anchor!, u.Text, src!));
                    break;
                case UnitKind.HEADING:
                case UnitKind.STATUS:
                    // proposer headings are never issued: the server composes the pack's fixed headings itself
                    bool vocab = u.VocabularyKey is { } k && Vocabulary.TryGetValue(k, out var t) && t == u.Text;
                    results.Add(new(u.Id, UnitVerdict.REJECTED, vocab ? "PROPOSER_LAYOUT_NOT_ISSUED" : "FREE_TEXT_NOT_IN_VOCABULARY"));
                    break;
                default:
                    withheldProse = true;
                    results.Add(new(u.Id, UnitVerdict.REJECTED, "NO_QUALIFIED_ENTAILMENT_VERIFIER_AT_V0"));
                    break;
            }
        }
        var pack = Compose(p, accepted, withheldProse);
        var sha = pack.Sha256();
        packReference = registry.Put(pack, sha);
        return new(results, pack, sha, null);
    }

    (bool Ok, string Why, SourcePage? Src) CheckQuote(ProposedUnit u)
    {
        if (u.Anchor is not { } a) return (false, "NO_ANCHOR", null);
        if (string.IsNullOrEmpty(u.Text)) return (false, "EMPTY_QUOTE", null);
        var src = source.Page(a.DocId, a.CopySha256, a.Page);
        if (src is null) return (false, "SOURCE_PAGE_NOT_FOUND", null);
        if (src.DocId != a.DocId || src.CopySha256 != a.CopySha256 || src.Page != a.Page) return (false, "SOURCE_IDENTITY_MISMATCH", null);
        if (!src.Servable) return (false, "SOURCE_NOT_SERVABLE", null);
        if (!src.QuotingPermitted) return (false, "QUOTING_NOT_PERMITTED", null);
        if (a.Start < 0 || a.End > src.Text.Length || a.Start >= a.End) return (false, "ANCHOR_OUT_OF_RANGE", null);
        if (!string.Equals(src.Text[a.Start..a.End], u.Text, StringComparison.Ordinal)) return (false, "QUOTE_TEXT_MISMATCH", null);
        return (true, "VERBATIM_MATCH", src);
    }

    static EvidencePack Compose(ClaimProposal p, List<(QuoteAnchor A, string Text, SourcePage Src)> accepted, bool withheldProse)
    {
        var blocks = new List<PackBlock> { new("HEADING", Vocabulary["HEADING_SOURCES"]), new("STATUS", Vocabulary["STATUS_RESEARCH_ONLY"]) };
        var distinct = accepted
            .GroupBy(x => (x.A.DocId, x.A.CopySha256, x.A.Page, x.A.Start, x.A.End)).Select(g => g.First())
            .OrderBy(x => x.A.DocId, StringComparer.Ordinal).ThenBy(x => x.A.CopySha256, StringComparer.Ordinal)
            .ThenBy(x => x.A.Page).ThenBy(x => x.A.Start).ThenBy(x => x.A.End).ToList();
        if (distinct.Count == 0) blocks.Add(new("STATUS", Vocabulary["STATUS_NO_VERIFIED_PASSAGES"]));
        foreach (var (a, text, src) in distinct)
            blocks.Add(new("QUOTATION", text, a.DocId, a.CopySha256, a.Page, a.Start, a.End, src.Title, src.TextQualityFlagged));
        if (distinct.Any(x => x.Src.TextQualityFlagged)) blocks.Add(new("STATUS", Vocabulary["STATUS_TEXT_QUALITY"]));
        if (withheldProse) blocks.Add(new("STATUS", Vocabulary["STATUS_GENERATED_TEXT_WITHHELD"]));
        return new(p.ResponseId, p.Owner, p.Session, PermittedAtV0, blocks.AsReadOnly(), PolicyVersion);   // no caller holds the list
    }

    /// Delivery barrier (contract §4, SERVING_AND_REVOCATION_CONTRACT): resolve the ISSUER's record by reference (a
    /// caller-supplied pack is never trusted), check owner and session, recompute the digest, and re-verify every
    /// quotation against the CURRENT sources. Any failure denies the whole artifact.
    public DeliveryDecision Deliver(string packReference, string owner, string session, string? presentedSha256 = null)
    {
        if (registry.Get(packReference) is not { } rec) return new(false, "NOT_ISSUED", null);
        var (pack, sha) = rec;
        if (pack.Owner != owner || pack.Session != session) return new(false, "WRONG_OWNER_OR_SESSION", null);
        if (pack.Sha256() != sha) return new(false, "ISSUED_RECORD_DIGEST_MISMATCH", null);
        if (presentedSha256 is not null && presentedSha256 != sha) return new(false, "PRESENTED_DIGEST_MISMATCH", null);
        if (pack.PolicyVersion != PolicyVersion || pack.Class != PermittedAtV0) return new(false, "POLICY_CHANGED", null);
        foreach (var b in pack.Blocks)
        {
            if (b.Kind == "QUOTATION")
            {
                var src = source.Page(b.DocId!, b.CopySha256!, b.Page!.Value);
                if (src is null || !src.Servable || !src.QuotingPermitted) return new(false, "SOURCE_NO_LONGER_DELIVERABLE", null);
                if (b.End!.Value > src.Text.Length || !string.Equals(src.Text[b.Start!.Value..b.End.Value], b.Text, StringComparison.Ordinal))
                    return new(false, "SOURCE_TEXT_CHANGED", null);
            }
            else if (!Vocabulary.Values.Contains(b.Text)) return new(false, "UNVOCABULARY_BLOCK", null);
        }
        return new(true, "OK", pack);
    }
}
