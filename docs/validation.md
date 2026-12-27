# Validation plan

**Status** — Tickets 01–08 have recorded fixture and pinned evidence for the catalog, section reads, tokens, search, comparison and brief composition. Ticket 09 verified all 20 questions on the pinned offline arm64 image and all 24 synthetic fixture tests in its evaluation derivative. [Release report](evaluations/2026-12-27/README.md) · [All requests, responses and citations](evaluations/2026-12-27/index.html) · [Raw session](evaluations/2026-12-27/questions/session.jsonl)

## Test seams

A real MCP client launches the process and calls discovery, tools and resources over stdio. Assertions inspect the behavior a developer would observe. The second seam is the build command, which receives a local tree and revision and returns a manifest, diagnostic report and exit status. Cross-check returned evidence against the independent source files. Keep fixture and full-corpus reports separate.

## Controlled checks

| ID | Exercise | Required outcome |
| --- | --- | --- |
| F1 | Launch a fixture in Docker without networking, host mounts, credentials or writable root | Initialize, discover, read and exit cleanly as an unprivileged user. Stdout is protocol-only. |
| F2 | Retrieve a known line range. Try unknown IDs, escaped paths, hostile text, unsupported URI schemes and a damaged database | Source remains inert. Citations match original bytes and line numbers. Unsafe lookups fail cleanly. Incompatible artifacts prevent startup. |
| F3 | Rebuild a tiny tree with malformed frontmatter, duplicate keys, unsafe YAML tags, token cycles, a missing license, symlink and colliding IDs | Report every file and reason. Unsafe or missing inputs block promotion. Unaffected prose remains available in a diagnostic build where feasible. |
| F4 | Exercise nested and repeated headings, fenced code, long tables, Unicode, oversized scalar values and paginated reads | Preserve source ranges, order and complete values. Verify the serialized size estimate independently. Each cursor advances or an explicit error explains the limit. |
| F5 | Repeat a query with ties, aliases, no hits, literal punctuation, exact ID, surface filter and a stale cursor | Stable order, filter before limit, cited matches, no unintended query operators. Reject incompatible cursors. |
| F6 | Compare and compose partially overlapping references at several budgets | Show differing values, true source caveats, absent selectors and size omissions separately. Do not duplicate an identical span or invent a conclusion. |

Each ticket applies the parts of an F case relevant to its delivered behavior. Ticket 09 repeats the complete suite after all features exist.

## Twenty questions for the candidate image

Use the [recorded revision](sources.md). These are expected outcomes derived from inspected samples or proposed contract behavior. They are not measured results. Save concrete requests with the evaluation so subsequent builds can replay them.

| ID | Question | Evidence to inspect |
| --- | --- | --- |
| Q01 | Can I browse the full inventory page by page? | Unique IDs reconcile to the supported manifest entries. Partial records have reasons. |
| Q02 | Which key locates Stripe despite its frontmatter name? | The exact directory key is `stripe`. Preserve the displayed name separately. |
| Q03 | How does Linear collapse navigation? | The collapsing strategy says below 768px. Return the nested section with its source. |
| Q04 | How does Airbnb document its mobile breakpoint? | The responsive table covers widths below 744px without requiring a Breakpoints subheading. |
| Q05 | What is unknown about Notion motion timings? | The source distinguishes the missing observation from a suggested duration. |
| Q06 | Can I reconstruct Linear's document by following full-resource pages? | Ordered source spans reconstruct the decoded original including frontmatter. |
| Q07 | What is Linear's medium spacing? | `spacing.md` is 16px. Verify the YAML locator. |
| Q08 | Which Airbnb medium corner radius is documented? | `rounded.md` is 14px. Keep the unit. |
| Q09 | What happens if a requested token path is absent? | Query a confirmed absent key and return a gap without substituting a neighboring value. |
| Q10 | Which reference matches the exact ID linear.app? | Linear first, with no duplicate hit for the same ID. |
| Q11 | Which design mentions a navy hero and sticky notes? | Search `navy sticky`. Inspect Notion's description among the first five results. |
| Q12 | Which marketing references describe a near-black canvas? | Search `near-black canvas` with marketing filter. Look for Linear and reject ungrounded surface assignments. |
| Q13 | Where do Airbnb and Linear describe navigation? | Restrict the search to both IDs. Retrieve Top Navigation and Navigation with distinct source paths. |
| Q14 | How does Airbnb search change on mobile? | Query `search overlay` within Airbnb. Show the mobile transition in the responsive evidence. |
| Q15 | Which form passages occur in Notion and Airbnb? | Search `forms` across both. Match Inputs & Forms and Forms while preserving the headings. |
| Q16 | How does medium spacing differ between Linear and Airbnb? | Two attributed cells with 16px and 12px. No averaging. |
| Q17 | Do Linear and Stripe both include a Known Gaps section? | Linear has the section. Stripe lacks the heading. Do not infer complete coverage from that absence. |
| Q18 | Can I combine Notion typography, Linear spacing and Airbnb's search surface? | Supply those selectors in order. Verify independent citations and explicit omissions under the requested budget. |
| Q19 | Can I repeat the same passage and mix two medium spacing values? | Return one identical passage and retain both distinct cited values. |
| Q20 | How much text reaches an agent comparing responsive behavior across Linear, Notion and Airbnb? | Compare the complete response including all pages and metadata with the three full originals. Verify support for each reported finding. |

