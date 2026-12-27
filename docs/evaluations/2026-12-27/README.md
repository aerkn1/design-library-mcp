# Release 09 evaluation

**20 of 20 questions met their acceptance criteria** on the local Linux arm64 release image on 2026-12-27. The offline fixture suite passed all 24 tests. Q12 exposed a search relevance miss that matters when choosing a reference.

The [question index](#question-index) links each record as GitHub-readable JSON. To expand requests, responses and source citations in a browser, open [the offline viewer](index.html) from a local checkout. For a short first example, open [Q16](index.html#Q16) to see the exact tool arguments for comparing medium spacing, its two returned values and the source line behind each. [Q20](index.html#Q20) shows a comparison that required a continuation.

## How to read the recording

The question text is the evaluation prompt. A scripted client using the official MCP Python SDK translated each case into its predefined call, then followed every continuation. The recording covers initialization, discovery, retrieval and shutdown. It measures the MCP interaction. An LLM was not part of this run.

Each question has its expected and observed outcome, every request in order, the decoded response, the complete JSON-RPC envelope and the sources cited on each page. Match the RPC ID to the [chronological transcript](questions/session.jsonl) for the actual wire exchange. The [exit record](questions/session.exit.json) shows the exact command and successful shutdown. [Server stderr](questions/session.stderr.txt) was empty.

A resource read identifies its exact `design://` URI. A tool call identifies the tool and its arguments. Either can cite packaged source files. For example, Q16 called only `compare_designs` and cited two files. Q09 returned an explicit missing-token gap with no citation. Source links identify the upstream revision, path and inclusive lines behind each response. Physical file reads were not instrumented. Browsing the recorded responses works offline. Opening a GitHub source link requires connectivity, or the same lines can be inspected locally under the compiled snapshot.

## Question index

Each question number opens its complete JSON record. The source column lists designs with returned citations. See individual steps for exact paths, lines and cursor values. The last column compares returned UTF-8 content with the distinct full originals for targeted questions. Collection-wide searches and inventory have no comparable baseline.

| Record | Question | Tool or resource | Cited designs | Pages | Content bytes | Reduction |
| --- | --- | --- | --- | ---: | ---: | ---: |
| [Q01](questions/Q01.json) | Can I browse the full inventory page by page? | `design://catalog` | 131 cited designs | 39 | 164,037 | — |
| [Q02](questions/Q02.json) | Which key locates Stripe despite its frontmatter name? | `search_designs` | stripe | 1 | 645 | — |
| [Q03](questions/Q03.json) | How does Linear collapse navigation? | `design://linear.app/sections/responsive_behavior%2Fcollapsing_strategy` | linear.app | 1 | 701 | 97.12% |
| [Q04](questions/Q04.json) | How does Airbnb document its mobile breakpoint? | `get_design` | airbnb | 1 | 2,045 | 93.3% |
| [Q05](questions/Q05.json) | What is unknown about Notion motion timings? | `get_design` | notion | 1 | 857 | 97.56% |
| [Q06](questions/Q06.json) | Can I reconstruct Linear's document by following full-resource pages? | `design://linear.app/full` | linear.app | 6 | 28,268 | -16.07% |
| [Q07](questions/Q07.json) | What is Linear's medium spacing? | `get_design_tokens` | linear.app | 1 | 337 | 98.62% |
| [Q08](questions/Q08.json) | Which Airbnb medium corner radius is documented? | `get_design_tokens` | airbnb | 1 | 329 | 98.92% |
| [Q09](questions/Q09.json) | What happens if a requested token path is absent? | `get_design_tokens` | None | 1 | 240 | 99.01% |
| [Q10](questions/Q10.json) | Which reference matches the exact ID linear.app? | `search_designs` | linear.app, raycast | 1 | 1,335 | — |
| [Q11](questions/Q11.json) | Which design mentions a navy hero and sticky notes? | `search_designs` | figma, notion, storybook, together.ai | 1 | 2,975 | — |
| [Q12](questions/Q12.json) | Which marketing references describe a near-black canvas? | `search_designs` | cursor, ferrari, hashicorp, linear.app, vite | 1 | 4,020 | — |
| [Q13](questions/Q13.json) | Where do Airbnb and Linear describe navigation? | `search_patterns` | airbnb, linear.app | 1 | 3,098 | 94.35% |
| [Q14](questions/Q14.json) | How does Airbnb search change on mobile? | `search_patterns` | airbnb | 1 | 566 | 98.15% |
| [Q15](questions/Q15.json) | Which form passages occur in Notion and Airbnb? | `search_patterns` | airbnb, notion | 1 | 2,318 | 96.47% |
| [Q16](questions/Q16.json) | How does medium spacing differ between Linear and Airbnb? | `compare_designs` | airbnb, linear.app | 1 | 582 | 98.94% |
| [Q17](questions/Q17.json) | Do Linear and Stripe both include a Known Gaps section? | `compare_designs` | linear.app | 1 | 1,559 | 96.82% |
| [Q18](questions/Q18.json) | Can I combine Notion typography, Linear spacing and Airbnb's search surface? | `compose_design_context` | airbnb, linear.app, notion | 3 | 4,013 | 95.54% |
| [Q19](questions/Q19.json) | Can I repeat the same passage and mix two medium spacing values? | `compose_design_context` | airbnb, linear.app | 1 | 1,379 | 97.49% |
| [Q20](questions/Q20.json) | How much text reaches an agent comparing responsive behavior across Linear, Notion and Airbnb? | `compare_designs` | airbnb, linear.app, notion | 2 | 5,315 | 94.1% |

## Results worth inspecting

- **Search precision, Q12.** Linear ranked fourth for “near-black canvas” among marketing references. Cursor ranked fifth. Its source describes near-black **ink** on a warm-cream **canvas**. The query met the expected Linear and surface-filter checks, but that fifth result is a false positive for the requested canvas color. [Inspect the ranked results and source excerpts](index.html#Q12)
- **Exact values and gaps, Q16–Q17.** Linear's medium spacing is 16px at line 125. Airbnb's is 12px at line 155. Linear also has a Known Gaps section at lines 542–548. Stripe lacks that heading, so the comparison records a missing section. [Spacing](index.html#Q16) · [Known Gaps](index.html#Q17)
- **Responsive comparison, Q20.** Two pages reconstructed the complete responsive sections for Linear (502–531), Notion (776–805) and Airbnb (518–538). Linear's 768px navigation change, Notion's 1024px breakpoint and Airbnb's 744px breakpoint and mobile search overlay can all be checked in the returned sections. The client received 5,315 content bytes, including citations and continuation metadata, against 90,047 bytes for the three originals. That is a 94.10% reduction. The complete reply envelopes occupied 5,752 bytes. [Inspect both calls](index.html#Q20)
- **Full reads, Q06.** Reconstructing the entire Linear document returned all 24,354 original bytes. With pagination metadata and citations, the six pages contained 28,268 bytes, 16.07% more than the original. Q01 inventory took 39 pages for 134 entries. [Full read](index.html#Q06) · [Catalog](index.html#Q01)

The 66 question replies contained 224,619 UTF-8 content bytes and 252,850 wire bytes including JSON-RPC envelopes and line endings. Fresh process startup through initialization took 1,126.69 ms. Each question record gives cumulative request round-trip time and a per-page breakdown. Estimated tokens use the contract's rounded-up bytes/4 per page. These are single sequential observations including recording overhead, with uncontrolled OS caches. Concurrency, tail latency, model tokenization and answer quality remain unmeasured. [Machine-readable measurements](questions/summary.json)

## Release evidence

| Check | Observed result |
| --- | --- |
| Source and index | All 134 Git originals and the MIT license matched the packaged bytes. The index passed SQLite integrity checking and contains 32,850 scalar tokens and 12,929 search records. A repeat build matched the prior candidate snapshot byte for byte. [Manifest](manifest.json) · [Hash and dependency verification](provenance.json) · [License](LICENSE) |
| Partial entries | 121 complete, 13 partial, zero rejected. Ten sources lack an Overview heading and three have malformed YAML. For each partial, the client checked the diagnostic and retrieved usable cited text. Each original was retained. [Compiler report](build-report.json) · [Individual dispositions](lifecycle/review.json) · [Actual calls](lifecycle/partials.jsonl) |
| Offline environment | The Python MCP SDK 1.26.0 launched the release through Docker stdio with networking disabled, a read-only filesystem, UID/GID 65532 and no mounts. The runtime was Linux aarch64, Python 3.13.13 and SQLite 3.40.1. Evaluation covered this local arm64 image and SDK. Other architectures and MCP clients remain untested. [Client configuration](client.json) · [Runtime versions](runtime.json) |
| Tools and resources | The client discovered six tools and five resource forms. Q01, Q03 and Q06 read catalog, section and full-document resources. Supplementary reads checked the remaining overview and tokens forms against their tools, across one and nine pages respectively. All page contents matched. [Question session](questions/session.jsonl) · [Parity checks](resource-forms/checks.json) · [Parity transcript](resource-forms/resources.jsonl) |
| Synthetic fixtures | All 24 tests passed offline in an evaluation image derived from the release. The harness added the compiler, test fixtures and a writable temporary filesystem for building synthetic snapshots. On the macOS development host, 23 passed and the case-collision test skipped on the case-insensitive filesystem. The Linux run exercised that case. [Full Docker test log](fixture-suite.txt) |
| Update and rollback | The client launched the parent, then the candidate, then the original parent image. The candidate rejected the parent cursor. After rollback the same cursor reproduced the exact original continuation. The upstream change affected an SVG outside the collection. All original hashes and the license stayed identical. Ten surface labels changed from unknown because their reviewed evidence applies to the candidate revision. [Revision comparison](lifecycle/review.json) · [Before](lifecycle/before.jsonl) · [Candidate](lifecycle/candidate.jsonl) · [Rollback](lifecycle/rollback.jsonl) |

The verified local image ID is `sha256:aec930f16b8ef03417f43f6543a7f4429d4d8357a9ddcdcf1375a0b68763a437`. The source revision is `990a5dcc995de6690a4af28ad65c2cad0b2eb475`. The evaluation did not publish an image to a registry. [Build and replay the evaluation](reproduce.md)
