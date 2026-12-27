# Local issue tracker

[The tracker](../../.scratch/README.md) is the source of delivery status. Keep one canonical spec at `.scratch/<feature>/spec.md` and one Markdown file per ticket at `.scratch/<feature>/issues/NN-title.md`. Preserve IDs. Use relative links to the spec, blockers and applicable contracts.

Review new ticket splits and blocking edges before publication. Publication is local. Keep proposals in draft until approved.

| Status | Meaning |
| --- | --- |
| draft | Awaiting agreement |
| blocked | Approved with an open dependency or decision |
| ready-for-agent | Approved with all prerequisites verified |
| in-progress | Implementation underway |
| done | Criteria satisfied with recorded evidence |

Before starting, read all comments and verify dependencies against the actual ticket files. Record the start in both the ticket and index. Work on one eligible slice at a time. Keep unverified criteria unchecked.

Append dated comments with commands, fixture or snapshot ID, environment, observed outcomes and limitations. Link durable reports. When finishing, update criteria, status, tracker count and newly unblocked tickets together. A failed check leaves the affected criterion open. A passing fixture cannot substitute for a required full-image check.

Record accepted architectural decisions in an **Accepted decision** section of the owning issue, including the rationale and consequences. Link that section directly from the architecture or contract.
