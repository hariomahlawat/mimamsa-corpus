// R1.1 retrieval experiments for the research agent (development only). Fable's retrieval finding (18 Dec): every reply
// carries six items in a fixed mix (statute lane, then plain ranking, two judgment places), so single-rule questions get
// off-point Regulations and judgment passages and multi-provision questions run out of statute places. These settings let
// a development instance vary that mix for measurement:
//   Mimamsa:Research:Agent:Experimental:LaneDivisor       statute lane takes max(LaneMin, k / LaneDivisor) of k candidates (default 3)
//   Mimamsa:Research:Agent:Experimental:LaneMin           (default 2)
//   Mimamsa:Research:Agent:Experimental:ReserveJudgments  judgment places kept in the shown evidence (default 2)
//   Mimamsa:Research:Agent:Experimental:MeaningClauses    search by meaning per clause, at most N clauses (default 0 = off)
// Defaults are the frozen R1.1 values, so an instance without these keys behaves exactly as before. Any non-default value
// is refused when activation is enabled: an experiment never runs on a site.
namespace Mimamsa.Web;

public sealed record AgentExperiment(int LaneDivisor, int LaneMin, int ReserveJudgments, int MeaningClauses = 0)
{
    public const string Prefix = "Mimamsa:Research:Agent:Experimental:";
    public static readonly AgentExperiment Default = new(3, 2, ResearchAgentHost.ImprovedJudgments);
    public bool IsDefault => this == Default;

    public static AgentExperiment From(Func<string, string?> conf, bool activationEnabled)
    {
        int Get(string k, int def, int min, int max)
        {
            if (conf(Prefix + k) is not { Length: > 0 } v) return def;
            if (!int.TryParse(v.Trim(), out var n) || n < min || n > max)
                throw new InvalidOperationException($"{Prefix}{k} must be an integer from {min} to {max}");
            return n;
        }
        var e = new AgentExperiment(Get("LaneDivisor", Default.LaneDivisor, 1, 10), Get("LaneMin", Default.LaneMin, 0, 20),
                                    Get("ReserveJudgments", Default.ReserveJudgments, 0, 6), Get("MeaningClauses", 0, 0, 6));
        if (e.MeaningClauses == 1) throw new InvalidOperationException(Prefix + "MeaningClauses is 0 (off) or from 2 to 6");
        if (activationEnabled && !e.IsDefault)
            throw new InvalidOperationException("AGENT_EXPERIMENT_REFUSED: " + Prefix + "* are development settings and are refused with activation enabled");
        return e;
    }

    public override string ToString() => $"lane 1/{LaneDivisor} (min {LaneMin}), judgment places {ReserveJudgments}" + (MeaningClauses >= 2 ? $", meaning by clause (max {MeaningClauses})" : "");
}
