# 09 Verify the full image against 20 questions

**Parent** — [Local design library MVP](../spec.md) · Stories 1–15

**Status** — done · Verified 2026-12-27

**Blocked by** — [06 Search component patterns](06-search-patterns.md), [07 Compare designs with gaps](07-compare-designs.md), [08 Compose a bounded design brief](08-compose-brief.md)

## What to build

Demonstrate the complete offline workflow on a pinned image and publish an auditable evaluation and refresh record.

## Acceptance criteria

- [x] Build the full image from the recorded source and locked dependencies. Reconcile its manifest, license and review all partial documents. Block promotion on unexplained losses.
- [x] Use a real client to discover six tools and all five resource forms, then run the complete fixture suite and all 20 candidate questions through the packaged interface.
- [x] Record expected and actual evidence, citation accuracy, returned sizes versus whole-document baselines, latency, limits, omissions and any failures. Recheck the representative comparisons manually.
- [x] Exercise a clean offline launch, shutdown, update and rollback. Publish reproducible setup, client configuration, versions, image digest and the report. State any untested platform or client explicitly.

## Development references

Read the [architecture](../../../docs/architecture.md), [public contract](../../../docs/contract.md) and [validation plan](../../../docs/validation.md) for F1–F6, Q01–Q20. Use the [candidate source record](../../../docs/sources.md) for the pinned run.

## Comments

2026-12-27 — Ticket 08 completed the final dependency. The full release evaluation is ready to begin.

Release evaluation started. Record every Q01–Q20 protocol exchange and its resources, including continuation pages.

2026-12-27 — Verified the pinned arm64 image with the MCP Python SDK 1.26.0. All 20 questions passed through one offline stdio session. Its 66 question calls have exact requests, full responses, source ranges, pagination and measured costs. Q12 returned one lexical false positive. The [question log](../../../docs/evaluations/2026-12-27/index.html) keeps the result visible.

The repeat build matched the prior candidate. All 134 originals and the MIT license reconciled to Git. Each of the 13 partial entries returned its diagnostic and usable cited text. All 24 Linux fixture tests passed, including case collisions, missing license and damaged SQLite. The overview and token resources matched their tool equivalents on all pages. Three offline launches verified update, cursor rejection and exact rollback recovery.

[Release decision, platform limits and evidence](../../../docs/evaluations/2026-12-27/README.md) · [Commands and versions](../../../docs/evaluations/2026-12-27/reproduce.md) · [Client configuration](../../../docs/evaluations/2026-12-27/client.json) · [Raw session](../../../docs/evaluations/2026-12-27/questions/session.jsonl)
