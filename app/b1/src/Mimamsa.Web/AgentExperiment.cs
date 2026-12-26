// R1.1 retrieval experiments for the research agent (development only). Fable's retrieval finding (18 Dec): every reply
// carries six items in a fixed mix (statute lane, then plain ranking, two judgment places), so single-rule questions get
// off-point Regulations and judgment passages and multi-provision questions run out of statute places. These settings let
// a development instance vary that mix for measurement:
//   Mimamsa:Research:Agent:Experimental:LaneDivisor       statute lane takes max(LaneMin, k / LaneDivisor) of k candidates (default 3)
//   Mimamsa:Research:Agent:Experimental:LaneMin           (default 2)
//   Mimamsa:Research:Agent:Experimental:ReserveJudgments  judgment places kept in the shown evidence (default 2)
//   Mimamsa:Research:Agent:Experimental:ClauseCap         L1: one statutory item per clause after the base six, up to this total (0 = off; 7 to 10)
//   Mimamsa:Research:Agent:Experimental:Annexe            L2: 1 = proviso/explanation/exception annexe to shown provisions (default 0)
//   Mimamsa:Research:Agent:Experimental:MeaningAdmissible F1: 1 = a provision with no admissible passage takes no meaning slot (default 0)
//   Mimamsa:Research:Agent:Experimental:Applicability     PREREG_A: 0 off, 1 = A0 label only, 2 = A1 label and demotion out of the first six;
//                                                         PREREG_A3: 3 = provision-fact notes only (needs FactsTable; evidence unchanged);
//                                                         4 = as 3, unit notes rendered as incidental when the passage also prints a provision in force
//   Mimamsa:Research:Agent:Experimental:FactsTable        absolute path to facts_table.json (needed with Applicability 3)
//   Mimamsa:Research:Agent:Experimental:ClauseFusion      PREREG_R: 0 off, 1 = R1 fusion, 2 = R2 diversity cap, 3 = R1+R2, 5 = R3 (R1 only with 3 or more clauses), 9 = R4 (R1 with whole-question weight, top-3 protection, one passage per provision)
//   Mimamsa:Research:Agent:Experimental:ScopeTable        absolute path to scope_table.json (needed with Applicability)
//   Mimamsa:Research:Agent:Experimental:RankTerms         absolute path to l3_terms.json (needed with Applicability)
//   Mimamsa:Research:Agent:Experimental:Pool              L0: passages retrieved per query and candidate cap (default 0 = frozen 8 and 12)
//   Mimamsa:Research:Agent:Experimental:JudgmentsApart    PD-JB-01: 1 = the reply names the court passages, which the page then shows in a closed block below the law,
//                                                         unless the question names a held judgment (default 0 = one open list)
// Defaults are the frozen R1.1 values, so an instance without these keys behaves exactly as before. Any non-default value
// is refused when activation is enabled: an experiment never runs on a site.
namespace Mimamsa.Web;

public sealed record AgentExperiment(int LaneDivisor, int LaneMin, int ReserveJudgments, int Pool = 0, int ClauseCap = 0, int Annexe = 0, int MeaningAdmissible = 0, int Applicability = 0, string ScopeTable = "", string RankTerms = "", int ClauseFusion = 0, string FactsTable = "", int ServiceDemote = 0, string RemedyTable = "", string ImplementTable = "", int LaneAppend = 0, string DisposalTable = "", int ServiceNote = 0, int ServiceNamed = 0, int Carry = 0, int ImplementKinds = 0, int Vocab = 0, int Rel = 0, int QuestionMax = 1000, string RefTable = "", int Xr = 0, int VocabAdd = 0, int Further = 0, int QuestionSplit = 0, int Agree = 0, int IlSplit = 0, int IlRank = 10, int RemSplit = 0, int RemRank = 10, string ClarifyTable = "", string PresupposesTable = "", int LaneStart = 0, int NextPage = 0, int OwnProvision = 0, int Opening = 0, int AskFirst = 0, int JudgmentsApart = 0)
{
    public const string Prefix = "Mimamsa:Research:Agent:Experimental:";
    public static readonly AgentExperiment Default = new(3, 2, ResearchAgentHost.ImprovedJudgments);
    public bool IsDefault => this == Default;

