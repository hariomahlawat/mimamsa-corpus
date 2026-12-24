# The owner's installation sheet

**Status:** built for review, 24 December 2026: parts 1 and 2 of the [production installation proposal](R11_PRODUCTION_INSTALL_MODE_PROPOSAL.md).
Setup still installs development sites only. Signing and production activation are on hold.

**Why.** The installation media vouch for themselves: whoever can change a trust list can also change Setup and the list of checksums.
The sheet comes to the installer by another route, on paper, and says what the media must be. **It never travels with the media.**

## What it holds
```
MIMAMSA INSTALLATION SHEET 1
site = development
bundle = <SHA-256 of the bundle's SHA256SUMS>
exclusion.TRUST_LIST.json = <SHA-256>
exclusion.u.json = <SHA-256>
exclusion.u.sig = <SHA-256>
exclusion.sequence = <number of that exclusion update>
exclusion.key.register = <SHA-256 of the raw public key>
exclusion.key.trust_list = <SHA-256 of the raw public key>
corpus.key.release = <SHA-256 of the raw public key>
```
Every line is needed. The `exclusion.key` lines describe the exclusion trust list, the `corpus.key` line the library's own list in the bundle.
If a list also has keys for another purpose, the tool adds a line for them; without that line such a key is refused. More than one key for a purpose: separate them with commas. Spaces between groups and capital letters are allowed.

**The owner makes it** with `tools/release/make_installation_sheet.py`, on a computer where the bundle and the exclusion media are known to be
right, and compares each key with the owner's own record of it. The tool can only repeat what the media say.
For an update bundle that left out the library's unchanged trust list, add `--base-bundle` with the bundle it was made from.

## Before starting Setup
The installer opens Windows PowerShell and types these commands **from the paper copy of this page**, not from the media. `$b` is the bundle's folder.
Nothing on the media runs.

**First copy the bundle and the exclusion media to the computer**, into a new folder that only administrators may write to, and disconnect the media.
Check that copy and start Setup from it. Media could be changed between the check and the installation.

```powershell
$b = 'D:\bundle'
(Get-FileHash -Algorithm SHA256 "$b\SHA256SUMS").Hash
```
This must be the `bundle` value on the sheet. Then every file, with nothing missing, changed or added:

```powershell
$want = @{}; Get-Content "$b\SHA256SUMS" | Where-Object { $_ } | ForEach-Object { $want[$_.Substring(66)] = $_.Substring(0, 64) }
$have = @{}; Get-ChildItem $b -Recurse -File -Force | ForEach-Object { $have[$_.FullName.Substring($b.TrimEnd('\').Length + 1).Replace('\', '/')] = $_.FullName }
$link = @(Get-Item $b -Force) + @(Get-ChildItem $b -Recurse -Force) | Where-Object { $_.Attributes -band 1024 } | ForEach-Object { 'link: ' + $_.FullName }
$bad = @($link) + @($have.Keys | Where-Object { $_ -ne 'SHA256SUMS' -and -not $want.ContainsKey($_) }) + @($want.Keys | Where-Object { -not $have.ContainsKey($_) -or (Get-FileHash -Algorithm SHA256 -LiteralPath $have[$_]).Hash -ne $want[$_] })
if ($bad.Count) { 'STOP: do not start Setup'; $bad } else { "Checked: $($want.Count) files" }
```
**Stop unless both agree.** Setup repeats both checks, but a changed Setup could skip them. That is why they are done first.

## What Setup does with it
Type the sheet into a text file on the computer, outside the media, and pass it with the exclusion media:
`Setup.cmd -Step Install -InstallSheet C:\sheet.txt -ExclusionMedia E:\exclusion -AcceptDevelopmentBuild`

| Difference | Result |
| --- | --- |
| Another bundle, or a site of another kind than the bundle's signature allows | Setup stops before it changes anything |
| Another file in the exclusion media, even if signed with the right key | Setup stops; the importer compares again, on the bytes it uses |
| A trust list with a usable key, or a purpose of a key, that is not on the sheet | the import is refused; nothing is imported. The key's holder and name play no part |
| The sheet lies on the media, or in the backup, that it checks | refused |
| A missing, repeated, shortened or unknown entry | refused |
| `site = production` | refused until the owner releases production installation |

- Setup keeps the values in the machine's registry (`HKLM\SOFTWARE\Mimamsa\Setup`), where only administrators write, not in the data folder: a
  restore replaces that folder with the backup's copy. Every later step compares with them again.
- They belong to the installed data. After the services are uninstalled they still bind the data that stay. When the data folder is gone too, a new
  installation starts from its own sheet.
- **An update** is another bundle, so it needs its own sheet. It may name other keys for the library's own list; the keys for exclusions
  must be the ones the site has.
- **A restore on a new computer** needs the sheet again. The exclusion trust list in the backup must be the very file on the sheet. If the owner
  has replaced that list since, the owner issues a sheet that names the present one.
- **`exclusion.sequence`** stops an old backup from bringing back a document withdrawn since: the site's exclusions must have reached that update.
  For a restore the owner's sheet therefore names the latest one.
- A development installation without a sheet works as before, unless the site was once installed with one. A production-signed bundle needs a sheet.

## The kind of site
Setup writes what the site is, once, in `SITE_KIND` in the site folder. The web service, the activation tool, staging and the import read it there:

- a production site refuses development trust, whatever a service's settings or a command line say, and is not served without activation;
- a site never changes its kind, and a site already in use never becomes a production site: that is a new installation;
- a backup is restored only onto a site of its own kind. The file is not part of a backup;
- a damaged file opens nothing.

The kind comes from the sheet. The library's own signature is then checked in production mode with the release key on the sheet: a missing,
damaged or development signature is refused, and nothing falls back to development. `-AcceptDevelopmentBuild` is refused with a production bundle.

## Replacing a lost key
`Setup.cmd -Step AcceptTrustList -TrustUpdate E:\trust -AcceptDevelopmentBuild`, with the owner's next `TRUST_LIST.json` and `TRUST_LIST.sig`.

- It must be signed by a `trust_list` key the site already trusts, carry a higher sequence, and leave usable `register` and `trust_list` keys.
- The exclusion update in force must still verify under it. So a compromised register key goes in three steps: a list that adds the new key,
  an exclusion update signed with the new key, then a list that withdraws the old one.
- Setup then renews the kept values. The next sheet must name the new list.

**Stricter than the proposal:** the proposal would also accept a restored trust list that follows from the one on the sheet through signed updates.
Asking for a new sheet is simpler and leaves nothing to judge on site.

**What it does not do.** It does not protect against a wrong sheet, or against someone who already administers the computer. A bundle was
never signed as a whole; its identity is the value on the sheet.
