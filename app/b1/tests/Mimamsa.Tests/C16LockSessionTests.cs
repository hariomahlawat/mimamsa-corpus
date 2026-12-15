// MKR1-ACT-02 (found by the full-scale journey re-run of the independent re-review round): the KNOWLEDGE staged-evidence
// re-validation ran on the activation tool's advisory-lock session OUTSIDE LOCK.guard, while the writer keep-alive was
// active. A beat's Verify() on the same session collided with it (NpgsqlOperationInProgressException -> LOCK_LOST ->
// KEEPALIVE_FAILED), aborting a valid switch at MKR-1 scale, where the evidence export takes seconds.
// Deterministic reproduction: the lock session is held busy (an open reader, exactly the state a beat's Verify or the
// evidence export leaves it in mid-statement) and the other user runs. No timing.
using Mimamsa.Core.Activation;
using Mimamsa.Core.Knowledge;
using Npgsql;

namespace Mimamsa.Tests;

[Collection("service")]
public class C16LockSessionTests
{
    static System.Text.Json.Nodes.JsonObject Evidence() =>
        new() { ["staging_schema"] = KnowledgeAllowlist.StagingSchema(1), ["active_schema"] = KnowledgeAllowlist.ActiveSchema(1), ["tables"] = new System.Text.Json.Nodes.JsonObject() };

    [Fact]
    public async Task Staged_evidence_revalidation_never_uses_the_advisory_lock_session()
    {
        var name = "c16b03_locksess_" + TestPg.Rand();
        await TestPg.CreateDbAsync(name);
        try
        {
            using var pg = new PgAdvisoryLock(TestPg.OwnerDsn(name), key: 0x5252_4C53);
            Assert.True(pg.TryAcquire(takeover: false));
            var db = new KnowledgeActivationDatabase(() => pg.Connection, () => { var ec = new NpgsqlConnection(TestPg.OwnerDsn(name)); ec.Open(); return ec; }, _ => 1);
            // the lock session is mid-statement (as during a beat's Verify)
            using (var busy = new NpgsqlCommand("SELECT generate_series(1, 10)", pg.Connection))
            using (var r = busy.ExecuteReader())
            {
                Assert.True(r.Read());
                var why = db.StagedEvidenceProblem("gen-1", Evidence());   // pre-fix: "Connection is busy" (the journey: NpgsqlOperationInProgressException)
                Assert.StartsWith("no staged knowledge rows for gen-1", why);
            }
            pg.Verify();   // the lock session is intact and still holds the lock
        }
        finally { await TestPg.DropDbAsync(name); }
    }
}
