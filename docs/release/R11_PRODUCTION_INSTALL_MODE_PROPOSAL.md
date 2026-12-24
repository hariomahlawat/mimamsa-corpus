# Production installation mode: proposal for review

**Status:** parts 1 and 2 are built for review ([installation sheet](INSTALLATION_SHEET.md)); part 3 is built for review too, except that Setup still refuses to install a production site: the owner
lifts that. Nothing is switched on. Signing and production activation are on HOLD.
It touches release security, so Codex reviews it before any code is written. Revised the same day after an independent review found
two ways past the first version: the checker travelled with what it checks, and a broken signature could fall back to development.

## The problem
**No production site can be installed today.** Every site made by Setup is a development site, a pilot included. A development
site accepts anything signed with a development key, the test-only exclusion list for DQ-1 among them.

| Where | What it does today |
| --- | --- |
| `Mimamsa-Setup.ps1` | Always writes `mode = development` in the installation record, even for a bundle signed for production |
| `InstallConfig.cs` | Refuses any mode but development and test (`CONFIG_MODE`, owner gates OG-1, OG-2, OG-3) |
| `import_corpus.py` | Accepts only `--mode development`; Setup always passes it |
| Activation engine | In production, refuses a release that was staged in development mode |
| Component checks | In production, refuses checks whose samples are not calibrated (`UNCALIBRATED_IN_PRODUCTION`) |
| Meaning-search model | In production, refuses every model release (`MODEL_TRUST_PURPOSE_NOT_AUTHORISED`) |

The last three are deliberate gates and stay. The first three mean that the gates are never reached.

**The media vouch for themselves.** The trust list that names the register authority's key arrives in the same folder as the list it
signs. An independent check on 24 December changed two fields, the holder and the `dev-` prefix, and the test list then passed in
production mode. The trust list for the library is carried in the bundle in the same way. This takes a deliberate act and a
signature by the relabelled key. It is not an accident, but nothing on the site would notice it.

**The checker travels with what it checks.** Setup and its list of checksums (`SHA256SUMS`) are in the bundle, and that list is not
signed. Whoever can change the trust list can also change Setup so that it skips a comparison. Setup also reads the signing class
from `BUNDLE.json` as written there, without verifying a signature.

## Proposal

### 1. The bundle is checked before anything in it runs
- The owner gives the installer one sheet by a separate route, on paper, never on the installation media. It holds the SHA-256 of
  the bundle's `SHA256SUMS` and of each file of the first exclusion media, the fingerprints in part 2 and the kind of site to install.
- The installer computes that SHA-256 with Windows' own tool (`certutil -hashfile` or `Get-FileHash`) and compares it with the sheet
  **before** starting Setup. A difference ends the installation. This is a written step for a person; Setup cannot do it for itself.
- `SHA256SUMS` covers every other file, Setup included. Setup cannot be trusted to check itself, so the instructions also check
  Setup's own files against the list with the same Windows tool.
- The same step **refuses any file in the bundle that the list does not name**. A check of listed files alone passes a planted extra
  file, which Setup or Windows might then load. Setup already refuses unlisted files, but that check runs inside Setup.

### 2. The owner's key fingerprints come by the same sheet
- Setup asks for the fingerprint of each key **by purpose**: register, library release and trust-list update. It compares the whole
  64-character value for that purpose with the raw public key. A register fingerprint never vouches for a release key.
- **The first exclusion media are checked whole, not only by key.** They come outside the bundle, so `SHA256SUMS` does not cover them,
  and a fingerprint says nothing about the rest of their `TRUST_LIST.json`. With the right keys but a raised sequence number, the site
  would refuse every later replacement the owner signs. A changed `revoked` or `valid_until` would bring a withdrawn key back. So the
  sheet carries the SHA-256 of `TRUST_LIST.json`, `u.json` and `u.sig`. The installer compares all three before Setup starts, and Setup
  compares them again before it copies them. This also stops an older, truly signed exclusion list from being used in place of the current one.
- The trust lists inside the bundle are covered by `SHA256SUMS`. On a restore, the trust list in the backup is accepted only if it is
  the one on the sheet, or follows from it through the owner-signed updates kept with it, each verified in order.
- The key's holder and name play no part. Every usable key and every purpose it claims must be on the sheet, or the trust list is
  refused. Nothing has been imported at that point.
- The accepted fingerprints are written to the installation record with the date and checked on every update. A later change of key
  is accepted only through the existing owner-signed trust-list update.
- **A restore on a new computer asks for the fingerprints again.** Those in the backup are compared with the sheet, never used in
  place of it.
- **The trust list needs a `trust_list` key.** The prepared exclusion request has only a register key. A site installed with it could
  never accept a replacement if that key were lost. The owner's request must add one, held separately.

Parts 1 and 2 are useful alone. A pilot could require them **even as a development site**, and it would then refuse the DQ-1 test list.

### 3. The kind of site is stated, and never falls back
- The installer states which kind of site is meant, from the sheet. Setup verifies the bundle's signature and **stops on any
  mismatch**. A missing, damaged or unknown signature is a failure. It never turns a production installation into a development one,
  since otherwise breaking the signature would be the attack.
- Production needs both: the stated kind, and a signature by a release key on the sheet.
- Setup writes the kind once in the installation record. `InstallConfig`, the import, staging, activation and the web read it from
  there. Two parts that disagree stop the service.
- A development site is never turned into a production site. A production site is a new installation.
- `-AcceptDevelopmentBuild` and `DevelopmentTrust` are refused on a production site.

### 4. What stays refused until the owner decides
Development keys, uncalibrated checks and model releases. Search by meaning is therefore not available on a production site until the
model gate is settled.

## Tests before it may be used
1. The DQ-1 test list is refused by a production site, also after relabelling its holder and key name.
2. A wrong, missing, shortened or swapped fingerprint stops Setup, also one given for another purpose, and nothing has been written
   to the site.
3. A bundle with a changed Setup or trust list, or with one extra unlisted file, fails the check made before Setup starts, following the written steps alone.
4. First exclusion media in which only `sequence`, `revoked` or `valid_until` was changed, the keys being right, are refused, and nothing is
   written. So is an older, truly signed list. The same changes in a backup are refused on restore.
5. Production stated with a missing, damaged or development signature stops. No development site results.
6. A release staged in development mode is refused. A restore on a new computer asks for the fingerprints and refuses others.
7. A lost register key is replaced through the trust-list update on an installed site.
8. The whole installation on the second machine, with throwaway keys standing in for the owner's.

## Decisions for the owner
1. **What the pilot is.** Either a production site, which also needs owner keys, calibrated checks and the model gate; or a development
   site, marked as not for production, with parts 1 and 2 required. *Recommended for 26 January: the second*, because the first depends on
   gates that are still open. It is a pilot for evaluation, not operational use.
2. Who holds the register, release and trust-list keys, and how the sheet reaches the installer.

## Order of work
Parts 1 and 2, then part 3, each reviewed by Codex. None is needed for the January installation test.
