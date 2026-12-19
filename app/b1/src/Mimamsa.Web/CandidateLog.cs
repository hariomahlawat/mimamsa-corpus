// R1.1 diagnostic D1 (development only; Fable/Opus pre-registration 19 Dec). The research view picks its evidence from a
// short candidate pool built per planned query (statute lane, then plain passage ranking). This setting appends one JSON
// line per research question to a local file: the planned queries, each query's ranked candidates with the lane they came
// from, and the evidence finally shown. It changes no ranking or selection; it only records them.
//   Mimamsa:Research:Agent:Experimental:CandidateLog   absolute path of the JSONL file (default: off)
// Refused when activation is enabled. Research questions run one at a time (ResearchAgentHost.RunExclusive), so the
// per-question trace is not mixed between requests.
using System.Text.Json;

namespace Mimamsa.Web;

public static class CandidateLog
{
    public const string Key = "Mimamsa:Research:Agent:Experimental:CandidateLog";
    static readonly object Gate = new();

    /// The log file when this development instance records candidate pools; null when off.
    public static string? Path { get; private set; }

    public static string? From(Func<string, string?> conf, bool activationEnabled)
    {
        if (conf(Key) is not { Length: > 0 } v) return null;
        if (activationEnabled)
            throw new InvalidOperationException("AGENT_EXPERIMENT_REFUSED: " + Key + " is a development setting and is refused with activation enabled");
        if (!System.IO.Path.IsPathFullyQualified(v.Trim()))
            throw new InvalidOperationException(Key + " must be an absolute file path");
        return v.Trim();
    }

    public static void Enable(string? path) => Path = path;

    /// Lines that could not be written (missing folder, no permission, disk full). A diagnostic never fails a reply.
    public static int Failures { get; private set; }

    public static void Append(object record)
    {
        if (Path is not { } p) return;
        try
        {
            var line = JsonSerializer.Serialize(record) + "\n";
            lock (Gate) File.AppendAllText(p, line);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or NotSupportedException or System.Security.SecurityException)
        {
            lock (Gate) { if (Failures++ == 0) Console.Error.WriteLine("research agent DIAGNOSTIC: candidate log not written (" + ex.GetType().Name + "); later failures are counted only"); }
        }
    }
}
