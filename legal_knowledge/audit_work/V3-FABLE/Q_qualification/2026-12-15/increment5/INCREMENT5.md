# Increment 5: what the qualified judgments are about, and which provisions they support

Date: 2026-12-15. Preliminary; read-only; nothing applied. A screen for review and a retrieval aid. It makes no
relevance decision and removes nothing.

Scope: the 2,351 judgments and orders in the current qualified pool (2,359 copies less the 8 Acts), read from
their held text at corpus pin `2a9eeef413b8`. Tool: `tools/authority_map.py`.

## 1. Relevance screen

Completeness says a copy is whole. It does not say the judgment concerns military law. Each judgment was
checked for thirteen core terms (Army, Air Force and Navy Acts, Armed Forces Tribunal, court-martial, summary of
evidence, disability pension, Entitlement Rules, invaliding, medical board, pension regulations, Army Rules,
court of inquiry).

| Class | Judgments | What it is |
|---|---|---|
| Core term present | 2,014 | Military-law content on its face |
| Service party, short order | 133 | Under 15,000 characters; a rank in the title or a service word in the text; usually a procedural order |
| Service party, no core term | 32 | Longer; a service member is a party but no core term appears |
| Other force only | 23 | Central armed police forces (CRPF, BSF and similar), not the three services |
| No signal, short | 39 | Short order, nothing found |
| **No signal, long** | **109** | Over 15,000 characters with no military term at all |

The 109 include constitutional and commercial cases, for example an Election Commission appointment case, a
medical officers' reservation case and several tax and tender disputes. Some may have been collected because a
military judgment cites them. They are still not military law by content.

**This is a keyword screen, and the owner's standing instruction is that High Court and Supreme Court relevance
needs item review, not a keyword shortcut.** So the output is a review queue, `records/RELEVANCE_ITEM_REVIEW_QUEUE.jsonl`
(336 rows, longest first within each class), not an exclusion list. A judgment using unusual wording would be
missed by the screen in either direction.

### Use the producer can make of it now, without excluding anything

- In the research assistant's authority lane, prefer judgments with a core term. Show the others only when
  nothing else matches, labelled "general authority; not a military-law judgment".
- Keep every document searchable. The progressive-release policy forbids silent exclusion.

## 2. Provision-to-authority map

For each provision of the Army Act, Army Rules, Air Force Act, Navy Act and AFT Act, which quotable judgments
cite it by an explicit phrase ("section 69 of the Army Act", "Rule 22 of the Army Rules", "Army Rule 180").

- 206 provisions have at least one quotable judgment citing them.
- Most supported: AFT Act s.14 (50 judgments), Army Rule 13 (45), Army Rule 180 (41), Army Act s.20 (38),
  AFT Act s.3 (33), AFT Act s.30 (23), Army Act s.69 (18), Army Rule 22 (17).
- Against the 60-question development set: 48 of its 85 distinct primary provisions have a quotable judgment
  citing them, and 52 of the 60 questions have at least one such provision.

So the second hop proposed earlier (from the provision found to the judgments applying it) would have quotable
material to return for most commander questions. `records/PROVISION_AUTHORITY_MAP.jsonl` lists up to 40
judgments per provision with mention counts. It can serve as a check on the application's own identifier
search, or as a fixed lookup until that hop is built.

Limits:

- Only explicit phrases are counted. "Section 69 of the Act" and bare "s.69" are not, so counts are low.
- A citation is a mention. It does not show the judgment decides anything about the provision, or how.
- Only the qualified pool was read. The same map over all held judgments would be several times larger.

## 3. Files

| File | Content |
|---|---|
| `records/POOL_RELEVANCE_SIGNAL.jsonl` | One row per judgment: terms found, provisions cited |
| `records/RELEVANCE_ITEM_REVIEW_QUEUE.jsonl` | The 336 judgments without a core term, classed |
| `records/PROVISION_AUTHORITY_MAP.jsonl` | Provision to quotable judgments |