    public static AgentExperiment From(Func<string, string?> conf, bool activationEnabled)
    {
        conf = ResearchProfile.Over(conf);   // an evaluated candidate started by name
        int Get(string k, int def, int min, int max)
        {
            if (conf(Prefix + k) is not { Length: > 0 } v) return def;
            if (!int.TryParse(v.Trim(), out var n) || n < min || n > max)
                throw new InvalidOperationException($"{Prefix}{k} must be an integer from {min} to {max}");
            return n;
        }
        var e = new AgentExperiment(Get("LaneDivisor", Default.LaneDivisor, 1, 10), Get("LaneMin", Default.LaneMin, 0, 20),
                                    Get("ReserveJudgments", Default.ReserveJudgments, 0, 6), Get("Pool", 0, 0, 48), Get("ClauseCap", 0, 0, 10), Get("Annexe", 0, 0, 1), Get("MeaningAdmissible", 0, 0, 1), Get("Applicability", 0, 0, 5),
                                    conf(Prefix + "ScopeTable")?.Trim() ?? "", conf(Prefix + "RankTerms")?.Trim() ?? "", Get("ClauseFusion", 0, 0, 9), conf(Prefix + "FactsTable")?.Trim() ?? "", Get("ServiceDemote", 0, 0, 1),
                                    conf(Prefix + "RemedyTable")?.Trim() ?? "", conf(Prefix + "ImplementTable")?.Trim() ?? "", Get("LaneAppend", 0, 0, 1),
                                    conf(Prefix + "DisposalTable")?.Trim() ?? "", Get("ServiceNote", 0, 0, 1), Get("ServiceNamed", 0, 0, 1), Get("Carry", 0, 0, 2), Get("ImplementKinds", 0, 0, 3), Get("Vocab", 0, 0, 3), Get("Rel", 0, 0, 4), Get("QuestionMax", 1000, 1000, 4000), conf(Prefix + "RefTable")?.Trim() ?? "", Get("Xr", 0, 0, 15), Get("VocabAdd", 0, 0, 7), Get("Further", 0, 0, 1), Get("QuestionSplit", 0, 0, 4000), Get("Agree", 0, 0, 3), Get("IlSplit", 0, 0, 3), Get("IlRank", 10, 1, 200), Get("RemSplit", 0, 0, 3), Get("RemRank", 10, 1, 500), conf(Prefix + "ClarifyTable")?.Trim() ?? "", conf(Prefix + "PresupposesTable")?.Trim() ?? "", Get("LaneStart", 0, 0, 3), Get("NextPage", 0, 0, 1), Get("OwnProvision", 0, 0, 1), Get("Opening", 0, 0, 1), Get("AskFirst", 0, 0, 2), Get("JudgmentsApart", 0, 0, 1));
        if (e.LaneStart == 2 && e.Further != 1) throw new InvalidOperationException($"{Prefix}LaneStart 2 needs {Prefix}Further 1 (PREREG_RQ)");
        if (e.PresupposesTable.Length > 0 && (!File.Exists(e.PresupposesTable) || e.Further != 1))
            throw new InvalidOperationException($"{Prefix}PresupposesTable must be an existing file and needs {Prefix}Further 1 (PREREG_PCA)");
        if (e.ClarifyTable.Length > 0 && (!File.Exists(e.ClarifyTable) || e.Further != 1))
            throw new InvalidOperationException($"{Prefix}ClarifyTable must be an existing file and needs {Prefix}Further 1 (PREREG_PCB)");
        if (e.DisposalTable.Length > 0 && !File.Exists(e.DisposalTable))
            throw new InvalidOperationException($"{Prefix}DisposalTable must be an existing file (PREREG_SR)");
        if (e.ImplementTable.Length > 0 && !File.Exists(e.ImplementTable))
            throw new InvalidOperationException($"{Prefix}ImplementTable must be an existing file (PREREG_IL)");
        if (e.RemedyTable.Length > 0 && !File.Exists(e.RemedyTable))
            throw new InvalidOperationException($"{Prefix}RemedyTable must be an existing file (PREREG_RL)");
        if (e.Applicability is 1 or 2 && (!File.Exists(e.ScopeTable) || !File.Exists(e.RankTerms)))
            throw new InvalidOperationException($"{Prefix}Applicability needs {Prefix}ScopeTable and {Prefix}RankTerms (existing files)");
        if (e.Applicability is 3 or 4 or 5 && !File.Exists(e.FactsTable))
            throw new InvalidOperationException($"{Prefix}Applicability 3 needs {Prefix}FactsTable (an existing file)");
        if (e.RemSplit == 1) throw new InvalidOperationException($"{Prefix}RemSplit 1 is not defined; use 2, or 3 to log ranks (PREREG_RMS)");
        if (e.ClauseCap is > 0 and < 7) throw new InvalidOperationException($"{Prefix}ClauseCap must be 0 or from 7 to 10");
        if (e.ClauseFusion is 4 or 6) throw new InvalidOperationException($"{Prefix}ClauseFusion 4 and 6 gate nothing; use 5 or 7");
        if (e.ClauseFusion == 8) throw new InvalidOperationException($"{Prefix}ClauseFusion 8 needs R1; use 9 (PREREG_R4)");
        if (e.Pool is > 0 and < 8) throw new InvalidOperationException($"{Prefix}Pool must be 0 or from 8 to 48");
        if (activationEnabled && !e.IsDefault)
            throw new InvalidOperationException("AGENT_EXPERIMENT_REFUSED: " + Prefix + "* are development settings and are refused with activation enabled");
        return e;
    }

