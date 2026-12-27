# 06 Search component patterns

**Parent** — [Local design library MVP](../spec.md) · Stories 6, 9, 13

**Status** — done · Fixture, pinned host and offline image verified

**Blocked by** — [03 Read bounded sections and resources](03-bounded-sections.md), [05 Search designs](05-search-designs.md)

## What to build

Locate component and responsive behavior passages across designs when source headings use different terms.

## Acceptance criteria

- [x] Search by navigation and form aliases. Return original heading paths and supporting text, with derived match information distinct from the excerpt.
- [x] Restrict results by design and surface before limiting. Deduplicate overlapping hits and preserve additional distinct passages from one source.
- [x] Demonstrate a behavior described in a body paragraph and a table without a dedicated subheading. Verify line ranges and stable ordering.
- [x] Demonstrate no match without asserting that the product lacks a feature. Confirm a bounded page gives a working continuation when more evidence exists.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F4, F5, Q13–Q15. Use the [candidate source record](../../../docs/sources.md) for the pinned run.

## Comments

2026-12-27 — Started the schema 5 passage search against the approved compiler and real MCP stdio client seams.

### 2026-12-27 acceptance evidence

- **Fixture.** Ran `.venv/bin/python -m pytest -q tests/test_patterns.py` against `synthetic:patterns-v1`. The build report accounted for both designs as complete. The SDK client verified alias matches, original nested headings, deduplication and distinct paragraphs within a design. It checked dashboard and marketing filters at limit one, table row and header lines, a two-line accent-folded match, a cited source limitation on the same page as its hit, empty results, and a 256-token continuation with stale-request rejection. The full suite passed 16 tests in 8.64 seconds. Host arm64, Python 3.13.13, MCP SDK 1.26.0, SQLite 3.51.3.
- **Pinned host.** Ran `.venv/bin/python tests/check_pinned_patterns.py build/pinned-05` using the existing 134-design schema 5 snapshot at `990a5dcc995de6690a4af28ad65c2cad0b2eb475`. The replay checked every returned excerpt against its cited original. The table records one serial run with a default limit of five and a 1,200-token budget.
- **Offline pinned container.** Built `docker build --target pinned --build-context collection=build/pinned-05 -t design-library-mcp:patterns-06 .`. Ran `.venv/bin/python tests/check_pinned_patterns.py build/pinned-05 --image sha256:ae8edd6c52f9f93ff0d8bd494631ca8e28c0c9755f4edb673105141776749b2b`. The client used `--network=none --read-only` and all three checks passed in one page each.
- **Earlier slices.** Ran `.venv/bin/python tests/benchmark_slices.py build/pinned-05 --runs 1` and compared each workload’s page count, bytes and content SHA-256 with the [pre-06 review](../../../docs/performance.md). All ten workloads and 146 pages matched.

| Case | Verified evidence | Bytes / estimated tokens | Host / Docker time |
| --- | --- | ---: | ---: |
| Q13 · navigation in Linear and Airbnb | Linear Navigation ranked first and Airbnb Top Navigation second. Both cited line 472 of their respective sources. | 3,098 / 775 | 7.96 / 16.41 ms |
| Q14 · search overlay in Airbnb | Collapsing Strategy line 535 describes the three search segments collapsing into one mobile entry. | 566 / 142 | 1.65 / 3.15 ms |
| Q15 · forms in Airbnb and Notion | Airbnb Forms ranked first and cited line 510. Notion Inputs & Forms ranked second and cited line 664. | 2,318 / 580 | 3.84 / 6.25 ms |

The [public contract](../../../docs/contract.md#pattern-search-schema-5) records the passage identity, alias rules and distinction between the excerpt citation and the full matching record. Tickets 07 and 08 remain ready. The combined release evaluation belongs to ticket 09.
