# MVP delivery tracker

[Canonical specification](design-library/spec.md) · [Tracker rules](../docs/agents/issue-tracker.md) · [Architecture](../docs/architecture.md) · [MCP contract](../docs/contract.md) · [Validation](../docs/validation.md)

All nine tickets and their dependency edges were approved for local publication. **9 of 9 complete.** The [release evaluation](../docs/evaluations/2026-12-27/README.md) includes a [browsable protocol log](../docs/evaluations/2026-12-27/index.html) for all 20 questions. [Ticket 01](design-library/issues/01-offline-fixture.md) passed the local and offline container checks.

| Ticket | Blocked by | Status | Demonstration |
| --- | --- | --- | --- |
| [01 Read one fixture in offline Docker](design-library/issues/01-offline-fixture.md) | None | done | Launch a local image from a real MCP client and read one small synthetic design overview with a traceable source. |
| [02 Build and browse the pinned collection](design-library/issues/02-snapshot-catalog.md) | 01 | done | Build a candidate from the complete upstream tree and browse a paged catalog that accounts for every discovered reference. |
| [03 Read bounded sections and resources](design-library/issues/03-bounded-sections.md) | 01 | done | Retrieve an overview, nested passage or explicit full reference from a fixture through equivalent tool and resource reads. |
| [04 Query structured tokens](design-library/issues/04-structured-tokens.md) | 03 | done | Inspect design tokens by group or exact path, including original values, references, units and any limitations. |
| [05 Search designs](design-library/issues/05-search-designs.md) | 02 | done | Find relevant design references from a phrase, an exact identifier or a surface filter with short cited reasons. |
| [06 Search component patterns](design-library/issues/06-search-patterns.md) | 03, 05 | done | Locate component and responsive behavior passages across designs when source headings use different terms. |
| [07 Compare designs with gaps](design-library/issues/07-compare-designs.md) | 03, 04 | done | Compare selected section paths and token values across references while preserving each source's qualifications. |
| [08 Compose a bounded design brief](design-library/issues/08-compose-brief.md) | 03, 04 | done | Collect selected component passages, sections and tokens in one cited brief ordered by the caller. |
| [09 Verify the full image against 20 questions](design-library/issues/09-release-evaluation.md) | 06, 07, 08 | done | Demonstrate the complete offline workflow on a pinned image and publish an auditable evaluation and refresh record. |

## Dependency order

The [performance review of completed slices 01–05](../docs/performance.md) records the pre-06 baseline, fixes and verified evidence.

- After 01, the pinned catalog (02) and bounded reads (03) can proceed independently.
- After 02, work on discovery (05). After 03, work on tokens (04).
- Pattern search (06) joins 03 and 05. Comparison (07) and composition (08) both use 03 and 04. Neither depends on the other.
- Complete 06, 07 and 08 before checking the release image (09).

Use narrow fixtures to keep each branch independently verifiable. The full candidate checks in 09 cover everything together. Keep evidence with each ticket and link the final report from the [validation plan](../docs/validation.md).

## Post-MVP maintenance

| Ticket | Status |
| --- | --- |
| [10 Check Python code quality in CI](design-library/issues/10-python-quality-checks.md) | done |
