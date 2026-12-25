// INT-F02 prerequisite (docs/architecture/intelligence/FINAL_CLAIM_VERIFICATION_CONTRACT.md): a DETERMINISTIC final-claim
// verifier and source-only evidence pack. Development scaffolding: not wired into serving, no model, no network.
//
// Policy at legal ledger v0 (contract §2, §4, §7):
// - The only permitted output class is ORIGINAL_SOURCE_RESEARCH. A request for any other class (generated explanation,
//   guidance, operative check, fill-ready template) is refused whole: nothing of it is issued.
// - The request context (response id, owner, session, requested class) is SERVER-built and passed separately from the
//   proposal; nothing that binds or identifies the pack comes from the proposer (contract §2, §7).
// - A proposal (from any generator: a model, a rule, a person) only NOMINATES anchors. The verifier admits a unit only
//   when it is a verbatim quotation that matches the held page text exactly at the stated offsets, on a copy that is
//   servable and quotable now, starts and ends on word boundaries, does not split a UTF-16 surrogate pair, and has at
//   least MinQuoteWords words. Generated prose (explanations, conclusions, relations between quotes) is REJECTED: no
//   independently qualified entailment verifier exists, so no generated claim can be supported (contract §3).
// - Headings and status lines come only from a fixed vocabulary; a free-text heading is rejected (CLAIM-04).
// - The issued artifact is COMPOSED BY THE SERVER from the accepted quotations in canonical source order (document,
//   page, offset). Overlapping or adjacent spans on one page are merged into one verbatim span taken from the source;
//   between non-contiguous spans of one page a fixed "text omitted" marker is emitted, so no two excerpts read as one
//   sentence. Each excerpt carries server-computed "starts/ends mid-sentence" flags.
// - The pack is bound by a canonical SHA-256 digest; each quotation also binds the digest of its WHOLE page text, its
//   title and its text-quality flag at issue. Delivery (the only way to obtain the pack) re-resolves the issuer's
//   record by reference and requires the presented digest, the same owner and session, the same effective policy
//   version (policy id + vocabulary digest), and every quoted page unchanged and still servable and quotable now
//   (CLAIM-05/06/07, INT-19). Verification at one moment is never a reusable grant.
// - Quoted text is data, attributed to its source; nothing in it is interpreted (INT-07). Unit ids are proposer text:
//   they are echoed only in verdicts and are never part of the pack; do not display or log them as trusted.
//
// WHAT v0 DOES NOT CHECK (disclosed in every pack by STATUS_EXCERPT_LIMITS): qualifiers, exceptions, provisos,
// definitions, scope, temporal applicability and contrary authority (CLAIM-01, CLAIM-03, INT-12 are therefore NOT met
// by v0: it withholds every generated claim instead). The registry is in-memory: no expiry, revocation, durability or
// cross-process authorisation table (contract §4, §7 are not met; required before any wiring). No legal approval,
// authenticity or applicability is implied by an issued pack (EVIDENCE_STANDARD; ADR-0002 §6).
using System.Collections.Frozen;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json.Nodes;
using Mimamsa.Core.Activation;

namespace Mimamsa.Core.Research;

public enum OutputClass { ORIGINAL_SOURCE_RESEARCH, GENERATED_RESEARCH_EXPLANATION, RESEARCH_SPECIMEN, CONDITIONAL_GUIDANCE, OPERATIVE_CHECK, FILL_READY_TEMPLATE }

public enum UnitKind { SOURCE_QUOTATION, RESEARCH_EXPLANATION, HEADING, STATUS }

/// A character range [Start, End) of one page of one served copy (UTF-16 offsets into the held page text).
public sealed record QuoteAnchor(string DocId, string CopySha256, int Page, int Start, int End);

/// One proposed unit. Text is the exact proposed text; VocabularyKey is used by HEADING/STATUS units. Id is proposer text.
public sealed record ProposedUnit(string Id, UnitKind Kind, string Text, QuoteAnchor? Anchor = null, string? VocabularyKey = null);

/// Server-built request context: never taken from the proposer.
public sealed record RequestContext(string ResponseId, string Owner, string Session, OutputClass RequestedClass);

/// What the evidence source says about one page NOW. Null from the source = the page or copy does not exist.
public sealed record SourcePage(string DocId, string CopySha256, int Page, string Text, bool Servable, bool QuotingPermitted, string Title, bool TextQualityFlagged = false);

