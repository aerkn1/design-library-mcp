# 04 Query structured tokens

**Parent** — [Local design library MVP](../spec.md) · Stories 3, 7, 13, 15

**Status** — done

**Blocked by** — [03 Read bounded sections and resources](03-bounded-sections.md)

## What to build

Inspect design tokens by group or exact path, including original values, references, units and any limitations.

## Acceptance criteria

- [x] Expose the token inventory with get_design_tokens and the tokens resource. Read multiple groups and an exact path using a fixture.
- [x] Preserve raw names, scalar spelling, units and line ranges. Demonstrate a missing group, reference cycle and unresolved reference without guessing values.
- [x] Detect malformed or duplicate YAML keys and unsafe tags. Preserve readable Markdown when possible and expose a precise partial diagnostic.
- [x] Show paged retrieval of a large group, keeping each scalar intact and distinguishing missing values from omissions.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F3, F4, Q07–Q09. Use synthetic fixtures for independent acceptance. The associated Q cases repeat these checks on the pinned collection in ticket 09.

## Comments

[Delivery tracker](../../README.md)

2026-12-27 — Started token indexing and MCP acceptance checks.

### 2026-12-27 acceptance evidence

- **Fixture.** Ran `.venv/bin/python -m design_library.build tests/fixtures/tokens build/palette-04 --synthetic palette-v1`. All four intentionally partial references were retained. The `palette` document contains cyclic and unresolved references. The other three have duplicate keys, malformed YAML or unsupported tags. Token reads reported the corresponding reason at source lines 4, 2 and 3 respectively. Their Markdown overviews remained retrievable.
- **Host MCP.** `.venv/bin/python -m pytest -q` passed 13 tests in 6.36 seconds. Python 3.13.13, MCP 1.26.0, pytest 8.4.2, PyYAML 6.0.3, SQLite 3.51.3. The fixture client checked raw `'016.0px'` at line 4, `1.10`, a dotted key segment, multiple ordered groups, missing selectors, compound references and cursor mismatch. A separate fixture preserved a complete Unicode block scalar with CRLF at lines 3–5. A 256-token request returned a budget error and a larger request returned the whole scalar.
- **Offline container.** Built with `docker build --target pinned --build-context collection=build/palette-04 -t design-library-mcp:tokens-04 .`. Ran `TOKENS_IMAGE=sha256:1b93021b48c24aafd23e7a9a1968ba7ecc2ffd1a5ddbae9a293d59a38935ef15 .venv/bin/python -m pytest -q -s tests/test_tokens.py::test_token_session`. The real SDK client used `docker run --rm -i --network=none --read-only` and passed in 1.58 seconds. At a 256-token budget the 38-path fixture inventory traversed eight identical tool/resource pages. The 28-value scale group traversed seven pages, without splitting values or losing their order. Peak estimated size across those reads was 238 tokens.
- **Pinned corpus on the host.** Ran `.venv/bin/python -m design_library.build build/upstream.git build/pinned-04 --revision 990a5dcc995de6690a4af28ad65c2cad0b2eb475`. The index contains 32,850 scalar records, including 288 with multiple references. Reconciliation remained 121 complete, 13 partial and zero rejected across 134 documents. A real stdio client called `get_design_tokens` with `paths=[["spacing","md"]]` for `linear.app` and `paths=[["rounded","md"]]` for `airbnb`. Results were `16px` at line 125 and `14px` at line 146, checked against the original files. Responses used 85 and 83 estimated tokens. Linear’s absent `["spacing","unrecorded-04"]` returned one `missing_evidence` gap, no values and 59 estimated tokens. Pinned release-image evaluation remains assigned to ticket 09.
