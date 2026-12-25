# PR 236 (Setup installs the evaluated product), read at b4825bae, night of 25 to 26 December 2026
Read in the code and compared with the settings of evaluation build r6. Nothing was installed or run.

**Right:** search model, register, profile, vectors and Manual are covered; the settings the profile requires are set; written answers are set to off; a model without vectors does not stop the start; the Manual stays out of the bundle and is checked by hash.

**1. Must be repaired: the installed site would search differently from the evaluated product.**
- Setup sets `Mimamsa:Research:Agent:ModelPath`, the language model of R1. The evaluation builds have no such setting, and every answer measured since then says `planned_by: deterministic`, `model: None`.
- `ResearchAgent.Plan` uses the language model whenever it is loaded, also with written answers off: it lets it write further search queries. The improved assistant switches off only the choice of passages by the model (`ModelSelects = false`).
- So an installed site would search with queries that were never evaluated, answers could differ from the tested ones, and each question would wait for the language model.
- The new test cannot see this: it checks that every required setting is there, not that nothing else is.
- **Asked for:** the evaluated product runs without a language model, by Setup and by a check in the program (a release with a research profile refuses or ignores one). A test compares all search settings of an installed site with those of the evaluation build, in both directions.

**2. Should be repaired: the copy of the Manual is protected only after it was copied.** `Save-ManualStore` creates the folder, copies the private text and then sets the access rights. An interrupted run leaves readable text in `manual.incoming`. Set the rights on the empty folder first.

**3. To state in the guide:** removing the program leaves the Manual in the data folder; the operator must know that and how it is removed.

**4. Known, not a fault of this change:** a production site refuses any model until the owner authorises a key for the purpose `model` (readiness register, blocker 3). With this Setup a production site would therefore not start; Setup refuses production sites anyway while the hold stands.

## New head 2dbec1b1 (26 December 2026): the four points are repaired, accepted as code
- **1.** Setup no longer names the language model with the evaluated product. The program itself uses none, and loads none, when the served release or the settings bring a research profile; the only place that hands a model to the assistant now asks this. The test compares the names of all settings in both directions; its list agrees with the 23 `Mimamsa` settings the reviewer read from r6's `build.json`.
- **2.** The folder for the Manual is closed while empty and then filled; left-overs are removed at the next run.
- **3, 4.** Guide and readiness register say it.

**Limits.** Read, not run by the reviewer. Services, registry and access rights are stand-ins in the tests. The merge still needs the finished checks and a clean Codex review.
**Proposed for the test on the second computer:** ask the installed product a fixed set of open questions (none from a sealed or reserved set) and compare the passages with those of the evaluation build of the same content. Equal settings are a good sign; equal answers are the proof.