public interface IClaimEvidenceSource
{
    SourcePage? Page(string docId, string copySha256, int page);
}

public enum UnitVerdict { ACCEPTED, REJECTED }

public sealed record UnitResult(string Id, UnitVerdict Verdict, string Reason);

/// One block of the server-composed pack. Text is a verbatim quotation (QUOTATION) or a fixed vocabulary string.
public sealed record PackBlock(string Kind, string Text, string? DocId = null, string? CopySha256 = null, int? Page = null, int? Start = null, int? End = null,
    string? Title = null, bool TextQualityFlagged = false, string? PageTextSha256 = null, bool StartsMidSentence = false, bool EndsMidSentence = false);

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
                o["title"] = b.Title; o["text_quality_flagged"] = b.TextQualityFlagged; o["page_text_sha256"] = b.PageTextSha256;
                o["starts_mid_sentence"] = b.StartsMidSentence; o["ends_mid_sentence"] = b.EndsMidSentence;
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

/// Verify never hands out the pack: only its reference and digest. The pack is obtained through Deliver alone.
public sealed record VerificationOutcome(IReadOnlyList<UnitResult> Units, string? PackReference, string? IssuedSha256, string? RefusedReason);

/// Issuer-owned registry of issued packs (contract §7: issuer writes, gateway reads; callers never supply accepted
/// records). v0: in-memory, bounded in total and per owner, entries expire after `ttl`, unguessable references; no
/// revocation or durability (see header).
public sealed class IssuedPackRegistry(int maxEntries = 10_000, int maxPerOwner = 200, TimeSpan? ttl = null, Func<DateTimeOffset>? clock = null)
{
    readonly Dictionary<string, (EvidencePack Pack, string Sha, DateTimeOffset Expires)> _byRef = new(StringComparer.Ordinal);
    readonly object _gate = new();
    readonly TimeSpan _ttl = ttl ?? TimeSpan.FromHours(1);
    readonly Func<DateTimeOffset> _now = clock ?? (() => DateTimeOffset.UtcNow);
    void PruneLocked()
    {
        var now = _now();
        foreach (var k in _byRef.Where(kv => kv.Value.Expires <= now).Select(kv => kv.Key).ToList()) _byRef.Remove(k);
    }
    /// An owner at the quota loses their own oldest pack: a pack is read once, when its answer is delivered, and never again.
    /// Null reference with the refusal reason when the whole registry is full; another owner's packs are never dropped.
    internal (string? Reference, string? Refusal) Put(EvidencePack pack, string sha)
    {
        lock (_gate)
        {
            PruneLocked();
            var own = _byRef.Where(kv => kv.Value.Pack.Owner == pack.Owner).OrderBy(kv => kv.Value.Expires).Select(kv => kv.Key).ToList();
            foreach (var k in own.Take(own.Count - maxPerOwner + 1)) _byRef.Remove(k);
            if (_byRef.Count >= maxEntries) return (null, "REGISTRY_FULL");
            var r = "pack-" + Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant();
            _byRef[r] = (pack, sha, _now() + _ttl);
            return (r, null);
        }
    }
    internal (EvidencePack Pack, string Sha)? Get(string reference)
    {
        lock (_gate) return _byRef.TryGetValue(reference, out var v) && v.Expires > _now() ? (v.Pack, v.Sha) : null;
    }
    public int Count { get { lock (_gate) { PruneLocked(); return _byRef.Count; } } }
}

public sealed record DeliveryDecision(bool Allowed, string Reason, EvidencePack? Pack);

public sealed class ClaimVerifier
{
    public const string DefaultPolicyId = "claim-verifier/v0-source-only-3";
    public const OutputClass PermittedAtV0 = OutputClass.ORIGINAL_SOURCE_RESEARCH;
    public const int MinQuoteWords = 3;
    public const int MaxUnits = 64;
    public const int MaxQuotedChars = 20_000;

