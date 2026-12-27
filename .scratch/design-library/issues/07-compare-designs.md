# 07 Compare designs with gaps

**Parent** — [Local design library MVP](../spec.md) · Stories 6, 10, 12, 13

**Status** — done · Fixture, pinned host and offline image verified

**Blocked by** — [03 Read bounded sections and resources](03-bounded-sections.md), [04 Query structured tokens](04-structured-tokens.md)

## What to build

Compare selected section paths and token values across references while preserving each source's qualifications.

## Acceptance criteria

- [x] Use a multi-design fixture to request at least one nested section and one token dimension. Preserve supplied row and column order.
- [x] Return a cited cell for each observed value, including conflicting units or values. Avoid choosing a preferred implementation.
- [x] Keep an explicit source caveat separate from a missing cell and a budget omission. Verify page continuation preserves matrix coordinates.
- [x] Reject duplicate design IDs, unknown IDs and malformed dimensions predictably. Demonstrate the slice without search or catalog dependencies.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F4, F6, Q16–Q17. Use synthetic fixtures for independent acceptance. The associated Q cases repeat these checks on the pinned collection in ticket 09.

## Comments

2026-12-27 — Started comparison through the fixture build and public MCP stdio client.

### 2026-12-27 acceptance evidence

- **Fixture build.** Ran `.venv/bin/python -m design_library.build tests/fixtures/compare build/compare-07 --synthetic compare-v1`. The report retained two complete designs and one partial design with malformed YAML. Nothing was rejected.
- **Fixture client.** The first MCP request in the SDK session was a comparison. The tool returned Fern’s quoted `'0.75rem'` and Alder’s `12px` at their own line 3, in requested order. The nested navigation cell preserved Fern’s keyboard caveat at line 11. Alder’s missing Known Gaps selector and Mist’s malformed YAML produced separate qualified cells. A 256-token traversal reconstructed a Unicode section with original CRLFs and all eight row/column coordinates. The client rejected bad dimensions, IDs, and reordered or rebudgeted continuations. Separate host cases rejected a cursor after a source-only line-ending change with an identical database digest and recovered a complete oversized scalar after increasing the budget.
- **Host regression.** Ran `.venv/bin/python -m pytest -q` with arm64 Python 3.13.13, SDK 1.26.0, SQLite 3.51.3 and pytest 8.4.2. All 19 tests passed in 11.43 s. The ten workloads from `.venv/bin/python tests/benchmark_slices.py build/pinned-05 --runs 1` retained the earlier page counts, byte counts and content hashes across 146 pages.
- **Offline fixture.** Built `docker build --target pinned --build-context collection=build/compare-07 -t design-library-mcp:compare-fixture-07 .`. Ran `COMPARE_IMAGE=sha256:efd5a0205041082f0ed201ce136cac658e83029ebcc1f48286bd1085ed26fa64 .venv/bin/python -m pytest -q tests/test_compare.py::test_compare_session`. The fixture client passed in 1.70 s.
- **Pinned host.** Ran `.venv/bin/python tests/check_pinned_compare.py build/pinned-05` at `990a5dcc995de6690a4af28ad65c2cad0b2eb475`. The same checks also passed on the saved schema 4 artifact `build/pinned-04`, which predates design search.
- **Offline pinned image.** Built `docker build --target pinned --build-context collection=build/pinned-05 -t design-library-mcp:compare-07 .`. Ran `.venv/bin/python tests/check_pinned_compare.py build/pinned-05 --image sha256:7ee55ffd0b48eb71fdcd0dd9c928b90ad1b2ef0b8ad3bb9a7ada9b61e18f098d`. Both Docker clients launched with `--network=none --read-only`. The table gives one timed request per case, excluding initialization.

| Case | Evidence checked against the original | Pages | Bytes / estimated tokens | Pinned container time |
| --- | --- | ---: | ---: | ---: |
| Q16 · medium spacing | Linear’s 16px at line 125 and Airbnb’s 12px at line 155 | 1 | 582 / 146 | 6.18 ms |
| Q17 · Known Gaps | Linear’s section at lines 542–548 with a cited source limitation, and a missing section cell for Stripe | 1 | 1,559 / 390 | 3.42 ms |

[Comparison contract](../../../docs/contract.md#design-comparison) · [Pinned replay](../../../tests/check_pinned_compare.py) · [Delivery tracker](../../README.md)
