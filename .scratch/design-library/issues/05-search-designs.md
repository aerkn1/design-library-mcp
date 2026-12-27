# 05 Search designs

**Parent** — [Local design library MVP](../spec.md) · Stories 6, 8, 13, 15

**Status** — done

**Blocked by** — [02 Build and browse the pinned collection](02-snapshot-catalog.md)

## What to build

Find relevant design references from a phrase, an exact identifier or a surface filter with short cited reasons.

## Acceptance criteria

- [x] Use the packaged FTS5 index with controlled terms and published ranking rules. Prefer an exact ID over incidental matches and collapse duplicate design hits.
- [x] Apply surface filters before limits. Preserve unknown classifications and provide supporting citations for assigned surfaces.
- [x] Return compact matches, source ranges and available selectors within a bounded page. Repeat the query to demonstrate deterministic ordering.
- [x] Show empty results, malformed requests, punctuation and literal query operators without exposing parser failures. Exercise the candidate catalog.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F5, Q10–Q12. Use the [candidate source record](../../../docs/sources.md) for the pinned run.

## Comments

[Delivery tracker](../../README.md)

2026-12-27 — Started discovery ranking and stdio acceptance checks.

### 2026-12-27 acceptance evidence

- **Synthetic fixture.** Ran `.venv/bin/python -m design_library.build tests/fixtures/discovery build/discovery-05 --synthetic discovery-v1`. Five references produced 20 indexed evidence records. Python 3.13.13, SQLite 3.51.3, MCP 1.26.0, pytest 8.4.2. The full local suite passed 15 tests in 8.08 seconds. The real stdio fixture client checked exact-ID preference, deduplication, order among ties, a filter excluding the exact ID at limit one, surface evidence and agreement with the catalog. Five distinct canvas hits traversed three pages with a 256-token budget. Replaying the same search preserved order. A changed query or synthetic revision rejected the previous cursor. Literal punctuation and operator words, empty results, invalid queries, filters, limits and budgets all had explicit assertions.
- **Pinned corpus on the host.** Ran `.venv/bin/python -m design_library.build build/upstream.git build/pinned-05 --revision 990a5dcc995de6690a4af28ad65c2cad0b2eb475`, then `.venv/bin/python tests/check_pinned_search.py build/pinned-05`. The FTS5 index contains 12,929 passage or metadata records for 134 references. Of these designs, nine have reviewed marketing descriptions, one has an ecommerce description and 124 have unknown surface. The reviewed phrases apply only to this revision. [Ranking and filtering rules](../../../docs/contract.md#design-search-schema-5)
- **Offline pinned container.** Built with `docker build --target pinned --build-context collection=build/pinned-05 -t design-library-mcp:search-05 .`. Ran `.venv/bin/python tests/check_pinned_search.py build/pinned-05 --image sha256:87b8bc2be70bb2db27f6c3e72d002663a25cfc17744f5667268da6b20231ba7c`. The real client launched Docker with `--rm -i --network=none --read-only` and reproduced the host ranks. The replay checked each excerpt against the retained original range and each marketing classification against its source citation.

| Case | Actual result at default limit and budget | Returned bytes / estimated tokens |
| --- | --- | --- |
| Q10 · `linear.app` | Linear first by directory ID, name line 3. Raycast second by text match. | 1,335 / 334 |
| Q11 · `navy sticky` | Notion first, citing the navy hero and sticky-note description on line 4. | 2,975 / 744 |
| Q12 · `near-black canvas`, surface `marketing` | Vite, Ferrari, HashiCorp, Linear, Cursor. Linear’s excerpt and classification cite description line 4. | 4,020 / 1,005 |

Each response fit in one page. These three cases verify the documented search anchors; the complete release evaluation remains assigned to ticket 09.

2026-12-27 — The [cross-slice architecture and performance review](../../../docs/performance.md) records build and client commands, dependency versions and results for slices 01–05. Broad search fell from 108.34 ms to 17.38 ms for three pages. The revised offline image reproduced the measured baseline responses across all ten retrieval workloads.