    /// Fixed rendering vocabulary (contract §3: non-substantive headings use controlled vocabulary). Frozen: no caller
    /// can change it; its digest is part of the effective policy version.
    public static readonly FrozenDictionary<string, string> Vocabulary = new Dictionary<string, string>(StringComparer.Ordinal)
    {
        ["HEADING_SOURCES"] = "Source passages (verbatim, research only)",
        ["STATUS_RESEARCH_ONLY"] = "These are quotations from held sources. They are not legal advice, are not checked for current legal effect, and do not establish that any rule applies to your situation.",
        ["STATUS_EXCERPT_LIMITS"] = "Excerpts may omit exceptions, provisos, definitions, dates of effect and contrary authority. No qualifier, scope, date or contrary-authority check has been performed. Mid-sentence marking is approximate: an unmarked excerpt may still be incomplete. Read each passage in its source.",
        ["STATUS_PARTIAL_SENTENCE"] = "One or more excerpts may begin or end in the middle of a sentence.",
        ["OMISSION"] = "[… text omitted …]",
        ["STATUS_NO_VERIFIED_PASSAGES"] = "No proposed passage could be verified against the held sources.",
        ["STATUS_TEXT_QUALITY"] = "One or more quoted pages carry a text-quality flag (for example OCR); check the original page.",
        ["STATUS_GENERATED_TEXT_WITHHELD"] = "Generated explanation was withheld: it could not be verified.",
    }.ToFrozenDictionary(StringComparer.Ordinal);

    static readonly string VocabularyDigest = CanonicalJson.RecordSha256(
        new JsonObject(Vocabulary.OrderBy(kv => kv.Key, StringComparer.Ordinal).Select(kv => KeyValuePair.Create(kv.Key, (JsonNode?)JsonValue.Create(kv.Value)))))[..16];

    readonly IClaimEvidenceSource _source;
    [ThreadStatic] static Dictionary<(string, string, int), SourcePage?>? _pages;
    SourcePage? FetchOnce(QuoteAnchor a)
    {
        var key = (a.DocId, a.CopySha256, a.Page);
        if (_pages is null) return _source.Page(a.DocId, a.CopySha256, a.Page);
        if (!_pages.TryGetValue(key, out var p)) _pages[key] = p = _source.Page(a.DocId, a.CopySha256, a.Page);
        return p;
    }
    readonly IssuedPackRegistry _registry;
    /// Policy id + vocabulary digest: a pack issued under another policy or wording is not delivered.
    public string PolicyVersion { get; }

    public ClaimVerifier(IClaimEvidenceSource source, IssuedPackRegistry registry, string policyId = DefaultPolicyId)
    {
        _source = source; _registry = registry;
        PolicyVersion = policyId + "+vocab-" + VocabularyDigest;
    }

