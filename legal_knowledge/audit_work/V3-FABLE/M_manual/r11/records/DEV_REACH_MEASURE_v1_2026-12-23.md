# DEV-REACH v1: a reach measure by dimension, frozen 23 December 2026 before any reach lane

**Why:** on sealed U and H the frozen CAND-2 reaches only about 28–31% of what is needed. The weakest dimensions are procedures, exceptions and courses of action. Opus has proposed three general lanes (remedy, implementing rule, sibling routes), registered on the provision side without sight of any needed-point list. This measure is fixed before any lane is built.

## What it counts (devreach.py)

**Population:** the U1 dev checklist on the 40 dev case studies.
- Scope: issue items whose key names an Army Act, Army Rules or AFT Act provision. That is 125 items and 199 keyed provisions.
- Each item has one dimension from tags.json.

| Dimension | Items |
| --- | --- |
| PROVISIONS | 37 |
| EXCEPTIONS | 34 |
| PROCEDURES | 28 |
| AUTHORITIES | 18 |
| COURSES | 8 |

**Reach:** an item is reached at @6 or @10 if any of its keyed provisions is shown there.

**Crediting:** at section level, by the gate_sec2 rule.
- Spans for the Army Act and Army Rules come from devret_index_v3.
- AFT spans come from aft_index.json (746906bd…). That index holds the 43 body headings on pages 5–15, checked to run in order. s.9A has no span.

**Also reported:**
- the keyed provisions over the 40 cases at @6 and @10;
- item-level keyed losses and gains at @6, which serve as the displacement guard.

**Not covered:** the 91 exception items without a provision and the 159 facts items. Only U1 judging can measure those.

## Baseline (CAND-2, out_CAND2, identical to S-D)

| Dimension | @6 | @10 |
| --- | --- | --- |
| PROVISIONS | 11 of 37 | 13 |
| AUTHORITIES | 10 of 18 | 12 |
| PROCEDURES | **3 of 28** | 7 |
| EXCEPTIONS | **2 of 34** | 2 |
| COURSES | 3 of 8 | 3 |
| All items | 29 of 125 | 37 |
| Keyed provisions | 29 of 199 | 37 |

- No AFT provision is shown on any dev case.
- **Sensitivity:** D6 scores 29 at @10 against CAND-2's 37, with @6 equal. The measure registers the earlier L1+F1 gain.

## Rule for each reach lane

One lane is registered at a time, on dev, against CAND-2.

**A lane is promising if all of these hold:**
1. **Target gain:** its target dimension(s) at @10 rise by at least 3 items.
   - Lane 2 (remedy): EXCEPTIONS plus COURSES.
   - Lane 1 (implementing rule): PROCEDURES.
   - Lane 3 (siblings): COURSES plus AUTHORITIES.
2. **No displacement:** zero item-level keyed losses at @6, and keyed @6 no lower.
3. **No harm elsewhere:** the existing gate_sec2 zero-loss holds on cases and Z, and sibling harm is no higher.
4. **Lane audit:** any table the lane uses (rule-to-section edges, remedy provisions, forum phrases) passes a seeded-50 source audit at ≥98%.

**A promising lane then needs, before it can join a candidate:**
- U1 judged on dev, reported only;
- a fresh sealed check, on a new set written for reach. No sealed set remains unused after H/P.
