# Architecture

The MVP answers one question well. Given a design task, which passages and tokens can an agent use, where did they come from, and what remains unknown?

[Offline distribution](../.scratch/design-library/issues/01-offline-fixture.md#offline-distribution-and-refresh) and [source evidence](../.scratch/design-library/issues/08-compose-brief.md#source-evidence-and-agent-responsibility) govern every path. The [contract](contract.md) defines the observable interface.

```text
Build or refresh
  upstream revision + license + parser rules
       → acquire and verify source snapshot
       → compile Markdown, YAML and source ranges
       → reconcile inventory and check index
       → package originals, manifest, SQLite and Python runtime

Local request
  MCP client ⇄ stdio ⇄ Python SDK ⇄ design queries ⇄ immutable SQLite
                                     ↓
                              selected evidence
                                     ↓
                      citations, gaps and budget check
                                     ↓
                             MCP tool or resource
```

## One build, many local sessions

| Module | Interface and responsibility | Delivery |
| --- | --- | --- |
| Snapshot compiler | Given a local source tree and revision, produce a manifest, validated index and diagnostic report. Keep acquisition separate so fixtures work offline. | 01–04 |
| Design library | Look up identities, sections and token paths, rank search results and align selections. Own aliases, ordering and gap handling. | 01–08 |
| Response formatting | Assemble the complete public payload within a budget and keep each datum attached to its source. Shared by resources and tools. | 01, 03, 07, 08 |
| MCP adapter | Register typed tools and resource templates, validate requests, translate errors and maintain clean stdio. | 01 onward |
| Image build | Package only the runtime and verified artifacts. Run the same client checks against a fixture image and a release candidate. | 01, 02, 09 |

Use Python, the [official MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) with FastMCP, Pydantic for contracts, markdown-it-py for block structure, safe PyYAML parsing and SQLite with [FTS5](https://www.sqlite.org/fts5.html). Pin compatible versions and record the Python and SQLite versions when building ticket 01. Test FTS5 in the selected image before depending on it. Use pytest with a real MCP client. Keep one process per stdio client.

## Snapshot compiler

1. Resolve the [source pin](sources.md) outside the serving process. Require a full commit ID for a release. Read the exact tree locally. Permit a clearly marked synthetic fixture mode for testing.
2. Inventory regular files matching `design-md/<id>/DESIGN.md`. Reject path escapes, symlinks, duplicate identities and unexpected encodings. Retain original bytes, file digest and the upstream license. Do not execute or load linked assets.
3. Parse optional frontmatter with a safe loader, duplicate-key detection and input limits. Preserve original scalar text, units and token references. Use source marks for line numbers. Report bad YAML or unclosed delimiters without inventing fields.
4. Parse Markdown headings outside fenced code, preserving the frontmatter line offset, nested headings, lists and tables. Keep direct body ranges separate from descendant ranges to avoid double indexing. Include text before the first heading. Preserve unknown headings and repeated names.
5. Normalize lookup keys separately from display text. Map both “Elevation” and “Elevation & Depth” to `elevation`, and “Top Navigation” and “Navigation” to `navigation`. Keep path and occurrence identifiers when keys collide. Version aliases and any curated tags alongside the compiler.
6. Validate references, counts, line ranges, license and integrity. Reconcile every discovered file with complete, partial or rejected status and reasons. A failed or empty build, missing license, unresolved identity collision, rejected file or unexplained loss blocks promotion. Partial files require visible diagnostics and review before release. Retain the prior working image.

### Logical data model

| Record | Key | Data |
| --- | --- | --- |
| Snapshot | revision + compiler configuration digest | Repository, schema version, alias version, source inventory, license, build diagnostics |
| Design | snapshot + directory ID | Display name, source path, digest, description, surface and supporting citation or unknown |
| Section | design + heading path + occurrence | Parent, lookup key, original title, source range, own text and document order |
| Token | design + path segments | Raw value, reference if present, range, parse status |
| Search document | design + section or metadata field | Indexed title, aliases, description, body and locator |

A single image serves one snapshot. Derived rows refer back to it. Store only evidence-backed surface tags. Keep uncertain classification as `unknown`. Record the origin of inferred lookup aliases separately from source text.

## Query path

- Use scoped, bound queries. Convert user input to escaped search terms and controlled aliases. No raw FTS syntax, SQL, paths or URLs supplied by a caller. Filter by exact IDs and surface before limiting.
- Weight heading and alias matches above body-only hits using BM25. Prefer an exact directory ID for design lookup. Deduplicate by design for discovery and by passage for pattern search. Resolve ties by design ID and source order.
- Retrieve complete semantic units where possible. For comparison, align by requested dimension and show each source independently. For composition, retain caller priority and deduplicate by locator. Keep incompatible values attributed to their sources.
- Preserve warnings and missing evidence under the [response rules](contract.md). Never infer product behavior from a brand identity. The consuming agent decides whether an example fits.

## Serving modules

The serving modules divide responsibility by the evidence they handle. `library.Snapshot` verifies packaged inputs, opens immutable SQLite connections and owns per-snapshot caches. It retains up to four passage indexes, 16 token-group layouts and up to 16 ranked result sets per search tool. Each result set contains at most 20 designs or passages. Cache eviction affects the work required to resume a cursor. Its meaning depends only on the snapshot and request.

`passages` locates and splits source text with its headings, tables and gaps. `token_reads` locates scalars and groups. `discovery` ranks and deduplicates design matches. `patterns` uses the same ranked index rows with design and surface filters, then deduplicates by source passage. It uses FTS5 match locations to select body evidence and the passage reader to recover original text, line endings and table context. `paging` owns response-size accounting and whole-record pagination for token and search results. Passage continuations also carry character positions because a single passage can span multiple pages. The [performance review](performance.md) records the costs of these choices.

`comparison` traverses dimensions and designs in caller order. It shares the passage reader’s source-fragment selection and the token reader’s exact lookup and diagnostic handling. Each candidate fragment is sized inside its complete matrix page. Comparison cursors bind the original file digests because a character offset depends on the original line endings.

The brief planner resolves component aliases against the indexed heading hierarchy. It assigns overlapping lines to the earliest selector before pagination, so a budget change cannot alter which reference supplies them. Section fragments and token values use the same readers as direct retrieval. Cursors bind the request, budget, index and selected original digests. [Brief contract](contract.md#design-briefs)

## Docker target

Build dependencies in a separate stage. Copy only the pinned runtime, packaged sources, license, manifest and closed SQLite database into the final image. Exclude development skills, credentials, caches and host project files. Run unprivileged, disable Python bytecode writes, avoid temporary disk writes and open the verified SQLite file read-only with no pending WAL. Fail startup with a diagnostic on stderr if artifacts are incompatible. Stdout carries protocol traffic only.

Intended invocation once ticket 01 supplies a fixture image, replacing the tag with the verified version for release:

```sh
docker run --rm -i --network=none --read-only design-library-mcp:fixture
```

A client launches `docker` with that argument list and keeps stdin open. No TTY, port mapping, credentials, host volume or running database is required. Validate request handling and shutdown through the client. Treat Docker availability as an explicit test prerequisite.

## Refresh and rollback

Build a separate candidate at the new SHA. Diff the manifests and inspect added, missing, renamed and partial references. Re-run the [evaluation](validation.md) against the candidate, reviewing changed expected results against the new sources. Record the source pin, compiler version, image digest and findings before selecting it. Revert the client to the previous image digest to roll back. No automatic runtime updates.
