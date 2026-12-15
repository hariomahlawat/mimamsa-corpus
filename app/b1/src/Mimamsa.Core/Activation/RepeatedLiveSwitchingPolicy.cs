// R1 restricted deployment profile (V3A-16 open; owner direction 2026-12-14): repeated in-process generation switching
// is NOT a qualified capability of Release 1. The web host allows one in-process generation change (activation or
// rollback) per process lifetime; the next one needs a controlled restart of the web service. The unrestricted mode is
// available only on an explicit opt-in AND under development trust (never with the production trust list), and it is
// logged as an unqualified capability.
namespace Mimamsa.Core.Activation;

public static class RepeatedLiveSwitchingPolicy
{
    public const string Key = "Mimamsa:Activation:RepeatedLiveSwitching";
    public const string Restricted = "RESTRICTED";
    public const string UnqualifiedEnabled = "UNQUALIFIED_ENABLED";

    /// Returns the participant's MaxLiveSwitches: 1 for the restricted profile (the default), null for the unqualified
    /// opt-in. Throws (the host refuses to start) for an unknown value, or for the opt-in without development trust.
    public static int? Resolve(string? configured, bool developmentTrust)
    {
        var v = string.IsNullOrWhiteSpace(configured) ? Restricted : configured.Trim();
        if (v == Restricted) return 1;
        if (v == UnqualifiedEnabled)
        {
            if (!developmentTrust)
                throw new InvalidOperationException(Key + "=" + UnqualifiedEnabled + " is refused under the production trust list: repeated live generation switching is not a qualified capability (V3A-16)");
            return null;
        }
        throw new InvalidOperationException(Key + " must be " + Restricted + " or " + UnqualifiedEnabled + " (got '" + v + "')");
    }
}
