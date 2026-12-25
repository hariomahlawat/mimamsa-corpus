using Mimamsa.Core.Generation;
using Mimamsa.Core.Search;
using Xunit;

namespace Mimamsa.Tests;

/// A Gazette that prints the Hindi text first, read by a scanner as Latin letters. All texts are made up.
public class BilingualDocumentTests
{
    static DocumentRecord Doc(params string[] pages)
    {
        var d = new DocumentRecord { DocId = "rules-x", DocType = "rules", Title = "X Rules, 2020", Language = "en", CopySha = new string('0', 64), Provenance = new(), StatusAxes = new(), Restriction = new(), FieldOrigin = new() };
        for (int i = 0; i < pages.Length; i++) d.Pages[i + 1] = new PageText(i + 1, pages[i], "pdf_text", false, null);
        return d;
    }
    const string Mangled = "1.\nT mEmfE afm Surems sftrew Rgr wAn kErt fEr sTn bRw gnT hYh pLm vRd sKj dFg.\n\n2.\nIV Gfee Rifte sl YA hTr mNb vCx zLk jHg fDs aPo iUy tRe wQa sDf gHj kLz xCv.\n\n3.\nMW FERR IR nTr.\n";
    const string English = "1. Short title.\u2014These rules may be called the X Rules and shall come into force on the date of publication.\n\n2. Office hours.\u2014The office is open on any working day from ten to four.\n\n3. Fees.\u2014A fee is paid in cash.\n";

    [Fact] public void TheEnglishTextIsSeparatedAndNotTheMangledOne()
    {
        var d = Doc(Mangled, Mangled, English); var s = ProvisionSegmenter.Segment(d);
        Assert.Equal(3, ProvisionSegmenter.EnglishFrom(d));
        Assert.Equal(["1", "2", "3"], s.Provisions.Select(p => p.Number)); Assert.All(s.Provisions, p => Assert.Equal(3, p.StartPage));
        Assert.Equal([1, 2, 3], s.PageNumbers); Assert.StartsWith(Mangled, s.Text);      // the first pages stay in the document
    }
    [Fact] public void RealHindiPagesBeforeTheEnglishTextArePassedOver() =>
        Assert.Equal(2, ProvisionSegmenter.EnglishFrom(Doc(string.Concat(Enumerable.Repeat("\u0928\u093f\u092f\u092e \u0915\u093e \u0928\u093e\u092e ", 30)), English)));

    [Fact] public void OnlyHindiReadAsLatinLettersIsCalledUnreliable()
    {
        Assert.Equal(3, ProvisionSegmenter.EnglishAfterMisreadHindi(Doc(Mangled, Mangled, English)));
        Assert.Null(ProvisionSegmenter.EnglishAfterMisreadHindi(Doc(string.Concat(Enumerable.Repeat("\u0928\u093f\u092f\u092e \u0915\u093e \u0928\u093e\u092e ", 30)), English)));
        Assert.Null(ProvisionSegmenter.EnglishAfterMisreadHindi(Doc(English, English)));
    }
    [Fact] public void AContentsListInEnglishIsNotCalledUnreliable()
    {
        const string body = "1. Short title.\u2014(1) These rules may be called the Sample Rules.\n\n2. Office hours.\u2014The office shall be open on any day fixed by the Registrar.\n\n"
            + "3. Filing procedure.\u2014A petition shall be filed in the registry.\n\n4. Inspection charges.\u2014Records may be inspected on payment.\n";
        const string contents = "Sample Rules\n1. Short title\n2. Office hours\n3. Filing procedure\n4. Inspection charges\nSample Rules\nShort title\nOffice hours\nFiling procedure\nInspection charges\nRegistry petition records\n";
        var d = Doc(contents, body);
        Assert.Null(ProvisionSegmenter.EnglishFrom(d));
        Assert.Null(ProvisionSegmenter.EnglishAfterMisreadHindi(d));
        Assert.Equal(["1", "2", "3", "4"], ProvisionSegmenter.Segment(d).Provisions.Select(p => p.Number));
    }

    [Fact] public void TerselyWordedRulesBeforeOrdinaryEnglishAreKept()
    {
        var d = Doc("1. Short title.\u2014Sample Recruitment Rules, 2020.\n\n2. Application.\u2014Permanent employees, temporary employees, probationers, apprentices.\n\n"
            + "3. Definitions.\u2014Employee means permanent employee; department means personnel department; director means personnel director.\n",
            "4. Leave.\u2014Leave is given by the head of the office on a request that is made in writing to him.\n\n5. Pay.\u2014Pay is given at the end of the month in which it is earned.\n");
        Assert.Equal(["1", "2", "3", "4", "5"], ProvisionSegmenter.Segment(d).Provisions.Select(p => p.Number));
    }

    [Fact] public void TheLastRuleEndsAtTheSignatureWhenAnotherNotificationFollows()
    {
        const string signed = "[F. No. 1(2)/2020-X (Cell)]\nA. N. OTHER, Under Secy.\n";
        var next = "S.R.O. 9.\u2014The following rules are made.\n\n1. Short title.\u2014These rules may be called the Y Rules.\n" + string.Concat(Enumerable.Repeat("The words of the second notification go on. ", 30));
        var s = ProvisionSegmenter.Segment(Doc(English + signed + next));
        Assert.Equal(["1", "2", "3"], s.Provisions.Select(p => p.Number));
        Assert.EndsWith("paid in cash.", s.Text[s.Provisions[^1].Start..s.Provisions[^1].End].TrimEnd());
        var printer = ProvisionSegmenter.Segment(Doc(English + signed + "Printed by the Manager.\n"));   // a line or two is left as it was
        Assert.EndsWith("Printed by the Manager.", printer.Text[printer.Provisions[^1].Start..printer.Provisions[^1].End].TrimEnd());
    }

    [Fact] public void OtherDocumentsAreReadFromTheirFirstPage()
    {
        Assert.Null(ProvisionSegmenter.EnglishFrom(Doc(English, English)));
        Assert.Null(ProvisionSegmenter.EnglishFrom(Doc(English, Mangled)));      // an English text with a Hindi annexure
        Assert.Null(ProvisionSegmenter.EnglishFrom(Doc(Mangled, Mangled)));      // nothing to prefer
        Assert.Null(ProvisionSegmenter.EnglishFrom(Doc("X RULES\n2020\n", English)));      // a title page
        Assert.Null(ProvisionSegmenter.EnglishFrom(Doc(string.Join('\n', Enumerable.Range(1, 40).Select(i => i + ". Lathe Operator")), Mangled)));
    }
}
