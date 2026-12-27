# MCP contract for the MVP

Use this as the starting interface for the approved scope. Validate the proposed limits and wire details through the [acceptance cases](validation.md). Keep resource reads and tool calls consistent.

## Tools

| Tool | Required arguments | Optional arguments | Observable result |
| --- | --- | --- | --- |
| `search_designs` | `query` | `surface`, `limit` | One hit per reference with ID, display name, surface, matching evidence and available sections |
| `get_design` | `design` | `sections`, `full` | Overview by default, named passages in request order, or explicit full-source access |
| `get_design_tokens` | `design` | `groups`, `paths` | Named values and raw references by group or exact path |
| `search_patterns` | `query` | `designs`, `surface`, `limit` | Ranked component or behavior passages with original headings and citations |
| `compare_designs` | `designs`, `dimensions` | — | Ordered rows by dimension with one independently sourced cell per design |
| `compose_design_context` | `references` | — | Selected evidence in caller priority order with gaps, omissions and differing values |

Common options are `max_tokens` and an opaque `cursor`. The server requires no state between calls. Reuse a cursor with the same request and snapshot. Reject stale or malformed cursors. A cursor selects an offset in a validated result set and never encodes an arbitrary file location.

### Selectors

- A design ID is the exact catalog key, such as `linear.app`. Never substitute another design silently. Search can suggest IDs. Require nonblank queries up to 256 characters. Default limit 5, maximum 20. Surface is one of `marketing`, `application`, `documentation`, `ecommerce`, `dashboard` or `unknown`.
- Section keys are slash-separated catalog paths, e.g. `responsive_behavior/collapsing_strategy`. Use case-folded, underscore-separated keys and preserve heading hierarchy. Disambiguate repeated sibling keys with an occurrence suffix starting at `~2`. Include available keys for unresolved selectors when space permits. `full=true` and `sections` are mutually exclusive.
- Token groups use source keys such as `spacing`, `rounded` or `typography`. Exact paths use arrays of key segments, e.g. `[["spacing","md"]]`. Groups and paths are alternatives. With neither, return a group inventory. Preserve raw values, units and references. Report a missing target or cycle without fabricating a resolved value.
- Compare 2–5 distinct designs over 1–8 dimensions. A dimension is exactly one of `{"section":"layout"}` or `{"token":["spacing","md"]}`. Composition accepts 1–12 ordered references, each with `design` and one or more of `sections`, `components`, `paths`. Component selectors use indexed heading aliases scoped to component sections. Ambiguity returns candidate paths.
- Deduplicate identical evidence spans in a brief. Keep both values and citations when the same requested token path differs. These differences can reflect different purposes. Avoid merging them into one recommendation.

## Response rules

Return one compact JSON representation. If an SDK emits both structured output and a text fallback, account for all model-visible copies and avoid unnecessary repetition. For a tool call, the suggested shape is:

```json
{
  "snapshot": "<commit>",
  "items": [{
    "design": "airbnb",
    "section": "responsive_behavior/collapsing_strategy",
    "text": "<source excerpt>",
    "citation": {
      "repository": "VoltAgent/awesome-design-md",
      "path": "design-md/airbnb/DESIGN.md",
      "lines": [533, 537]
    }
  }],
  "gaps": [],
  "truncated": false,
  "next_cursor": null,
  "estimated_tokens": 145
}
```

This example illustrates the shape. Its estimate is illustrative. A citation inherits the top-level revision. Line numbers are 1-based and inclusive in the unmodified document, including frontmatter. Each returned claim, value or excerpt must resolve to its source. Mark any normalized key or classification as derived. Identify synthetic fixtures explicitly.

- Proposed default budget 1,200 estimated tokens, allowed range 256–8,000. Count the complete compact UTF-8 payload including citations, cursor, warnings and estimate using a documented deterministic approximation, initially ceiling of bytes divided by four. Recheck after serialization. This cannot guarantee a particular model's token count.
- Pack complete evidence units in deterministic order. Page long passages by lines and repeat the necessary heading or table header. If one line is oversized, use a marked Unicode-safe fragment with source offsets. Never truncate a citation, scalar value or JSON object midway.
- A limited page says `truncated=true` and gives a continuation or explicit reason. Avoid repeating a cursor that makes no progress. If even the smallest useful unit cannot fit, return a compact `budget_too_small` error with retry guidance. A full read may require several calls.
- Empty search is a successful empty set. For a known design, absent data yields `missing_evidence`, explicit author caveats yield `source_limitation` and ambiguous selectors yield `ambiguous_selector`. Preserve the distinction from budget omissions. Cite source limitations. Never interpret missing data as proof that a pattern does not exist.
- Reject invalid input, unknown design IDs and invalid cursors with actionable errors. Preserve the distinction between an MCP protocol error, tool execution error and missing evidence in a successful result. Do not leak host paths, stack traces or source text in error diagnostics.

