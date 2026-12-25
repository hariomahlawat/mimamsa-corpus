using Mimamsa.Web;

namespace Mimamsa.Tests;

public class SiteNoticeTests
{
    [Theory]
    [InlineData(true, false, true)]     // meant to be on, and is not: told on every page
    [InlineData(true, true, false)]
    [InlineData(false, false, false)]   // a site that never had it is not called faulty
    public void SearchByMeaningThatIsNotWorkingIsTold(bool wanted, bool on, bool told)
    {
        var n = Api.SiteNotices(wanted, on);
        Assert.Contains(n, x => x.Code == "NOT_PRODUCTION");
        Assert.Equal(told, n.Any(x => x.Code == "MEANING_OFF"));
    }
}
