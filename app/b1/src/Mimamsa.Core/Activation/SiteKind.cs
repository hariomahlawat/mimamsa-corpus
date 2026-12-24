namespace Mimamsa.Core.Activation;

/// What a site is, written once in the site folder when it is installed. Every program that opens the site reads it here, so none of them
/// can treat a production site as a development one, whatever its own settings say. It is not part of a backup: a restore never changes it.
/// Sites installed before this file existed have none and are development or test sites.
public static class SiteKind
{
    public const string Production = "production";
    public static string PathOf(SiteLayout s) => Path.Combine(s.Root, "SITE_KIND");

    public static string? Read(SiteLayout s)
    {
        string t;
        try { t = File.ReadAllText(PathOf(s)).Trim(); }
        catch (Exception e) when (e is FileNotFoundException or DirectoryNotFoundException) { return null; }
        return t is Production or "development" or "test" ? t : throw new ActivationRefused("SITE_KIND_UNREADABLE", "SITE_KIND does not say what this site is; nothing is opened");
    }

    /// Before anything on the site is trusted: development trust is never used on a production site.
    public static void Check(SiteLayout s, bool production)
    {
        if (Read(s) == Production && !production)
            throw new ActivationRefused("SITE_KIND_PRODUCTION", "this is a production site: development trust, or serving without activation, is refused");
    }

    /// At installation. A site never changes between production and the other kinds, and a site that already holds something was not
    /// installed as a production site.
    public static void Write(SiteLayout s, string mode)
    {
        var had = Read(s);
        if (had is null && mode == Production && Used(s))
            throw new ActivationRefused("SITE_KIND_CHANGED", "this site was installed before as a development or test site; a production site is a new installation");
        if (had is not null && (had == Production) != (mode == Production))
            throw new ActivationRefused("SITE_KIND_CHANGED", $"this site was installed as '{had}'; a site never changes its kind");
        if (had is null) DurableFile.WriteAtomic(PathOf(s), System.Text.Encoding.ASCII.GetBytes(mode + "\n"));
    }

    static bool Used(SiteLayout s) => Directory.Exists(s.Root) && Directory.EnumerateFiles(s.Root, "*", SearchOption.AllDirectories).Any();
}
