# 03 Read bounded sections and resources

**Parent** — [Local design library MVP](../spec.md) · Stories 4, 5, 6, 13, 15

**Status** — done

**Blocked by** — [01 Read one fixture in offline Docker](01-offline-fixture.md)

## What to build

Retrieve an overview, nested passage or explicit full reference from a fixture through equivalent tool and resource reads.

## Acceptance criteria

- [x] Use a multi-heading fixture with frontmatter, fenced headings, a table, repeated headings and an unknown heading. Show stable selectors and accurate source ranges.
- [x] Read overview, sections and explicit full text through get_design and matching resource templates. Handle an encoded nested path and reject invalid locators.
- [x] Page a long result deterministically under the complete response budget. Verify Unicode, single oversized lines, a budget error, invalid cursors and reconstruction without lost source text.
- [x] Distinguish missing sections, author caveats and budget omissions. Prove resource and tool parity on the same fixture without depending on the full catalog.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F2, F4, F5, Q03–Q06. Use synthetic fixtures for independent acceptance. The associated Q cases repeat these checks on the pinned collection in ticket 09.

## Comments

[Delivery tracker](../../README.md)

2026-12-27 — Started section compilation and bounded stdio reads.

### 2026-12-27 acceptance evidence

- **Fixture and compiler.** Compiled `tests/fixtures/sections` with `.venv/bin/python -m design_library.build tests/fixtures/sections build/sections-03 --synthetic atlas-v1`. Reported one complete reference, FTS5 enabled, Python 3.13.13 and SQLite 3.51.3. Schema 3 records derived section paths, direct and subtree ranges, original heading titles and table spans. Older compiled artifacts retain their overview and catalog support. Rebuild to index all sections.
- **Host MCP.** `.venv/bin/python -m pytest -q` passed 11 tests with pytest 8.4.2 and MCP 1.26.0. The stdio client listed three design templates and checked identical tool and resource pages. `responsive_behavior/collapsing_strategy~2` returned lines 11–12. The inventory retained `ink_paper` and excluded the fenced pseudoheading. The Known Gaps body cited line 18. An absent section, an invalid URI, a budget too small for a complete gap, unrelated cursors and a changed source under the same fixture revision each produced the expected outcome.
- **Offline fixture image.** Built separately with `docker build --target pinned --build-context collection=build/sections-03 -t design-library-mcp:sections-03 .`. Ran `SECTIONS_IMAGE=sha256:404d1379321d46757418d209049bd642b5bf0591a32d85dcca2b537e4ce95203 .venv/bin/python -m pytest -q -s tests/test_sections.py::test_bounded_reads` (the equivalent file-level run passed before adding the independent host stale-source case). Client invocation used `docker run --rm -i --network=none --read-only` with the immutable ID. At a 256-token budget, 13 pages reconstructed all 6,825 UTF-8 bytes exactly, including the final Unicode line without a newline. There were nine fragments and three repeated table headers. The complete pages totaled 12,855 bytes on one retrieval path, with a peak of 256 estimated tokens. The test compared each resource page with the corresponding tool page and verified fragment offsets against the original.
- **Pinned corpus on the host.** Rebuilt `build/sections-03-pinned` from `build/upstream.git` with `--revision 990a5dcc995de6690a4af28ad65c2cad0b2eb475`. The real MCP catalog replay (`tests/check_pinned_catalog.py`) reconciled all 134 IDs in 39 pages with the enriched selectors. Default-budget resource reads returned Linear’s navigation collapse below 768px at lines 520–526, Airbnb’s below-744px mobile row in lines 518–538, and Notion’s explicitly unobserved timing alongside the 150–200ms recommendation at lines 816–821. Six full-resource pages reconstructed Linear’s 24,354 original bytes. The pinned release-image evaluation belongs to ticket 09.
