# 10 Check Python code quality in CI

**Parent** — [Local design library](../spec.md) · Post-MVP maintenance

**Status** — done

**Dependencies** — [Release evaluation](09-release-evaluation.md) verified.

## Acceptance criteria

- [x] Pin Ruff for development and CI, covering the first-party server, compiler, tests and evaluation clients.
- [x] Run lint and format checks on pushes and pull requests and document equivalent contributor commands.
- [x] Establish a passing baseline. Verify the real stdio fixture and compare release responses with the archived evidence.

## Comments

2026-12-27 — Started from the published CI workflow. It ran the fixture suite and Docker smoke test. Ruff found import-order and ambiguous-name findings and formatting changes across 37 Python files.

2026-12-28 — Ruff 0.17.8 and Python 3.13.13. Both `python -m ruff check .` and `python -m ruff format --check .` passed across all 37 Python files. Stdin negative controls confirmed that an undefined name and unformatted Python each fail their respective check. [CI steps](../../../.github/workflows/ci.yml) · [Contributor commands](../../../CONTRIBUTING.md)

- **Synthetic fixtures.** `python -m pytest -q tests` passed 23 on macOS arm64 with the case-collision test skipped. The offline Linux arm64 evaluation container passed all 24 tests. The rebuilt fixture image also passed both tests in `FIXTURE_IMAGE=design-library-mcp:quality-fixture python -m pytest -q tests/test_stdio.py`.
- **Pinned corpus.** Recompiled revision `990a5dcc995de6690a4af28ad65c2cad0b2eb475` and compared its manifest and build report with the archived files using `cmp`. Both matched byte for byte.
- **Pinned image.** Ran `tests/release/evaluate.py` against the rebuilt offline image. All 20 questions passed. Its 66 request–response pages matched the archived records, and `cmp` confirmed the entire [raw transcript](../../../docs/evaluations/2026-12-27/questions/session.jsonl) was byte-identical.
