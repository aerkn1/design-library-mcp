# Performance review of slices 01–05

On 2026-12-27 the offline service served ten pinned workloads with identical evidence before and after the changes below. The largest latency reduction was a broad design search. Building the pinned collection also took less than half the original time. The public contract and SQLite schema stayed at their existing versions.

## Measurements

The host was macOS arm64 with Python 3.13.13, MCP Python SDK 1.26.0, SQLite 3.51.3 and PyYAML 6.0.3. The source was `990a5dcc995de6690a4af28ad65c2cad0b2eb475`, containing 134 designs, 32,850 scalar tokens and 12,929 search records.

Each host column is the median of five fresh stdio server processes using the same index and normal filesystem caching. Within each session the client ran the rows in the order shown and followed every continuation. Timings include client round trips, JSON decoding and recording the response. The Docker column is one verification run on the revised image. Byte counts cover the returned MCP text content.

| Workload | Pages | Bytes | Host before (ms) | Host after (ms) | Docker after (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Launch through MCP initialization | — | — | 384.21 | 382.96 | 1091.90 |
| Entire catalog | 39 | 164,037 | 97.21 | 62.95 | 82.61 |
| Linear overview | 1 | 3,578 | 5.51 | 3.98 | 6.67 |
| Linear nested responsive section | 1 | 701 | 2.44 | 1.09 | 1.62 |
| Linear full source | 6 | 28,268 | 15.35 | 7.82 | 12.41 |
| Exact spacing token | 1 | 337 | 1.56 | 1.18 | 2.31 |
| Linear token inventory, 256-token budget | 54 | 50,991 | 92.26 | 62.46 | 92.78 |
| Linear components group, 256-token budget | 39 | 34,603 | 62.66 | 42.87 | 62.15 |
| Search for `navy sticky` | 1 | 2,975 | 2.10 | 2.11 | 2.79 |
| Search for `the`, limit 20 | 3 | 13,437 | 108.34 | 17.38 | 22.76 |
| Marketing search for `near-black canvas` | 1 | 4,020 | 2.94 | 2.61 | 3.84 |

Startup was effectively flat. In separate five-run checks, a short-lived Python process importing FastMCP took 362 ms median and opening a verified snapshot in an existing interpreter took 22 ms median. Streaming the database checksum reduced peak Python allocation during snapshot opening from 17.31 MB to 8.23 MB. The service still retains about 8.18 MB of Python allocations after opening, including decoded originals. Catalog size and broad first-page search cost are worth remeasuring at the next corpus refresh. These serial measurements establish neither concurrent throughput nor tail latency.

## Changes and evidence

- **Compiler.** The original profile showed 272 Git invocations and two YAML passes on valid frontmatter. The compiler now inventories the Git trees and reads validated document blobs through one batch reader, totaling five Git processes for the pin. YAML tag, alias and depth checks run during node composition. A timed build went from 8.23 s to 3.76 s. These are individual wall-clock observations. A recursive comparison of the published directories found byte-identical originals, license, report, manifest and SQLite database. The database SHA-256 was `acdbc9da5e101589e846a632a7af056f7eddf5579935c035807a11b9e64f130b`.
- **Catalog and passages.** One joined query fetches metadata for a catalog page. Section previews account for each key once. Repeated passage reads reuse the same design's section and line indexes. The complete catalog also traversed successfully through real clients on saved snapshots for schemas 1–5.
- **Tokens and discovery.** A token continuation seeks into its group and skips prior selectors. Broad search ranks passages, selects one winner per design and computes excerpts only for those winners. A repeated page request can reuse the bounded ranking. A common page encoder accounts for UTF-8 evidence and continuation fields. The two readers share whole-record packing and cursor validation.
- **Fixture.** All 15 local tests passed, including regression assertions for a missing group between repeated multi-page groups, YAML aliases, and accepted and rejected nesting depths. Existing assertions exercised budget failures, source fragments, citations and malformed cursors through stdio.
- **Pinned host.** The catalog reconciled all 134 references with the Git originals, including 121 complete and 13 partial. The fullest page used exactly 1,200 estimated tokens. The search acceptance check returned Linear first for its exact ID and Notion first for `navy sticky`, citing line 4. The filtered query returned Linear fourth with its surface citation on line 4.
- **Offline Docker.** A real SDK client launched the reviewed pinned image with `--network=none --read-only`. The page counts, byte counts and per-workload SHA-256 digests of the complete returned text matched both host versions across all 146 pages. The verified local image reference was `sha256:5bd43674f3b99904082d99c2cf4bb5225b20e3a5485aaea6f06ba1b087b987a9`.

## Reproduce

Use the project virtual environment and local bare upstream checkout. Choose a fresh destination for each timed build. The [benchmark client](../tests/benchmark_slices.py) reports every timing sample and content digest as JSON. Running it on the same snapshot across service versions keeps the evidence comparison meaningful.

```sh
/usr/bin/time -p .venv/bin/python -m design_library.build build/upstream.git build/review-replay --revision 990a5dcc995de6690a4af28ad65c2cad0b2eb475
.venv/bin/python -m pytest -q
.venv/bin/python tests/check_pinned_catalog.py build/upstream.git build/review-replay
.venv/bin/python tests/check_pinned_search.py build/review-replay
.venv/bin/python tests/benchmark_slices.py build/review-replay --runs 5
docker build --target pinned --build-context collection=build/review-replay -t design-library-mcp:review-05 .
.venv/bin/python tests/benchmark_slices.py build/review-replay --runs 1 --image design-library-mcp:review-05
```
