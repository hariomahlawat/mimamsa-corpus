// Owner PD-ED-01 (24 Dec 2026): the pension page says which edition applies, cites the pages it is read from and says what they
// leave open, "retaining the existing entries and their order".
using Mimamsa.Core.Commander;

namespace Mimamsa.Tests;

public class EditionNoteTests
{
    static readonly CommanderDomain D = CommanderDomains.Get("service-pension")!;

    [Fact]
    public void Entries_and_their_order_are_unchanged() =>
        Assert.Equal("4 5 6 7 9 10 11 12 13|5 7 8 10 11 12 13 14|14 17|14 15|21 22|13",
            string.Join("|", D.Groups.Select(g => string.Join(" ", g.Items.Select(i => i.Number)))));

    [Fact]
    public void Every_statement_cites_a_page_and_the_open_question_is_stated()
    {
        Assert.All(D.Note!.Points, p => Assert.NotEmpty(p.Sources));
        Assert.All(D.Note.Points.SelectMany(p => p.Sources), s => Assert.Contains(s.DocId, D.Groups.Take(2).SelectMany(g => g.Items).Select(i => i.Family[4..])));
        Assert.Contains(D.Note.Points, p => p.Text.StartsWith("Not settled:") && p.Text.Contains("legal advice") && p.Sources.Count == 3);
    }

    [Fact]
    public void Only_the_pension_page_has_a_note() => Assert.Equal(["service-pension"], CommanderDomains.All.Where(d => d.Note is not null).Select(d => d.Id));
}
