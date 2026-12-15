// R1.1 5.6: the web admits a configured maintenance identity (e.g. BUILTIN\Administrators) on its activation pipe.
// The cross-identity proof (server as SYSTEM, elevated client) is the pipe-identity-windows CI job.
using Mimamsa.Core.Activation;

namespace Mimamsa.Tests.Activation;

public class ControlChannelAllowedSidsTests
{
    [Fact]
    public void Absent_or_blank_configuration_admits_only_the_server_identity()
    {
        Assert.Null(ControlChannelOptions.ParseSids(null));
        Assert.Null(ControlChannelOptions.ParseSids("  "));
        Assert.Null(ControlChannelOptions.ParseSids(";,"));
    }

    [Fact]
    public void Configured_sids_are_parsed_from_either_separator()
    {
        Assert.Equal(["S-1-5-32-544", "S-1-5-80-1"], ControlChannelOptions.ParseSids(" S-1-5-32-544 ; S-1-5-80-1 "));
        Assert.Equal(["S-1-5-32-544", "S-1-5-18"], ControlChannelOptions.ParseSids("S-1-5-32-544,S-1-5-18"));
    }

    [Theory]
    [InlineData("Administrators")]
    [InlineData("S-1-5-32-544;BUILTIN\\Administrators")]
    [InlineData("S-1")]
    public void A_malformed_sid_is_refused_not_ignored(string configured) =>
        Assert.Contains("is not a SID", Assert.Throws<InvalidOperationException>(() => ControlChannelOptions.ParseSids(configured)).Message);

    [Fact]
    public void The_pipe_acl_carries_the_configured_sid_and_still_denies_the_network()
    {
        if (!OperatingSystem.IsWindows()) return;
        var name = "mimamsa-acl-" + Guid.NewGuid().ToString("N");
        using var s = WindowsPipe.Create(name, ControlChannelOptions.ParseSids("S-1-5-32-544"));
        var rules = System.IO.Pipes.PipesAclExtensions.GetAccessControl(s).GetAccessRules(true, false, typeof(System.Security.Principal.SecurityIdentifier))
            .Cast<System.IO.Pipes.PipeAccessRule>().ToList();
        Assert.Contains(rules, r => r.IdentityReference.Value == "S-1-5-32-544" && r.AccessControlType == System.Security.AccessControl.AccessControlType.Allow
                                    && r.PipeAccessRights.HasFlag(System.IO.Pipes.PipeAccessRights.ReadWrite));
        Assert.Contains(rules, r => r.IdentityReference.Value == "S-1-5-2" && r.AccessControlType == System.Security.AccessControl.AccessControlType.Deny);
    }
}
