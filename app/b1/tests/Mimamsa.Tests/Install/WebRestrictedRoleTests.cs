// R1.1 5.5: the web service runs as the restricted <prefix>web role. Setup creates the web's tables as the OWNER
// (WebSchema.EnsureAsync, i.e. `Mimamsa.Web --ensure-schema --web-role <role>`); the web then starts with
// Mimamsa:DbSchema = setup and runs no DDL. Live PostgreSQL, DISPOSABLE c16s3c_ database and roles only, using the
// real db-setup grants.
using System.Text.Json.Nodes;
using Mimamsa.Core.Delivery;
using Mimamsa.Core.Graph;
using Mimamsa.Core.Identity;
using Mimamsa.Core.Install;
using Mimamsa.Core.Studio;
using Npgsql;

namespace Mimamsa.Tests.Install;

public class WebRestrictedRoleTests
{
    static async Task<int> ServerVersion(string dsn)
    {
        await using var c = new NpgsqlConnection(dsn); await c.OpenAsync();
        await using var q = new NpgsqlCommand("SELECT current_setting('server_version_num')::int", c);
        return (int)(await q.ExecuteScalarAsync())!;
    }

    [Fact]
    public async Task The_web_runs_as_its_restricted_role_after_setup_creates_the_schema()
    {
        if (!S3cPg.Available) return;
        var r = S3cPg.Rand();
        string prefix = $"c16s3c_{r}_", app = prefix + "app";
        var roles = SiteRoles.For(prefix);
        var b = S3cDirs.New("webrole");
        try
        {
            var cfg = S3cDirs.Config(b, db: app, prefix: prefix);
            var cf = Path.Combine(b, "install.json"); File.WriteAllBytes(cf, cfg.SourceBytes);
            var admin = "S3C_TEST_ADMIN_" + r.ToUpperInvariant(); Environment.SetEnvironmentVariable(admin, S3cPg.AdminDsn("postgres"));
            var owner = "S3C_TEST_OWNER_" + r.ToUpperInvariant(); Environment.SetEnvironmentVariable(owner, S3cPg.OwnerDsn("postgres"));
            var secrets = Path.Combine(b, "secrets");
            var sw = new StringWriter();
            Assert.True(InstallCli.Run(["db-setup", "--config", cf, "--admin-env", admin, "--owner-env", owner, "--secrets", secrets, "--create-db"], sw) == 0, sw.ToString());
            var pg17 = await ServerVersion(S3cPg.OwnerDsn(app)) >= 170000;

            // Setup, as the owner
            await using (var ods = NpgsqlDataSource.Create(S3cPg.OwnerDsn(app)))
            {
                if (pg17) await WebSchema.EnsureAsync(ods, roles.Web);
                else
                {
                    await WebSchema.EnsureAsync(ods);
                    Assert.StartsWith("WEB_ROLE_NEEDS_POSTGRESQL_17", (await Assert.ThrowsAsync<InvalidOperationException>(() => WebSchema.EnsureAsync(ods, roles.Web))).Message);
                }
            }

            // the web, as <prefix>web
            var pw = File.ReadAllText(Path.Combine(secrets, roles.Web + ".pw")).Trim();
            await using var ws = NpgsqlDataSource.Create(S3cPg.RoleDsn(app, roles.Web, pw));
            // it really is restricted: the DDL it used to run at start is refused
            var denied = await Assert.ThrowsAsync<PostgresException>(() => new IdentityStore(ws).EnsureSchemaAsync());
            Assert.Equal("42501", denied.SqlState);
            // ... and everything it does at start and while serving works without it
            var ledger = new CreditLedger(ws, new CreditConfig(1_000_000, 100_000, 1_000));
            await ledger.InitAsync(resetForTest: false, createSchema: false);
            var policy = new PolicyStore(ws);
            await policy.SyncCopiesAsync([("doc-1", new string('a', 64), 10L)]);
            var (_, epoch, _) = await policy.LoadAsync();
            Assert.True(epoch >= 1);
            Assert.True(await new IdentityStore(ws).CreateUserAsync("admin-" + r, "Admin", "correct horse battery staple " + r, 1000));
            Assert.NotNull(new StudioStore(ws));
            if (pg17)
            {
                var g = GraphBuilder.Build(Syn.Gen) with { GenerationId = "gen-webrole" };
                var store = new GraphStore(ws);
                Assert.True(await store.PublishAsync(g));            // COPY + ANALYZE through MAINTAIN, no ownership
                Assert.True((await store.VerifyAsync(g)).ok);
            }
        }
        finally
        {
            try { await S3cPg.DropDbAsync(app); } catch (Exception e) { Console.Error.WriteLine("cleanup db: " + e.GetType().Name); }
            foreach (var role in roles.All) try { await S3cPg.DropRoleAsync(role); } catch (Exception e) { Console.Error.WriteLine("cleanup role: " + e.GetType().Name); }
            S3cDirs.Delete(b);
        }
    }
}