## Evidence and decision

For every case record the immutable source revision, image digest, architecture, dependency versions, client, exact request, expected evidence, observed result, cited ranges, returned bytes, estimated tokens, elapsed time and any omissions. Separate cold startup from query latency. Include subsequent pages and any repeated output visible to the client. Count whole-document baselines once per distinct reference for targeted tasks. Mark discovery baselines inapplicable if no fair comparison is available.

Compute the reduction as `1 - returned_bytes / baseline_bytes` on the same encoding. A short response that omits requested evidence fails the relevance check. Inspect ranking misses separately from source gaps. Do not extrapolate these tests into claims about model quality or every client.

Before declaring the MVP verified, give every case a recorded outcome, resolve any failed required behavior and rerun affected cases. Report unresolved checks as blocked. Include the offline command, tested host architecture, source reconciliation, manual citation spot checks and rollback outcome. No timing target or token-saving percentage has been promised.

## Fixture execution

[Ticket 01](../.scratch/design-library/issues/01-offline-fixture.md) records the local compiler, SDK session and offline arm64 container results. The [fixture run commands](../CONTRIBUTING.md#run-the-fixture) exercise the SDK session on the host or against the image. F1 passed on the recorded fixture image.

[Ticket 02](../.scratch/design-library/issues/02-snapshot-catalog.md) records the F2/F3 catalog checks, repeat-build comparison and Q01/Q02 results for the pinned candidate.

[Ticket 03](../.scratch/design-library/issues/03-bounded-sections.md) records tool and resource parity, exact full-source reconstruction, cursor rejection and pinned host spot checks for Q03–Q06.

[Ticket 04](../.scratch/design-library/issues/04-structured-tokens.md) records the token fixture, offline container acceptance, partial YAML diagnostics and pinned host spot checks for Q07–Q09.

[Ticket 05](../.scratch/design-library/issues/05-search-designs.md) records F5 discovery checks and Q10–Q12 results for the pinned host and offline image.

The [cross-slice performance review](performance.md) records compiler measurements, host stdio timings, historical catalog compatibility and offline Docker evidence for tickets 01–05.

[Ticket 06](../.scratch/design-library/issues/06-search-patterns.md) records pattern alias, table, filter, continuation and Q13–Q15 checks. [Replay the pinned queries](../tests/check_pinned_patterns.py) on the host or the offline image.

[Ticket 07](../.scratch/design-library/issues/07-compare-designs.md) records F4/F6 matrix order, gap and fragment checks, plus the Q16/Q17 pinned source comparisons. [Pinned comparison client](../tests/check_pinned_compare.py)

[Ticket 08](../.scratch/design-library/issues/08-compose-brief.md) records brief order, alias ambiguity, overlapping selectors, budget omissions and offline Q18/Q19 results. [Pinned brief client](../tests/check_pinned_brief.py)
