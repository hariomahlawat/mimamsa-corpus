# Production installation mode: proposal for review

**Status:** PROPOSED, 24 December 2026. Nothing here is built or switched on. Signing and production activation are on HOLD.
It touches release security, so Codex reviews it before any code is written.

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

## Proposal

### 1. The owner's fingerprints come by a separate route
- Setup takes two values, typed by the installer: the fingerprint of the **register** key and of the **library release** key. The
  owner hands them over on paper or by another route, never on the installation media.
- Setup compares them with the raw public keys in the two trust lists before anything is imported. A missing or different value stops
  the installation. The key's holder and name play no part in the comparison.
- Every usable key in a trust list must be named by the owner, or it is refused, `trust_list` keys included.
- The accepted fingerprints are written to the installation record with the date, and checked again on restore and update. A later
  change of key is accepted only through the existing owner-signed trust-list update.

This part is useful alone. A pilot could require it **even as a development site**, and it would then refuse the DQ-1 test list.

### 2. Production mode is one decision, made once
- The mode follows the bundle's **verified** signature: production only if the bundle is signed with a key the owner has named. It is
  never chosen by a switch alone.
- Setup writes it once in the installation record. `InstallConfig`, the import, staging, activation and the web read it from there.
  Two parts that disagree stop the service.
- A development site is never turned into a production site. A production site is a new installation.
- `-AcceptDevelopmentBuild` and `DevelopmentTrust` are refused on a production site.

### 3. What stays refused until the owner decides
Development keys, uncalibrated checks and model releases. Search by meaning is therefore not available on a production site until the
model gate is settled.

## Tests before it may be used
1. The DQ-1 test list is refused by a production site, also after relabelling its holder and key name.
2. A wrong, missing or swapped fingerprint stops Setup, and nothing has been written to the site.
3. A bundle signed for development cannot make a production site by any switch.
4. A release staged in development mode is refused; a restored backup keeps the site's mode and fingerprints.
5. The whole installation on the second machine, with throwaway keys standing in for the owner's.

## Decisions for the owner
1. **What the pilot is.** Either a production site, which also needs owner keys, calibrated checks and the model gate; or a development
   site, marked as not for production, with part 1 required. *Recommended for 26 January: the second*, because the first depends on
   gates that are still open. It is a pilot for evaluation, not operational use.
2. Who holds the register key and the release key, and how the fingerprints reach the installer.

## Order of work
Part 1, then part 2, each reviewed by Codex. Neither is needed for the January installation test.
