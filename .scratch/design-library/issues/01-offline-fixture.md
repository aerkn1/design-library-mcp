# 01 Read one fixture in offline Docker

**Parent** — [Local design library MVP](../spec.md) · Stories 1, 4, 13, 15

**Status** — done

**Blocked by** — None (can start immediately)

## What to build

Launch a local image from a real MCP client and read one small synthetic design overview with a traceable source.

## Acceptance criteria

- [x] Pin compatible Python, MCP SDK and build dependencies. Document a repeatable fixture build and prove FTS5 is available inside the image.
- [x] Compile a tiny local document through the snapshot build interface. Mark the revision as synthetic. Retrieve its exact overview and 1-based source range with get_design.
- [x] Complete a real stdio handshake, tool discovery, successful read, unknown-ID error and clean shutdown. Observe no log output on protocol stdout.
- [x] Run unprivileged with networking disabled, a read-only root, no credentials and no host mounts. Record the actual image identifier and client invocation.

## Accepted decision

### Offline distribution and refresh

Repeated design research should work on a disconnected machine and remain reproducible between sessions. Build a Docker image with the pinned original documents and a precomputed SQLite FTS5 index, then let each client run a read-only stdio process.

Refreshing the library requires a deliberate rebuild. An old image remains useful for reproducing past results. This excludes live GitHub retrieval and a shared database daemon from the serving path.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F1, F2. Use synthetic fixtures for independent acceptance. The associated Q cases repeat these checks on the pinned collection in ticket 09.

## Comments

See the [tracker](../../README.md) for dependent tickets.

2026-12-27 — Started fixture compiler and stdio acceptance work.

### 2026-12-27 fixture results

- Host build on Darwin arm64. Ran `.venv/bin/python -m design_library.build fixtures build/folio-v1 --synthetic folio-v1` with Python 3.13.13, SQLite 3.51.3, markdown-it-py 3.0.0 and mdurl 0.1.2. The build report listed one complete ID, `folio`, and FTS5 succeeded. The retained original's SHA-256 is `1768a75c53004ffa2e688dadcd2831342356072191e97f39089fd2f0d39e0d08`.
- Direct query `Snapshot(Path("build/folio-v1")).overview("folio", 256)` returned the two original lines including the instruction-like sample label. Checked inclusive lines 5–6 against the retained source. Complete JSON was 365 UTF-8 bytes and 92 estimated tokens. Missing and path-like IDs returned `unknown_design`. Replacing a copy of the SQLite file with invalid bytes raised `damaged index`.
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 pytest -q tests/test_build.py` passed both compiler checks with host pytest 7.1.1, Python 3.9.12 and SQLite 3.38.2. The second case rejects a symlink without publishing the destination. `python3.13 -m compileall -q design_library tests` passed.
- MCP SDK 1.26.0 and its runtime pins are specified. The SDK is absent locally. Package installation could not reach the index and this session disallows escalation. The SDK client suite could not collect. Dependency resolution, handshake, tool result, resource rejection, protocol stdout and EOF exit await a run with dependencies installed.
- Docker CLI 28.2.2. `docker build -t design-library-mcp:fixture .` failed on daemon socket access. No image identifier, container FTS5 result or isolated launch was observed. [Build, client invocation and acceptance commands](../../../CONTRIBUTING.md#run-the-fixture). To inspect the image's build report, run `docker run --rm --network=none --read-only --entrypoint cat design-library-mcp:fixture /snapshot/build-report.json`.
- Pinned collection validation belongs to tickets 02 and 09. Dependent tickets stay blocked.

### 2026-12-27 local SDK verification

The shared environment now has Python 3.13.13, MCP 1.26.0 and pytest 8.4.2. Running `.venv/bin/python -m pytest -q` passed all four tests in 1.52 seconds. The SDK client launched the local Python server, initialized, discovered `get_design` and retrieved the exact `synthetic:folio-v1` overview at lines 5–6. Both invalid IDs produced tool errors and the unsupported resource produced a protocol error. The raw stdio check observed only the initialization response and exit code zero after EOF.

The Docker CLI still returned `connect: operation not permitted` at the daemon socket. The image ID, in-image FTS5 and isolated container session remain open.

### 2026-12-27 container verification

Verified the arm64 image tagged `design-library-mcp:fixture` with ID `sha256:9998f85da21ca00cc8f78d4d29cb6618ce63f24812cc24bb1bd5c1b4285cece5`. Image inspection reported runtime user `65532:65532`. The following commands reproduce the checks from the project root.

```sh
image_id=sha256:9998f85da21ca00cc8f78d4d29cb6618ce63f24812cc24bb1bd5c1b4285cece5
docker image inspect --format '{{.Id}} {{.Config.User}} {{.Architecture}}' design-library-mcp:fixture
FIXTURE_IMAGE="$image_id" .venv/bin/python -m pytest -q tests/test_stdio.py
docker run --rm --network=none --read-only --entrypoint cat "$image_id" /snapshot/build-report.json
```

Both container tests passed in 2.52 seconds. The MCP 1.26.0 client launched `docker run --rm -i --network=none --read-only "$image_id"` with no host mounts or credentials supplied. It initialized, discovered `get_design` and retrieved both original lines 5–6 for `folio` within the requested 256-token budget. The tests also verified unknown-ID errors, resource rejection, protocol stdout and clean exit on EOF. The packaged build report recorded `synthetic:folio-v1`, one complete ID (`folio`), `fts5: true`, Python 3.13.13 and SQLite 3.40.1.
