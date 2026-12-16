# Metadata corrections prepared for the next corpus revision (2026-12-17)

`corrections_2026-12-17.jsonl` has 28 field corrections for seven held documents, each read from the held copy, with the page and the printed words. It follows the `data/meta_overlays/` row layout (ADR-0004: originals are never rewritten).

**Prepared, not applied.** Nothing was written to Hugging Face, and the build does not yet read overlays: `app/kbuild/mimamsa_kbuild/population.py` lists the folder but applies no row.

- **R1-D018:** six notifications get a descriptive title, number, issue date and issuing authority. None of the three titled "possible Army Rules amendment" is one: they concern Air Force enrolment, the naval ceremonial regulations, and the Reserve and Auxiliary Air Forces Act 1952.
- **R1-D019:** the Pension Regulations for the Army, Part I (2008), are recorded as regulations, not as an untitled judgment.
- **R1-D021, no correction proposed:** `aft-guw-1032` is headed "Cause list", but it also carries a signed order of 1 October 2024 adjourning a case. `order` is right; it decides nothing.
- **R1-D022, no correction needed:** a statutory order shares the type `order` with court orders. The application now tells them apart by the issuing authority (`IsCaseLaw`).
