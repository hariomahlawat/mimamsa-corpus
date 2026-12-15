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
    [InlineData("S-1-5-4294967296")]                              // subauthority beyond UInt32
    [InlineData("S-1-4294967296-1")]                              // identifier authority beyond the decimal form
    [InlineData("S-1-5-1-2-3-4-5-6-7-8-9-10-11-12-13-14-15-16")]  // 16 subauthorities
    public void A_malformed_sid_is_refused_not_ignored(string configured) =>
        Assert.Contains("is not a SID", Assert.Throws<InvalidOperationException>(() => ControlChannelOptions.ParseSids(configured)).Message);

    [Theory]
    [InlineData("S-1-5-4294967295")]
    [InlineData("S-1-4294967295-1")]
    [InlineData("S-1-5-1-2-3-4-5-6-7-8-9-10-11-12-13-14-15")]
    public void Every_accepted_sid_is_one_the_pipe_can_build(string sid)
    {
        // what ParseSids accepts must never fault WindowsPipe.Create later (it builds a SecurityIdentifier per entry)
        Assert.Equal([sid], ControlChannelOptions.ParseSids(sid));
        if (OperatingSystem.IsWindows()) _ = new System.Security.Principal.SecurityIdentifier(sid);
    }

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
