# Local design library MVP

**Status** — Approved direction and implementation plan. Offline fixture, pinned catalog, bounded section reads, structured token retrieval, design search, pattern search, design comparison and bounded brief composition verified. All 20 release questions passed on the packaged arm64 image. [Recorded flows](../../docs/evaluations/2026-12-27/index.html) See the [delivery tracker](../README.md).

## Problem Statement

An agent researching a small design decision can consume entire site analyses, overlook the relevant passage or mistake a marketing example for application behavior. A developer needs repeatable offline access to supporting evidence across sites and control over how much reaches the agent.

## Solution

Package the public DESIGN.md collection as a versioned local MCP server. Let the caller discover references, inspect a passage or token, compare documented choices and assemble a bounded, cited design brief. Keep the consuming project's own standards in charge.

## User Stories

1. As a developer, I want a client to launch a single local container so that I can work offline.
2. As a maintainer, I want a pinned collection inventory so that I can account for every source document.
3. As a researcher, I want to see parsing limitations so that I know which questions a source can support.
4. As an agent, I want a short overview and section inventory so that I can select relevant material.
5. As an agent, I want a nested section or full document on demand so that I can verify exact wording.
6. As an agent, I want a response budget and continuation so that long references remain manageable.
7. As a developer, I want original token names, units and references so that I can inspect values accurately.
8. As a designer, I want to find references by description and surface so that I can discover candidates without knowing brand names.
9. As an agent, I want to find navigational or responsive patterns under variant headings so that I can compare related examples.
10. As a researcher, I want cited side-by-side evidence and explicit gaps so that I can tell which conclusions are supported.
11. As an agent, I want to combine selected sections, components and tokens so that a brief reflects my task.
12. As a designer, I want differing values preserved so that I can decide which fit my project.
13. As a reviewer, I want every passage traceable to a revision and line range so that I can audit decisions.
14. As a maintainer, I want a repeatable benchmark and refresh procedure so that changes to coverage and retrieval cost are visible.
15. As a developer, I want the server to treat source material as inert data so that a reference cannot issue instructions or access my workspace.

## Implementation Decisions

- Use one snapshot per image, SQLite FTS5, Python and the official MCP SDK over stdio. Build before distribution. Keep serving read-only and offline.
- Support the six tools and five resource forms in the [public contract](../../docs/contract.md). Use a shared query implementation and a consistent citation, gap and budget policy.
- Retain immutable originals and upstream notices. Index Markdown hierarchies and safe YAML with source locations. Preserve unknowns, duplicate headings and diagnostics.
- Keep design interpretation with the calling agent. The [architecture](../../docs/architecture.md) describes modules that implement the decisions recorded in the [issue tracker](../README.md).

## Testing Decisions

Use a real MCP client connected through stdio as the primary test seam, plus a snapshot build check for inventory, diagnostics and source integrity. Verify visible outcomes, source ranges and failure modes. Use small synthetic documents for controlled edge cases and the pinned collection for relevance and release checks. This is a new project with no prior test suite. The [validation plan](../../docs/validation.md) defines evidence.

## Out of Scope

Hosted access, live retrieval, scraping, embeddings, LLM inference in the server, generated recommendations, write tools, UI, screenshots, exports, private collections, prompts and automatic refresh are deferred.

## Further Notes

The [source record](../../docs/sources.md) distinguishes sampled files from the full inventory. The [tracker](../README.md) is authoritative for delivery progress. Changes to an upstream document cannot change the behavior of an existing image.
