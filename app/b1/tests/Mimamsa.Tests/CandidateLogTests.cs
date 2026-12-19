using Mimamsa.Web;
using Xunit;

namespace Mimamsa.Tests;

/// R1.1 diagnostic D1: the candidate-pool log is off by default, needs an absolute path, and is refused with activation.
public class CandidateLogTests
{
    static Func<string, string?> Conf(string? v) => k => k == CandidateLog.Key ? v : null;

    [Fact]
    public void Off_without_the_setting()
    {
        Assert.Null(CandidateLog.From(Conf(null), activationEnabled: true));
        Assert.Null(CandidateLog.From(Conf(""), activationEnabled: true));
    }

    [Fact]
    public void A_development_instance_reads_an_absolute_path()
    {
        var p = Path.Combine(Path.GetTempPath(), "d1-candidates.jsonl");
        Assert.Equal(p, CandidateLog.From(Conf(p), activationEnabled: false));
    }

    [Fact]
    public void A_relative_path_is_refused() => Assert.Throws<InvalidOperationException>(() => CandidateLog.From(Conf("d1.jsonl"), activationEnabled: false));

    [Fact]
    public void The_log_is_refused_with_activation()
    {
        var ex = Assert.Throws<InvalidOperationException>(() => CandidateLog.From(Conf(Path.Combine(Path.GetTempPath(), "d1.jsonl")), activationEnabled: true));
        Assert.StartsWith("AGENT_EXPERIMENT_REFUSED", ex.Message);
    }

    [Fact]
    public void Nothing_is_written_when_off()
    {
        CandidateLog.Enable(null);
        CandidateLog.Append(new { x = 1 });   // no path: a no-op, no exception
        Assert.Null(CandidateLog.Path);
    }

    [Fact]
    public void A_write_failure_never_fails_the_reply()
    {
        var bad = Path.Combine(Path.GetTempPath(), "no-such-dir-" + Guid.NewGuid().ToString("N"), "d1.jsonl");
        var before = CandidateLog.Failures;
        try
        {
            CandidateLog.Enable(bad);
            CandidateLog.Append(new { x = 1 });   // missing folder: counted, not thrown
            Assert.Equal(before + 1, CandidateLog.Failures);
            Assert.False(File.Exists(bad));
        }
        finally { CandidateLog.Enable(null); }
    }
}
