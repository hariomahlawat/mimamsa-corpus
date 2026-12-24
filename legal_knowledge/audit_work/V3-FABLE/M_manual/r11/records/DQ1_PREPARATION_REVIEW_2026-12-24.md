# Installation test (DQ-1) preparation: independent check (24 December 2026)

Branch claude/r11-dq1-preparation, 3a3dd2c9. Checked by running the repository's tests and a script of my own with throwaway keys, since deleted. Nothing was signed or issued for use.

| Claim | Result |
| --- | --- |
| The prepared list fits the current register | **Confirmed.** Register fc7ea07e…; preparing it again gives the same bytes, 741e3895… |
| Tests pass | 8 of 8 |
| A production site refuses the test list | **Confirmed for the list as issued**, and when only the holder is changed |
| A development site accepts it | Confirmed |
| The end date works | Confirmed: refused after it |
| The folder says TEST_ONLY | Confirmed. The site does not read that file |

## Two gaps
1. **The installer only makes development sites.** Setup writes `mode = development`, and the corpus import accepts no other value. So "a production site refuses these media" protects nobody yet: any site installed with today's bundle, a pilot included, would accept the test list. A production install mode does not exist and is missing from the readiness register.
2. **Relabelling passes.** The trust list travels in the same folder and nothing outside vouches for it. Changing two fields (holder, and the `dev-` prefix of the key id) made the test list pass in production mode. This needs a deliberate act and the test signature, not an accident.

## Asked for
- Add the production install mode to the readiness register as a pilot blocker.
- At a production installation, compare the register key's fingerprint with one the owner supplies separately, not one read from the media.
- For the test: end date a few days after it, key and media destroyed afterwards with a dated note, as the plan already says.

The plan is otherwise sound. It names 8 January as the day to choose between R1.1 and RC-3. If only RC-3 is tested, the installation test must be repeated for R1.1 and the 26 January pilot is not realistic.
