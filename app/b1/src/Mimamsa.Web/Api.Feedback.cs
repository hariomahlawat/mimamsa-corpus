// R1 scope: user feedback for later improvement. Any signed-in user may submit; only Admin may export.
//   POST /api/feedback {kind, comment?, response_id?, page?}   GET /api/admin/feedback (JSONL download)
// Stored append-only as JSONL under Mimamsa:Feedback:Path (default <site>/feedback/feedback.jsonl), one line per item,
// with the user id (not the username), time, kind, an optional research response id or app path, and a bounded comment.
// Comments are user text: never rendered as HTML, never fed to the model, never logged elsewhere.
using System.Text.Json.Nodes;

namespace Mimamsa.Web;

public sealed class FeedbackStore(string path)
{
    public static readonly string[] Kinds = ["helpful", "not_helpful", "wrong_citation", "missing_source", "wrong_answer", "other"];
    readonly object _gate = new();
    public string Path { get; } = System.IO.Path.GetFullPath(path);

    public const long MaxBytes = 20L * 1024 * 1024;   // review: bounded store; Admin exports and archives it

    public bool Append(JsonObject o)
    {
        var line = o.ToJsonString() + "\n";
        lock (_gate)
        {
            if (File.Exists(Path) && new FileInfo(Path).Length + line.Length > MaxBytes) return false;
            Directory.CreateDirectory(System.IO.Path.GetDirectoryName(Path)!);
            using var fs = new FileStream(Path, FileMode.Append, FileAccess.Write, FileShare.Read);
            var b = System.Text.Encoding.UTF8.GetBytes(line);
            fs.Write(b); fs.Flush(flushToDisk: true);
        }
        return true;
    }

    public byte[] ReadAll() { lock (_gate) return File.Exists(Path) ? File.ReadAllBytes(Path) : []; }
}

public static partial class Api
{
    static void MapFeedback(WebApplication app, FeedbackStore store)
    {
        app.MapPost("/api/feedback", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Writer(ctx, s); if (err is not null) return err;
            var b = await Body(ctx);
            string? Str(string k, int max) => b?[k] is JsonValue v && v.TryGetValue<string>(out var x) ? (x.Length > max ? x[..max] : x).Trim() : null;
            var kind = Str("kind", 40);
            if (kind is null || !FeedbackStore.Kinds.Contains(kind)) return Json(new { error = "kind must be one of: " + string.Join(", ", FeedbackStore.Kinds) }, 400);
            var comment = Str("comment", 2000);
            var rid = Str("response_id", 64); if (rid is not null && !System.Text.RegularExpressions.Regex.IsMatch(rid, "^[A-Za-z0-9-]{1,64}$")) rid = null;
            var page = Str("page", 300); if (page is not null && !page.StartsWith('/')) page = null;
            var stored = store.Append(new JsonObject
            {
                ["at"] = DateTimeOffset.UtcNow.ToString("O"), ["user_id"] = p!.UserId, ["kind"] = kind,
                ["response_id"] = rid, ["page"] = page, ["comment"] = string.IsNullOrEmpty(comment) ? null : comment,
            });
            if (!stored) return Json(new { error = "The feedback store is full; ask an Admin to export and archive it." }, 507);
            await s.Identity.AuditAsync(p.UserId, "feedback", rid ?? "", kind);
            return Json(new { ok = true }, 201);
        });

        app.MapGet("/api/admin/feedback", async (HttpContext ctx, AppServices s) =>
        {
            var (p, err) = await Admin(ctx, s, post: false); if (err is not null) return err;
            await s.Identity.AuditAsync(p!.UserId, "feedback_export", "", "");
            return Results.File(store.ReadAll(), "application/x-ndjson", "mimamsa-feedback.jsonl");
        });
    }
}