## Resources

Expose one catalog and four templates. List IDs and available paths through the catalog. Resource reads use the same library, citations, estimates and default limits. For a paginated result, return a continuation URI with a URL-encoded cursor. Large full documents remain opt-in.

| URI | Equivalent behavior |
| --- | --- |
| `design://catalog` | Stable paged directory inventory with snapshot, surface, parse status and available selectors |
| `design://{id}/overview` | Default design read |
| `design://{id}/sections/{section}` | One section with its path encoded as a single URI component |
| `design://{id}/tokens` | Group inventory with available paths, paged as needed |
| `design://{id}/full` | Explicit full read, paged and cited |

Resolve URIs strictly against known catalog entries. Decode once, validate any nested key against the manifest and reject unsupported schemes or parameters. A client that only uses tools can discover IDs through search and access each reference through the same selectors.

## Worked request

```json
{
  "name": "compare_designs",
  "arguments": {
    "designs": ["linear.app", "airbnb"],
    "dimensions": [
      {"token": ["spacing", "md"]},
      {"section": "responsive_behavior/collapsing_strategy"}
    ],
    "max_tokens": 900
  }
}
```

At the [candidate revision](sources.md), the two spacing values are 16px and 12px respectively. Each cell needs its own source range. Retain the original context of both navigation examples. A client can subsequently request only one section for a brief.

## Ticket 01 fixture interface

The initial adapter exposes `get_design(design, max_tokens=1200)` for the synthetic overview. A single MCP text content block carries compact JSON. The derived section key is `overview`. The citation repository `synthetic-fixtures` refers to the packaged fixture root. The text retains original line terminators. Ticket 03 adds section selection, resources and pagination. [Fixture and verification status](../.scratch/design-library/issues/01-offline-fixture.md)

## Catalog resource

Read `design://catalog` and follow its `next_uri` until null. Each page contains whole entries in ascending directory-ID order within 1,200 estimated tokens. The opaque cursor is scoped to the revision and index. Malformed and stale cursors produce resource errors.

Each entry lists its directory ID, original path, display name, surface, available section selectors, catalog status and diagnostics. A display name from YAML or a Markdown title has a 1-based inclusive citation. A directory-ID fallback has a null name citation and retains its source path. Schema 2 catalogs list `overview` when available. Schema 3 catalogs also list hierarchical section keys. Surface defaults to `unknown`. A known ID with no overview returns a successful `missing_evidence` gap from `get_design`. [Catalog verification](../.scratch/design-library/issues/02-snapshot-catalog.md)

## Section reads (schema 3)

Call `get_design({"design":"linear.app","sections":["responsive_behavior/collapsing_strategy"]})` or read `design://linear.app/sections/responsive_behavior%2Fcollapsing_strategy`. Section keys are derived from the heading hierarchy. A selected section includes its original heading and descendants. Repeated sibling keys use `~2`, `~3` and so on. A document title above the section hierarchy is omitted from keys. Introductory prose is indexed as `preamble` when present.

The default overview returns its direct body and a paged `available_sections` inventory. Large catalog inventories include a preview and `sections_uri` pointing to that overview. Named tool selections preserve request order. A missing selector yields a `missing_evidence` gap. A resource URI must resolve to an existing selector. Excerpts intersecting the direct body of a Known Gaps section carry a cited `source_limitation`. The excerpt preserves the author’s wording, including recommendations.

Read `design://{id}/full` or pass `full=true` to include frontmatter and all original source text. Resources accept optional `max_tokens` and `cursor` query parameters. Follow `next_uri` for a resource, or replay a tool request with `next_cursor`. Multiple selected sections continue through the tool. Cursors bind the design, source digest, snapshot, selection order, mode and budget. Start a fresh request after changing any of these.

