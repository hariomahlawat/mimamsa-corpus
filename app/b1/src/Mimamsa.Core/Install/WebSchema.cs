// R1.1 5.5: the web's PostgreSQL tables are created by Setup as the database OWNER (`Mimamsa.Web --ensure-schema`), so the
// web service itself can run as the restricted `<prefix>web` role, which db-setup grants DML only (no CREATE). The web
// then starts with Mimamsa:DbSchema = "setup" and runs no DDL. The owner's default privileges (db-setup) give the web
// role SELECT/INSERT/UPDATE/DELETE on every table created here.
using Npgsql;

namespace Mimamsa.Core.Install;

public static class WebSchema
{
    /// maintainRole: the web role granted MAINTAIN on the graph tables (PostgreSQL 17+), so that it can refresh their
    /// planner statistics after publishing a generation's graph without owning them (GraphStore.AnalyzeAsync).
    public static async Task EnsureAsync(NpgsqlDataSource owner, string? maintainRole = null)
    {
        await new Mimamsa.Core.Identity.IdentityStore(owner).EnsureSchemaAsync();
        await new Mimamsa.Core.Delivery.PolicyStore(owner).EnsureSchemaAsync();
        await new Mimamsa.Core.Studio.StudioStore(owner).EnsureSchemaAsync();
        await new Mimamsa.Core.Graph.GraphStore(owner).EnsureSchemaAsync();
        await using var c = await owner.OpenConnectionAsync();
        await using (var cmd = new NpgsqlCommand(Mimamsa.Core.Delivery.CreditLedger.Schema, c)) await cmd.ExecuteNonQueryAsync();
        if (maintainRole is null) return;
        await using (var v = new NpgsqlCommand("SELECT current_setting('server_version_num')::int", c))
            if ((int)(await v.ExecuteScalarAsync())! < 170000)
                throw new InvalidOperationException("WEB_ROLE_NEEDS_POSTGRESQL_17: the restricted web role refreshes graph statistics through the MAINTAIN privilege (PostgreSQL 17 or later)");
        var q = new NpgsqlCommandBuilder().QuoteIdentifier(maintainRole);
        await using (var g = new NpgsqlCommand($"GRANT MAINTAIN ON graph_generation, graph_nodes, graph_edges TO {q}", c)) await g.ExecuteNonQueryAsync();
    }

    /// The web runs no DDL when Setup owns the schema.
    public static bool ManagedBySetup(string? configured) => string.Equals(configured, "setup", StringComparison.OrdinalIgnoreCase);
}
