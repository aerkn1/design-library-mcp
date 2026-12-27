# Design library

The library lets an agent find and compare documented design choices while preserving their origin and limits.

## Language

**Snapshot** — The collection at one immutable upstream revision.
A **synthetic snapshot** uses local test documents and an explicitly labeled fixture revision.
_Avoid_ latest collection.

**Design reference** — A documented analysis of a website in a **snapshot**. Its identity follows the source directory even when the displayed name differs.
_Avoid_ official brand specification.

**Surface** — The part of a product observed in a **design reference**, such as a marketing site or an application dashboard. An assigned surface carries a citation. Its value is unknown when the source scope is unclear or unreviewed.
_Avoid_ assuming that a brand identifies a surface.

**Section** — A named passage in a **design reference** that can contain narrower sections.
Its **section key** is a derived path through the heading hierarchy. Repeated sibling headings retain distinct keys.
_Avoid_ arbitrary chunk.

**Design token** — A named design value or a reference to another value, including any unit or theme recorded by the source.
An **exact token path** lists original key segments from group to value. A dot inside a key remains part of that segment.
_Avoid_ inferred default.

**Pattern** — A recurring way to solve a design problem, evidenced by passages about a component or behavior.
A **pattern search hit** identifies a matching source passage. Its **heading path** lists the original heading titles from parent to child. Multiple passages from one design can provide separate evidence.
_Avoid_ treating every keyword match as a verified pattern.

**Citation** — A locator for the passage supporting a result in a specific **snapshot**.
_Avoid_ link to a moving branch.

**Gap** — A limitation stated by a source or a requested detail for which the library has insufficient evidence. Preserve which kind applies.
_Avoid_ treating missing evidence as proof of absence.

**Context budget** — The requested upper limit on the estimated size of the material returned to the agent.
_Avoid_ guaranteed model token count.

**Comparison dimension** — An exact section key or token path selected for one comparison row. Each column represents a caller-selected design. A cell carries the source evidence or a gap for that row and column.

**Design brief** — A selection of cited material assembled in caller priority order for the caller to interpret. A **context budget** applies to each page. Earlier selections claim overlapping source passages.
_Avoid_ approved project design.

**Catalog** — The ordered inventory of design references in a snapshot. A partial entry identifies which source details the compiler could not index and retains the available evidence.