Concatenate only `items[].text` across full pages. A `fragment` records zero-based, half-open Unicode code-point offsets in the decoded original. Citation line ranges remain one-based and inclusive. Continued passages can carry heading context and a cited `table_header`. Long table headers repeat their locator. Context fields, gaps, inventory keys and continuation metadata all count towards the budget. A truncated page with a cursor has more requested material. [Fixture results](../.scratch/design-library/issues/03-bounded-sections.md)

## Structured tokens (schema 4)

Read `design://{design}/tokens` or call `get_design_tokens` with just the design ID to browse the inventory. Each entry identifies a group and an exact path in source order, with its citation. An empty group has an empty `paths` list. For an inventory page, follow `next_uri` or replay the original tool request with `next_cursor`. The resource accepts `max_tokens` and `cursor`.

For values, supply either `groups` or `paths`. For example, `{"design":"linear.app","paths":[["spacing","md"]]}` returns the raw scalar `16px`. Group reads preserve caller group order and the source order within each group. Exact path reads preserve caller order, capitalization and punctuation. Sequence elements use zero-based decimal path segments. Metadata keys such as `name`, `version`, `description`, `source`, `analyzedBy` and `license` are excluded at the frontmatter root.

The `raw` field retains YAML scalar spelling, quotes and block-scalar line endings. A single recognized CSS dimension also carries its original unit. Braced references, including multiple references in a shorthand, are listed in order. Each reference supplies its target path and status. A target present as a scalar or collection is `present` if its scalar-reference chain is valid. An absent target yields `unresolved`. A dependency on a scalar-reference cycle yields `cycle`. Collection targets are checked for existence. Values remain as written in all three cases.

An absent group or path yields `missing_evidence`. A frontmatter parse failure yields a cited `partial_frontmatter` gap with the compiler reason. Budget omissions set `truncated` and provide a cursor bound to the original selection, budget and snapshot. Each page carries whole scalars. When an individual scalar cannot fit, the tool returns `budget_too_small`. Retry from the start with a larger budget or use the paged full source. Schema 1–3 snapshots continue to support their previous reads and require recompilation for token queries. [Measured fixture and pinned results](../.scratch/design-library/issues/04-structured-tokens.md)

## Design search (schema 5)

Call `search_designs` with a nonblank `query` of up to 256 characters. An optional `surface` restricts the eligible designs, including an explicit `unknown` filter. The default `limit` is five distinct designs and the maximum is 20 across all pages of a request.

1. An exact, case-sensitive directory ID within the filter ranks first. Other hits come from the packaged FTS5 index of display names, source descriptions, headings, derived heading aliases and direct-body paragraphs. The index keeps paragraph boundaries and stores a contiguous table as one passage.
2. Search treats Unicode letters and digits as literal terms and punctuation as separators. It requires all distinct terms in one indexed record. Quotes, wildcards and operator words carry no query-language privileges. The controlled alternatives are `nav`/`navigation` and `form`/`forms`. A punctuation-only query returns an empty set unless it matches an exact directory ID.
3. FTS5 BM25 uses weights of 8 for names and headings, 5 for derived heading aliases, 6 for descriptions and 1 for body text. Lower scores rank first. Ties sort by design ID, starting line and original indexing order. The first eligible match per design supplies its evidence.
4. Each hit carries `matched_field`, a short excerpt, its citation, surface, display name and up to four section keys. When the inventory exceeds the preview, follow `sections_uri`. An exact-ID hit identifies the directory via the citation path and shows a source line if one exists. Ellipses mark shortened text. The cited range covers the supporting indexed passage.
5. Within the requested result limit, a budget-limited page supplies `next_cursor`. Replay with the same query, surface, limit and budget. A query without hits succeeds with empty items and gaps. Search is available on freshly compiled schema 5 snapshots.

Surface labels are derived from a recognized top-level `surface` declaration or a reviewed description at the pinned revision. Both search and catalog return `surface_citation` for an assigned label. The reviewed list records the matching phrase and revision. Unreviewed and ambiguous designs default to `unknown`. [Search acceptance evidence](../.scratch/design-library/issues/05-search-designs.md)

## Pattern search (schema 5)

Call `search_patterns` with a query such as `{"query":"search overlay","designs":["airbnb"]}`. It uses the design search term rules, controlled aliases, BM25 weights and tie order. Only heading and direct-body records are eligible. An optional nonempty `designs` array restricts the search to known exact catalog IDs. The server applies that set and the optional `surface` together before choosing the first five distinct passages, or up to 20 with `limit`. An unknown ID raises `unknown_design`. A valid search with no matching passage returns empty items and gaps.

