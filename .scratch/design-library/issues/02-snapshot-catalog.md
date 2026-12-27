# 02 Build and browse the pinned collection

**Parent** — [Local design library MVP](../spec.md) · Stories 2, 3, 13, 14, 15

**Status** — done

**Blocked by** — [01 Read one fixture in offline Docker](01-offline-fixture.md)

## What to build

Build a candidate from the complete upstream tree and browse a paged catalog that accounts for every discovered reference.

## Acceptance criteria

- [x] Acquire the pinned tree separately from serving. Preserve original files, hashes, copyright and license. Reject path escapes, links and duplicate IDs.
- [x] Report discovered, complete, partial and rejected counts with reasons. Verify the sums, detect an empty or damaged build and preserve the previous working artifact.
- [x] Read design://catalog across multiple pages without missing or duplicating IDs. Include snapshot, available selector inventory, surface evidence or unknown, and diagnostics.
- [x] Build twice from the same inputs and compare normalized inventories and citations. Show a refresh diff from a changed fixture. Allow later tickets to enrich the selector inventory without renaming IDs.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F2, F3, Q01–Q02. Use the [candidate source record](../../../docs/sources.md) for the pinned run.

## Comments

[Delivery tracker](../../README.md)

2026-12-27 — Started pinned inventory and catalog acceptance.

### 2026-12-27 acceptance evidence

- **Synthetic fixtures.** `.venv/bin/python -m pytest -q` passed all nine tests with Python 3.13.13, pytest 8.4.2, MCP 1.26.0, markdown-it-py 3.0.0 and PyYAML 6.0.3. Refreshing the one-entry fixture preserved its original digest and added 25 IDs. One added document had a duplicate YAML key. The new catalog reported 25 complete and one partial entry. The suite also exercised malformed and tagged YAML, absent licenses, linked inputs, invalid UTF-8, an empty catalog, a damaged packaged original, failed candidate publication, malformed resource requests and the original stdio workflow.
- **Pinned corpus.** Followed the [acquisition and replay commands](../../../docs/sources.md#acquire-and-compile-the-pinned-catalog) at commit `990a5dcc995de6690a4af28ad65c2cad0b2eb475`. Both the license and all 134 original files matched their Git blobs byte for byte. Q01 reconciled 121 complete + 13 partial + 0 rejected = 134 discovered. The ten `no_overview` records (kraken, lamborghini, lovable, mastercard, runwayml, sanity, spotify, starbucks, tesla, theverge) start with a visual theme section. The other three (elevenlabs, raycast, supabase) have YAML parser errors at source line 4 and retain their overview. “Complete” applies to this catalog compiler’s fields.
- **Repeatability.** Rebuilt with the same command and destination `build/pinned-02-repeat`. Both `cmp build/pinned-02/manifest.json build/pinned-02-repeat/manifest.json` and the equivalent build-report comparison succeeded. The two manifests include identical source digests and the same SQLite digest, covering the catalog names and citation ranges. Manifest SHA-256 `9db954a814700b3b00c47161802f3e7f99f333db1b63c07edf4a5f46a559f149`.
- **Container.** Built the separate arm64 candidate and inspected image ID `sha256:91bb2d7d447d02d4ff019ee10d3a3a9ae2f1e992985570eb26c1744051692fbb`, user `65532:65532`. Ran `.venv/bin/python tests/check_pinned_catalog.py build/upstream.git build/pinned-02 --image sha256:91bb2d7d447d02d4ff019ee10d3a3a9ae2f1e992985570eb26c1744051692fbb`. The SDK client started the image with `docker run --rm -i --network=none --read-only`, initialized, listed resources, read `design://catalog` and followed every continuation. Nine pages returned exactly 134 unique ordered IDs, maximum 1,193 estimated tokens per page. For Q02, `stripe` returned `Stripi-Inspired-design-analysis` at `design-md/stripe/DESIGN.md` line 3. The local candidate produced the same inventory and spot check.
- **Fixture image regression.** `docker build -t design-library-mcp:fixture-02 .` and `FIXTURE_IMAGE=design-library-mcp:fixture-02 .venv/bin/python -m pytest -q tests/test_stdio.py` passed both offline stdio tests. Release promotion and the complete 20-question evaluation belong to ticket 09.
