// C16-IR97-01 (independent review, 2026-12-06): a served slot is bound to (knowledge id, model release id), and its scorer
// to exactly that model release. Real activation engine, participant, GenerationHost and VerifiedVectors; the slot loader
// applies SlotModelBinding exactly as Program.LoadSlot does. Two distinguishable models: M1 (ModelReleaseBuilder.ModelSha)
// and M2 (another model sha); M1b is a second release of M1's model. Before the fix a MODELS transition M1 -> M2 reached
// OPEN and pinned M2 with semantic search while every request was still scored with M1's vectors.
using System.Text;
using Mimamsa.Core.Activation;
using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Mimamsa.Hybrid;
using Mimamsa.Tests.Activation;
using Mimamsa.Web;

namespace Mimamsa.Tests;

public class C16IrModelBindingTests
{
    const string M1 = "M-ir-bind-1", M1b = "M-ir-bind-1b", M2 = "M-ir-bind-2";
    static readonly byte[] ModelB = Encoding.ASCII.GetBytes("mimamsa ir97-01 second test model (distinguishable from M1)");
    static string ShaB => Convert.ToHexStringLower(System.Security.Cryptography.SHA256.HashData(ModelB));
    static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow);

    sealed class Rig : IDisposable
    {
        public FixtureSite Site = null!;
        public string G = null!;
        public string RelDir = null!;
        public ActivationParticipant Participant = null!;
        public GenerationHost Host = null!;
        public ActivationEngine Engine = null!;
        public HashEmbedder Embedder = null!;

        /// A slot as Program.LoadSlot builds it: (knowledge, models) key, scorer bound by SlotModelBinding.
        public GenerationSlot Load(string key)
        {
            var (k, m) = SlotModelBinding.Parse(key);
            if (k != G) return new GenerationSlot { Id = k, Models = m };   // the lexical-only fixture generation L1
            var g = GenerationStore.Load(Site.Root, null, TextStoreOptions.Memory, null, k, includeLocallyExcluded: true);
            var ix = SearchIndex.Build(g);
            var r = SlotModelBinding.Scorer(Site.Layout, g, ix, Embedder, m, "test", VerifiedVectors.QueryEmbedding.Default);   // throws MODEL_NOT_SERVABLE
            return new GenerationSlot { Id = k, Models = m, SemanticBound = r.Scorer is not null, Payload = r, OnRelease = () => ix.Release() };
        }

        public void Start(HashEmbedder emb)
        {
            Embedder = emb;
            Participant = new ActivationParticipant(new SiteInspector(Site.Layout, Site.NewReader()));
            Host = new GenerationHost(Load) { BudgetWait = TimeSpan.FromSeconds(5) };
            var head = Site.Layout.ReadPointer("KNOWLEDGE")!;
            try { Host.Install(Load(Host.KeyFor(head, Site.Layout.ReadPointer("MODELS")))); }
            catch (ModelNotServableException) { }   // as Program: the start-up slot is not served
            Host.AttachTo(Participant);
            Participant.LoadHead();
            Engine?.Dispose();
            Engine = new ActivationEngine(new ActivationEngineOptions
            {
                Site = Site.Layout, WriterId = "ir97-01", Database = Site.Db, Exclusions = Site.NewReader(), Production = false,
                Participant = new DirectParticipantLink(Participant), Disk = new FixedDiskProbe(1L << 40),
            });
            Engine.AcquireLock();
            if (Engine.NeedsRecovery()) Engine.Recover();
        }

        public void Dispose()
        {
            try { Engine?.ReleaseLock(); } catch { }
            Engine?.Dispose();
            Site.Dispose();
            TestDirs.Delete(RelDir);
        }
    }

    static Rig NewRig(string label)
    {
        var (site, g) = C16S3bModelTests.Site(label);
        var rig = new Rig { Site = site, G = g, RelDir = Path.Combine(site.Root, "..", Path.GetFileName(site.Root) + "-mrel") };
        var key = new DevRegisterKey();
        var trust = TrustList.Parse(DevRegisterKey.TrustList((key, ["model"], false)));
        var gen = GenerationStore.Load(site.Root, null, TextStoreOptions.Memory, null, g);
        foreach (var (id, bytes) in new[] { (M1, ModelReleaseBuilder.ModelBytes), (M1b, ModelReleaseBuilder.ModelBytes), (M2, ModelB) })
        {
            var rel = ModelReleaseBuilder.Write(Path.Combine(rig.RelDir, id), id, [gen], key.Sign, modelBytes: bytes);
            var rep = ModelStaging.VerifyAndStage(site.Layout, rel, trust, false, Today, ModelReleaseBuilder.TestLoader(), S3b.Contracts());
            Assert.True(rep.Ok, id + ": " + string.Join("; ", rep.Issues));
        }
        return rig;
    }

    sealed class Request { public ReaderPin Pin = null!; public GenerationSlot? Slot; }
    static Request PinAndLease(Rig rig) { var p = rig.Participant.Pin(); return new Request { Pin = p, Slot = rig.Host.Acquire(rig.Host.KeyFor(p.Knowledge, p.Models)) }; }
    static string? ScorerSource(GenerationSlot s) => (s.Payload as VerifiedVectors.Result)?.Source;

    [Fact]
    public void A_model_only_transition_to_another_model_is_refused_at_PREPARE_and_the_old_pair_keeps_serving()
    {
        using var rig = NewRig("ir97-01-refuse");
        rig.Start(new HashEmbedder(ModelReleaseBuilder.ModelSha));
        rig.Engine.Transition("MODELS", M1);
        rig.Engine.Transition("KNOWLEDGE", rig.G);
        var inflight = PinAndLease(rig);
        Assert.Equal(M1, inflight.Pin.Models);
        Assert.True(inflight.Pin.SemanticSearch && inflight.Slot!.SemanticBound);
        Assert.Equal("installed model " + M1, ScorerSource(inflight.Slot));

        var ex = Assert.Throws<ActivationRefused>(() => rig.Engine.Transition("MODELS", M2));
        Assert.Equal("PARTICIPANT_NOT_PREPARED", ex.Code);
        Assert.Equal(M1, rig.Site.Layout.ReadPointer("MODELS"));
        var after = PinAndLease(rig);
        Assert.Equal(M1, after.Pin.Models);
        Assert.Equal("installed model " + M1, ScorerSource(after.Slot!));
        Assert.False(inflight.Slot.Released);
        rig.Host.ReleaseLease(inflight.Slot); rig.Participant.Unpin(inflight.Pin);
        rig.Host.ReleaseLease(after.Slot!); rig.Participant.Unpin(after.Pin);
    }

    [Fact]
    public void A_model_only_transition_rebinds_the_slot_and_scorer_to_the_new_release_and_an_in_flight_request_keeps_its_own()
    {
        using var rig = NewRig("ir97-01-rebind");
        rig.Start(new HashEmbedder(ModelReleaseBuilder.ModelSha));
        rig.Engine.Transition("MODELS", M1);
        rig.Engine.Transition("KNOWLEDGE", rig.G);
        var inflight = PinAndLease(rig);                                   // pinned to (G, M1) before the switch
        Assert.Equal("installed model " + M1, ScorerSource(inflight.Slot!));

        rig.Engine.Transition("MODELS", M1b);                             // same model, another release: servable
        var r2 = PinAndLease(rig);
        Assert.Equal(M1b, r2.Pin.Models);
        Assert.True(r2.Pin.SemanticSearch && r2.Slot!.SemanticBound);
        Assert.Equal("installed model " + M1b, ScorerSource(r2.Slot));    // scored with M1b's vectors, not M1's
        Assert.NotSame(inflight.Slot, r2.Slot);
        Assert.Equal("installed model " + M1, ScorerSource(inflight.Slot!));   // the in-flight request keeps (G, M1)
        Assert.False(inflight.Slot!.Released);
        Assert.NotEmpty(((VerifiedVectors.Result)r2.Slot.Payload!).Scorer!.TopK("written notice of the hearing", 3));
        rig.Host.ReleaseLease(inflight.Slot); rig.Participant.Unpin(inflight.Pin);
        rig.Host.ReleaseLease(r2.Slot); rig.Participant.Unpin(r2.Pin);
        Assert.True(inflight.Slot.Released);                               // (G, M1) released once its last request left

        rig.Engine.Transition("MODELS", M1, "ROLLBACK");                   // rollback: back to M1, re-bound
        var r3 = PinAndLease(rig);
        Assert.Equal(M1, r3.Pin.Models);
        Assert.Equal("installed model " + M1, ScorerSource(r3.Slot!));
        rig.Host.ReleaseLease(r3.Slot!); rig.Participant.Unpin(r3.Pin);
    }

    [Fact]
    public void A_restart_onto_a_pair_this_process_cannot_score_does_not_serve_and_a_matching_process_serves_it_bound()
    {
        using var rig = NewRig("ir97-01-restart");
        rig.Start(new HashEmbedder(ShaB));                                 // a process embedding with M2's model
        rig.Engine.Transition("MODELS", M2);
        rig.Engine.Transition("KNOWLEDGE", rig.G);
        var r = PinAndLease(rig);
        Assert.Equal(M2, r.Pin.Models);
        Assert.Equal("installed model " + M2, ScorerSource(r.Slot!));
        rig.Host.ReleaseLease(r.Slot!); rig.Participant.Unpin(r.Pin);
        rig.Engine.ReleaseLock();

        // restart with an embedder of the OTHER model: the head (G, M2) is never served with M1's model
        rig.Start(new HashEmbedder(ModelReleaseBuilder.ModelSha));
        Assert.False(rig.Participant.IsServing());
        Assert.Throws<ActivationRefused>(() => rig.Participant.Pin());
        rig.Engine.ReleaseLock();
        // restart with the matching embedder: served, bound to M2
        rig.Start(new HashEmbedder(ShaB));
        var r2 = PinAndLease(rig);
        Assert.Equal("installed model " + M2, ScorerSource(r2.Slot!));
        rig.Host.ReleaseLease(r2.Slot!); rig.Participant.Unpin(r2.Pin);
    }

    [Fact]
    public void The_scorer_of_a_pair_is_built_only_from_that_model_release()
    {
        using var rig = NewRig("ir97-01-scorer");
        var g = GenerationStore.Load(rig.Site.Root, null, TextStoreOptions.Memory, null, rig.G, includeLocallyExcluded: true);
        var ix = SearchIndex.Build(g);
        var embA = new HashEmbedder(ModelReleaseBuilder.ModelSha);
        var q = VerifiedVectors.QueryEmbedding.Default;
        Assert.Equal("installed model " + M1b, SlotModelBinding.Scorer(rig.Site.Layout, g, ix, embA, M1b, "t", q).Source);
        Assert.Equal("installed model " + M1, SlotModelBinding.Scorer(rig.Site.Layout, g, ix, embA, M1, "t", q).Source);
        Assert.StartsWith("MODEL_NOT_SERVABLE", Assert.Throws<ModelNotServableException>(() => SlotModelBinding.Scorer(rig.Site.Layout, g, ix, embA, M2, "t", q)).Message);
        Assert.Null(VerifiedVectors.Load(rig.Site.Root, g, ix, embA, "t", q, modelRelease: M2).Scorer);     // never another release's vectors
        Assert.Equal("installed model " + M2, SlotModelBinding.Scorer(rig.Site.Layout, g, ix, new HashEmbedder(ShaB), M2, "t", q).Source);
        Assert.Null(SlotModelBinding.Scorer(rig.Site.Layout, g, ix, embA, null, "t", q).Scorer);            // no model: lexical-only
        ix.Release();
    }
}