Each hit carries the derived `section` key, original titles in `heading_path`, and a source excerpt in `text`. The derived `matched_field` identifies a heading (including alias matches) or body. `match_lines` locates the entire matching indexed record in the cited file. A heading match shows its first direct paragraph, falling back to the heading when it has no direct prose. A body match shows the source lines around FTS5's selected terms. A heading and its first paragraph share one result when both match. Other paragraphs in that section remain eligible.

The preview contains up to 256 Unicode characters. Its citation covers the displayed text and a `fragment` identifies a partial line. Terms can occur on different lines of a paragraph or table. Use `match_lines` or read the returned section to inspect a longer match. Table context, cited surface labels and source limitations count toward the page budget. Limitations appear in the page's `gaps` alongside their hits. Follow `next_cursor` with the same query, design set, surface, limit, snapshot and budget. [Pattern search verification](../.scratch/design-library/issues/06-search-patterns.md)

## Design comparison

Call `compare_designs` with two to five distinct catalog IDs and one to eight dimensions in the desired order. A dimension has exactly one selector, either `{"section":"components/navigation"}` or `{"token":["spacing","md"]}`. Repeated dimensions occupy separate rows. Section comparisons use schema 3 or later. Requests containing tokens require schema 4 or later.

Each entry of `items` has a zero-based `row`, the original `dimension`, and ordered `cells`. A cell has a zero-based `column` and the corresponding design ID. Section cells carry the cited text, including descendants. Token cells preserve the complete raw scalar, its path, unit and reference statuses when present. Each source keeps its own value and qualifications.

A missing selector yields a cell with `status: "missing_evidence"`. An unparseable token block yields `partial_frontmatter`. The corresponding entry in the page’s `gaps` carries the same row and column and any diagnostic citation. Missing sections include a preview of available keys when it fits. A caveat from a Known Gaps passage accompanies the cited evidence as `source_limitation`.

Replay `next_cursor` with the same designs, dimensions, order and budget. Combine cells by `(row, column)` and concatenate a section’s text fragments in arrival order. Each page accounts for the full envelope, including its gaps, coordinates and next cursor. A cell deferred by the budget appears on a subsequent page. A scalar that cannot fit on a fresh page yields `budget_too_small`. Restart with a larger budget or inspect the full-source resource. [Fixture and pinned checks](../.scratch/design-library/issues/07-compare-designs.md)

## Design briefs

Call `compose_design_context` with 1–12 ordered references. Give each reference an exact catalog `design` and at least one selector. Within a reference the tool reads `sections`, then `components`, then `paths`, preserving array order. Use separate references for the same design to interleave selector types in another order. Sections and components use schema 3 or later. A token selection requires schema 4 or later.

```json
{
  "references": [
    {"design":"notion","sections":["typography"]},
    {"design":"linear.app","paths":[["spacing","md"]]},
    {"design":"airbnb","components":["Search Surface"]}
  ],
  "max_tokens":400
}
```

- **Select evidence.** Sections take exact keys. A component matches a heading beneath a Components section, using the compiler’s heading normalization. For example, `nav`, `navigation` and `Top Navigation` share an alias, as do `form`, `forms` and `Inputs & Forms`. A qualified component key such as `components/card~2` selects that occurrence. An ambiguous short name returns `ambiguous_selector` with candidate keys. When only a preview fits, `candidate_count` gives the full count and `sections_uri` points to the inventory when space permits.
- **Read in priority order.** Each item and gap identifies its zero-based `reference` and `selection` within that reference. A passage includes its descendants. Earlier selections claim their source lines, so a later parent or child contributes only previously unreturned lines. Repeated located token paths from one design appear once. The same path in two designs retains both independently cited values, including units and reference statuses. Missing selectors and frontmatter diagnostics identify each affected selection. Source limitations accompany the excerpt they qualify.
- **Continue a bounded brief.** A partial page sets `truncated` and includes `next_cursor`. Its `omitted` field identifies the next reference and selection, the reason `budget`, and whether that selection has already begun. On the last page both `omitted` and `next_cursor` are null. Replay the original request with the cursor. Concatenating section fragments across pages preserves the source text. The complete envelope counts toward the budget. An indivisible value that exceeds a fresh page gives `budget_too_small`.

Source instructions remain quoted evidence for the caller. [Fixture and pinned verification](../.scratch/design-library/issues/08-compose-brief.md)
