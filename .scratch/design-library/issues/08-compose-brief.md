# 08 Compose a bounded design brief

**Parent** — [Local design library MVP](../spec.md) · Stories 6, 11, 12, 13, 15

**Status** — done · Fixture, pinned host and offline image verified

**Blocked by** — [03 Read bounded sections and resources](03-bounded-sections.md), [04 Query structured tokens](04-structured-tokens.md)

## What to build

Collect selected component passages, sections and tokens in one cited brief ordered by the caller.

## Acceptance criteria

- [x] Use fixture references to select a component via a heading alias, a nested section and a token path directly. No search or comparison call is required.
- [x] Preserve priority, deduplicate identical source spans and retain different values under the same path with both citations.
- [x] Return ambiguous and unavailable selectors explicitly. Preserve caveats and identify material omitted for size. Demonstrate two budgets and a continuation.
- [x] Verify the response contains source evidence only and no synthesized project decision. Confirm embedded instructions stay inert.

## Accepted decision

### Source evidence and agent responsibility

A site analysis can mix observations, recommendations and explicitly missing information. Provide deterministic, bounded excerpts and structured tokens with citations and gaps, leaving design judgment and synthesis to the calling agent.

This keeps retrieval inspectable offline. The server cannot resolve a style conflict by choosing a preferred brand, invent an undocumented interaction, or promote a reference to a project decision.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F4, F6, Q18–Q19. Use synthetic fixtures for independent acceptance. The associated Q cases repeat these checks on the pinned collection in ticket 09.

## Comments

2026-12-27 — Started composition through the fixture compiler and MCP stdio client.

### 2026-12-27 acceptance evidence

- **Synthetic fixture.** Ran `.venv/bin/python -m design_library.build tests/fixtures/brief build/brief-08 --synthetic brief-v1`. Both references were complete. A real SDK client called the tool directly after initialization. It checked alias resolution under Components, exact nested sections, independently cited scalar values, ambiguous and missing selections, a quoted instruction, and a source caveat. The 256-token traversal reconstructed a child followed by the unclaimed lines of its parent. Repeated evidence appeared once, while repeated unavailable paths kept their request coordinates. A separate fixture exercised a bounded preview of 41 ambiguous candidates and cursor rejection after a line-ending change.
- **Local verification.** Ran `.venv/bin/python -m pytest -q`. All 21 tests passed in 11.82 s on arm64 Python 3.13.13, MCP SDK 1.26.0, SQLite 3.51.3 and pytest 8.4.2. A replay with `.venv/bin/python tests/benchmark_slices.py build/pinned-05 --runs 1` matched the earlier content digests, bytes and page counts across ten workloads and 146 pages.
- **Offline fixture.** Built `docker build --target pinned --build-context collection=build/brief-08 -t design-library-mcp:brief-fixture-08 .`. Ran `BRIEF_IMAGE=sha256:eff50482f7d4c5574d70fcbb47b10fa2f117ba758925a9c708cd6c41274df905 .venv/bin/python -m pytest -q tests/test_brief.py::test_brief_session`. The same fixture traversal passed in 1.81 s.
- **Pinned build and host.** Ran `.venv/bin/python -m design_library.build build/upstream.git build/brief-08-pinned --revision 990a5dcc995de6690a4af28ad65c2cad0b2eb475`. Compilation took 3.60 s. A recursive directory comparison with `build/pinned-05` was byte-identical. The [pinned client](../../../tests/check_pinned_brief.py) passed on schema 5 and the saved schema 4 snapshot.
- **Offline pinned image.** Built `docker build --target pinned --build-context collection=build/brief-08-pinned -t design-library-mcp:brief-08 .`. Ran `.venv/bin/python tests/check_pinned_brief.py build/brief-08-pinned --image sha256:6f29a6af11d3bad1deb448b1be5959c698182499e86d051faa2ee4df5827236d`. Both fixture and pinned clients ran Docker with `--network=none --read-only`. Times below cover one request and all continuations after initialization.

| Case | Evidence verified against the originals | Budget / pages | Total bytes / estimated tokens | Container time |
| --- | --- | --- | --- | ---: |
| Q18 · ordered brief | Notion typography lines 527–556, Linear spacing line 125, Airbnb Search Surface lines 464–469. Every omitted remainder was retrievable. | 400 / 3 | 4,013 / 1,004 | 11.97 ms |
| Q19 · repeated passage and differing values | Same Airbnb passage selected by alias and exact section returned once. Linear’s 16px at line 125 and Airbnb’s 12px at line 155 retained separate citations. | 1,200 / 1 | 1,379 / 345 | 2.38 ms |

[Public interface](../../../docs/contract.md#design-briefs) · [Delivery tracker](../../README.md)