    public VerificationOutcome Verify(RequestContext ctx, IReadOnlyList<ProposedUnit> units)
    {
        var results = new List<UnitResult>();
        if (ctx is null || string.IsNullOrEmpty(ctx.ResponseId) || string.IsNullOrEmpty(ctx.Owner) || string.IsNullOrEmpty(ctx.Session)
            || !WellFormed(ctx.ResponseId) || !WellFormed(ctx.Owner) || !WellFormed(ctx.Session))
            return new(results, null, null, "INVALID_REQUEST_CONTEXT");
        if (units is null || units.Any(u => u is null)) return new(results, null, null, "MALFORMED_PROPOSAL");
        if (ctx.RequestedClass != PermittedAtV0)
        {
            foreach (var u in units) results.Add(new(u.Id ?? "", UnitVerdict.REJECTED, "CLASS_NOT_PERMITTED_AT_V0"));
            return new(results, null, null, "CLASS_NOT_PERMITTED_AT_V0");
        }
        if (units.Count > MaxUnits)
        {
            foreach (var u in units) results.Add(new(u.Id ?? "", UnitVerdict.REJECTED, "TOO_MANY_UNITS"));
            return new(results, null, null, "TOO_MANY_UNITS");
        }
        var ids = new HashSet<string>(StringComparer.Ordinal);
        _pages = new Dictionary<(string, string, int), SourcePage?>();   // R4: one fetch per page per Verify
        var accepted = new List<(QuoteAnchor A, SourcePage Src)>();
        bool withheldProse = false;
        int quoted = 0;
        foreach (var u in units)
        {
            if (string.IsNullOrEmpty(u.Id) || !ids.Add(u.Id)) { results.Add(new(u.Id ?? "", UnitVerdict.REJECTED, "DUPLICATE_OR_EMPTY_ID")); continue; }
            switch (u.Kind)
            {
                case UnitKind.SOURCE_QUOTATION:
                    (bool ok, string why, SourcePage? src) r;
                    try { r = CheckQuote(u); }
                    catch (Exception) { r = (false, "SOURCE_ERROR", null); }   // fail closed, typed
                    if (r.ok && quoted + u.Text.Length > MaxQuotedChars) r = (false, "QUOTE_BUDGET_EXCEEDED", null);
                    results.Add(new(u.Id, r.ok ? UnitVerdict.ACCEPTED : UnitVerdict.REJECTED, r.why));
                    if (r.ok) { accepted.Add((u.Anchor!, r.src!)); quoted += u.Text.Length; }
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
        if (accepted.Count == 0) return new(results, null, null, "NO_VERIFIED_PASSAGES");   // nothing registered
        EvidencePack pack; string sha;
        try { pack = Compose(ctx, accepted, withheldProse); sha = pack.Sha256(); }
        catch (Exception) { return new(results, null, null, "SOURCE_ERROR"); }   // fail closed (R4/R6: e.g. ill-formed page text)
        var (reference, refusal) = _registry.Put(pack, sha);
        return reference is null ? new(results, null, null, refusal) : new(results, reference, sha, null);
    }

    static bool WordChar(char c) => char.IsLetterOrDigit(c) || char.GetUnicodeCategory(c) is System.Globalization.UnicodeCategory.NonSpacingMark or System.Globalization.UnicodeCategory.SpacingCombiningMark;
    /// Characters that join two word parts into one token ("non-bailable", "member's", "and/or").
    static bool Joiner(char c) => c is '-' or '\u2010' or '\u2011' or '\'' or '\u2019' or '/';
    /// True when position i (between text[i-1] and text[i]) lies INSIDE a token: letters/digits on both sides, a joiner
    /// between word characters, or '.'/',' between digits ("1,000", "10.5").
    static bool InsideToken(string t, int i)
    {
        if (i <= 0 || i >= t.Length) return false;
        char l = t[i - 1], r = t[i];
        if (WordChar(l) && WordChar(r)) return true;
        if (Joiner(l) && WordChar(r) && i >= 2 && WordChar(t[i - 2])) return true;
        if (Joiner(r) && WordChar(l) && i + 1 < t.Length && WordChar(t[i + 1])) return true;
        if ((l is '.' or ',') && char.IsDigit(r) && i >= 2 && char.IsDigit(t[i - 2])) return true;
        if ((r is '.' or ',') && char.IsDigit(l) && i + 1 < t.Length && char.IsDigit(t[i + 1])) return true;
        return false;
    }
    static bool WellFormed(string s)
    {
        for (int i = 0; i < s.Length; i++)
        {
            if (char.IsHighSurrogate(s[i])) { if (i + 1 >= s.Length || !char.IsLowSurrogate(s[i + 1])) return false; i++; }
            else if (char.IsLowSurrogate(s[i])) return false;
        }
        return true;
    }
    static int Words(string s) { int n = 0; bool inW = false; foreach (var c in s) { bool w = WordChar(c); if (w && !inW) n++; inW = w; } return n; }

    /// The part of [start, end) that begins and ends where a quotation may: words cut by the edges are left out. End == start when
    /// nothing is left.
    public static (int Start, int End) OnWordBoundary(string text, int start, int end)
    {
        while (start < end && (char.IsWhiteSpace(text[start]) || Joiner(text[start]) || InsideToken(text, start)
                               || !WordChar(text[start]) && !char.IsPunctuation(text[start]) && !char.IsSymbol(text[start]))) start++;
        while (end > start && (char.IsWhiteSpace(text[end - 1]) || Joiner(text[end - 1]) || InsideToken(text, end))) end--;
        return (start, end);
    }

    (bool Ok, string Why, SourcePage? Src) CheckQuote(ProposedUnit u)
    {
        if (u.Anchor is not { } a) return (false, "NO_ANCHOR", null);
        if (string.IsNullOrEmpty(u.Text)) return (false, "EMPTY_QUOTE", null);
        var src = FetchOnce(a);
        if (src is null) return (false, "SOURCE_PAGE_NOT_FOUND", null);
        if (src.DocId != a.DocId || src.CopySha256 != a.CopySha256 || src.Page != a.Page) return (false, "SOURCE_IDENTITY_MISMATCH", null);
        if (!src.Servable) return (false, "SOURCE_NOT_SERVABLE", null);
        if (!src.QuotingPermitted) return (false, "QUOTING_NOT_PERMITTED", null);
        if (a.Start < 0 || a.End > src.Text.Length || a.Start >= a.End) return (false, "ANCHOR_OUT_OF_RANGE", null);
        var span = src.Text[a.Start..a.End];
        if (!string.Equals(span, u.Text, StringComparison.Ordinal)) return (false, "QUOTE_TEXT_MISMATCH", null);
        if (!WellFormed(span) || !WellFormed(src.Title)) return (false, "QUOTE_INVALID_UTF16", null);   // digests must not collide
        // token boundaries: no cut inside a word, a hyphenated or apostrophised token, or a number ("lawful" from
        // "unlawful", "bailable" from "non-bailable", "000" from "1,000"); no leading/trailing whitespace or joiner
        if (!WordChar(span[0]) && !char.IsPunctuation(span[0]) && !char.IsSymbol(span[0])) return (false, "QUOTE_NOT_ON_WORD_BOUNDARY", null);
        if (Joiner(span[0]) || Joiner(span[^1]) || char.IsWhiteSpace(span[^1])) return (false, "QUOTE_NOT_ON_WORD_BOUNDARY", null);
        if (InsideToken(src.Text, a.Start) || InsideToken(src.Text, a.End)) return (false, "QUOTE_NOT_ON_WORD_BOUNDARY", null);
        if (Words(span) < MinQuoteWords) return (false, "QUOTE_TOO_SHORT", null);
        return (true, "VERBATIM_MATCH", src);
    }

    // R2: CONSERVATIVE heuristics (a flag may be spurious; its absence is not an assurance of completeness, which the
    // pack states). Only '.', '!', '?' end a sentence; ';' and ':' never do (provisos follow them); a single line break
    // is a wrap, only a blank line is a boundary; a '.' after a number or a token of ≤ 3 letters ("s.", "No.", "Rs.",
    // "v.", "10.") may be an abbreviation and does not count; a sentence may continue across a page edge.
    static bool Terminal(string t, int dot)
    {
        if (t[dot] is '!' or '?') return true;
        if (t[dot] != '.') return false;
        int j = dot - 1, n = 0;
        while (j >= 0 && char.IsLetterOrDigit(t[j])) { if (char.IsDigit(t[j])) return false; j--; n++; }
        return n > 3;
    }
    static bool BlankLineBetween(string t, int from, int to)
    {
        int nl = 0;
        for (int i = from; i < to; i++) if (t[i] == '\n') nl++;
        return nl >= 2;
    }
    static bool StartsMid(string text, int start)
    {
        int i = start - 1;
        while (i >= 0 && char.IsWhiteSpace(text[i])) i--;
        if (i < 0) return true;                                                    // page edge: may continue a sentence
        if (BlankLineBetween(text, i + 1, start)) return false;
        return !(Terminal(text, i) && !char.IsLower(text[start]));
    }
    static bool EndsMid(string text, int end)
    {
        int last = end - 1;
        while (last > 0 && text[last] is '"' or '\u201D' or ')' or '\'' or '\u2019') last--;
        if (!Terminal(text, last)) return true;
        int i = end;
        while (i < text.Length && char.IsWhiteSpace(text[i])) i++;
        if (i >= text.Length) return false;                                        // page edge after a terminator
        if (BlankLineBetween(text, end, i)) return false;
        return char.IsLower(text[i]) || char.IsDigit(text[i]);
    }
    static readonly Encoding StrictUtf8 = new UTF8Encoding(encoderShouldEmitUTF8Identifier: false, throwOnInvalidBytes: true);
    internal static string PageDigest(SourcePage p) => Convert.ToHexString(SHA256.HashData(StrictUtf8.GetBytes(p.Text))).ToLowerInvariant();   // throws on lone surrogates

    EvidencePack Compose(RequestContext ctx, List<(QuoteAnchor A, SourcePage Src)> accepted, bool withheldProse)
    {
        var blocks = new List<PackBlock> { new("HEADING", Vocabulary["HEADING_SOURCES"]), new("STATUS", Vocabulary["STATUS_RESEARCH_ONLY"]), new("STATUS", Vocabulary["STATUS_EXCERPT_LIMITS"]) };
        bool partial = false;
        var pages = accepted
            .GroupBy(x => (x.A.DocId, x.A.CopySha256, x.A.Page))
            .OrderBy(g => g.Key.DocId, StringComparer.Ordinal).ThenBy(g => g.Key.CopySha256, StringComparer.Ordinal).ThenBy(g => g.Key.Page);
        foreach (var g in pages)
        {
            var src = g.First().Src;
            // merge overlapping or adjacent spans into one verbatim span from the source
            var merged = new List<(int S, int E)>();
            foreach (var (s, e) in g.Select(x => (x.A.Start, x.A.End)).OrderBy(x => x.Start).ThenBy(x => x.End))
            {
                if (merged.Count > 0 && s <= merged[^1].E) merged[^1] = (merged[^1].S, Math.Max(merged[^1].E, e));
                else merged.Add((s, e));
            }
            var digest = PageDigest(src);
            for (int i = 0; i < merged.Count; i++)
            {
                if (blocks.Any(b => b.Kind == "QUOTATION")) blocks.Add(new("OMISSION", Vocabulary["OMISSION"]));   // R3: between any two excerpts
                var (s, e) = merged[i];
                bool sm = StartsMid(src.Text, s), em = EndsMid(src.Text, e);
                partial |= sm || em;
                blocks.Add(new("QUOTATION", src.Text[s..e], src.DocId, src.CopySha256, src.Page, s, e, src.Title, src.TextQualityFlagged, digest, sm, em));
            }
        }
        if (partial) blocks.Add(new("STATUS", Vocabulary["STATUS_PARTIAL_SENTENCE"]));
        if (accepted.Any(x => x.Src.TextQualityFlagged)) blocks.Add(new("STATUS", Vocabulary["STATUS_TEXT_QUALITY"]));
        if (withheldProse) blocks.Add(new("STATUS", Vocabulary["STATUS_GENERATED_TEXT_WITHHELD"]));
        return new(ctx.ResponseId, ctx.Owner, ctx.Session, PermittedAtV0, blocks.AsReadOnly(), PolicyVersion);   // no caller holds the list
    }

    /// Delivery barrier and the ONLY way to obtain a pack (contract §4, SERVING_AND_REVOCATION_CONTRACT): resolve the
    /// ISSUER's record by reference (a caller-supplied pack is never trusted), require the presented digest, check owner
    /// and session, recompute the digest, check the effective policy version, and re-verify every quotation against the
    /// CURRENT sources (whole-page digest, title, quality flag, identity, servable, quotable). Any failure, including an
    /// exception from the source, denies the whole artifact.
    public DeliveryDecision Deliver(string packReference, string owner, string session, string presentedSha256)
    {
        if (string.IsNullOrEmpty(packReference) || _registry.Get(packReference) is not { } rec) return new(false, "NOT_ISSUED", null);
        var (pack, sha) = rec;
        if (string.IsNullOrEmpty(owner) || string.IsNullOrEmpty(session) || pack.Owner != owner || pack.Session != session) return new(false, "WRONG_OWNER_OR_SESSION", null);
        if (pack.Sha256() != sha) return new(false, "ISSUED_RECORD_DIGEST_MISMATCH", null);   // defence in depth: records are immutable
        if (presentedSha256 != sha) return new(false, "PRESENTED_DIGEST_MISMATCH", null);
        if (pack.PolicyVersion != PolicyVersion || pack.Class != PermittedAtV0) return new(false, "POLICY_CHANGED", null);
        try
        {
            foreach (var b in pack.Blocks)
            {
                if (b.Kind == "QUOTATION")
                {
                    var src = _source.Page(b.DocId!, b.CopySha256!, b.Page!.Value);
                    if (src is null || src.DocId != b.DocId || src.CopySha256 != b.CopySha256 || src.Page != b.Page || !src.Servable || !src.QuotingPermitted)
                        return new(false, "SOURCE_NO_LONGER_DELIVERABLE", null);
                    if (PageDigest(src) != b.PageTextSha256) return new(false, "SOURCE_TEXT_CHANGED", null);   // anywhere on the page
                    if (src.Title != b.Title || src.TextQualityFlagged != b.TextQualityFlagged) return new(false, "SOURCE_METADATA_CHANGED", null);
                }
                else if (!Vocabulary.Values.Contains(b.Text)) return new(false, "UNVOCABULARY_BLOCK", null);
            }
        }
        catch (Exception) { return new(false, "SOURCE_ERROR", null); }
        return new(true, "OK", pack);
    }
}