    public override string ToString() => $"lane 1/{LaneDivisor} (min {LaneMin}), judgment places {ReserveJudgments}" + (Pool > 0 ? $", pool {Pool}" : "") + (ClauseCap > 0 ? $", clause lanes to {ClauseCap}" : "") + (Annexe > 0 ? ", proviso annexe" : "") + (MeaningAdmissible > 0 ? ", admissible meaning slots" : "") + (Applicability == 1 ? ", applicability label" : Applicability == 2 ? ", applicability label and demotion" : Applicability == 3 ? ", provision-fact notes (A3)" : Applicability == 4 ? ", provision-fact notes (A3, incidental rendering)" : Applicability == 5 ? ", provision-fact notes (A3, incidental rendering, heading notes only where the heading is not printed)" : "") + (ClauseFusion > 0 ? $", clause fusion {ClauseFusion}" : "") + (ServiceDemote > 0 ? ", other-service passages last for Army questions (S-D)" : "") + (RemedyTable.Length > 0 ? ", remedy lane (PREREG_RL)" : "") + (ImplementTable.Length > 0 ? ", implementing-rule lane (PREREG_IL)" : "") + (LaneAppend > 0 ? ", lanes appended after the base items" : "") + (DisposalTable.Length > 0 ? ", disposal-route lane (PREREG_SR)" : "") + (ServiceNote > 0 ? ", other-service title note for Army questions (PREREG_V)" : "") + (ServiceNamed > 0 ? ", question service from named words only, else Army (PREREG_SD2)" : "") + (Carry == 1 ? ", lane carry-through LC1 (PREREG_LC)" : Carry == 2 ? ", lane carry-through LC1b, with two below the cut (PREREG_LC)" : "") + (ImplementKinds > 0 ? $", implementing-rule reference kinds IX{ImplementKinds} (PREREG_IL_X)" : "") + (Vocab > 0 ? $", vocabulary expansion VOC{Vocab} (PREREG_VOC: 1 glossary v1, 2 abbreviations, 3 both)" : "") + (Rel > 0 ? $", printed cross-reference lane REL{Rel} (PREREG_REL)" : "") + (QuestionMax != 1000 ? $", question limit {QuestionMax} characters (N1)" : "") + (Xr > 0 ? $", reference typology XR{Xr} (PREREG_XR: 1 note, 2 append, 4 skip passages holding a shown provision, 8 carry the carried provision's own limitation targets or do not carry it)" : "") + (VocabAdd > 0 ? $", added legal-term searches B1-{VocabAdd} (PREREG_B1: 1 glossary, 2 abbreviations, 4 the question's service context and S-D2 order)" : "") + (Further == 1 ? ", added-search and relationship items under a separate further_provisions field (PREREG_FP)" : "") + (QuestionSplit > 0 ? $", question sentences searched on their own above {QuestionSplit} characters (N2)" : "") + (Agree > 0 ? $", further provisions by agreement AG{Agree} (PREREG_AG: 1 two searches, 2 words and meaning, 3 both)" : "") + (IlSplit > 0 ? $", implementing rules placed ILS{IlSplit}, rank {IlRank} (PREREG_ILS; 3 = ranks logged only)" : "") + (RemSplit > 0 ? $", remedy provisions placed RMS{RemSplit}, rank {RemRank} (PREREG_RMS; 3 = ranks logged only)" : "") + (ClarifyTable.Length > 0 ? ", one optional clarification offered beside the reply (PREREG_PCB)" : "") + (PresupposesTable.Length > 0 ? ", notes on what a further provision presupposes (PREREG_PCA)" : "") + (JudgmentsApart == 1 ? ", court passages in a closed block of their own (PD-JB-01)" : "");
}
