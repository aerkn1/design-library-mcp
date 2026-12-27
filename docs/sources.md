# Source record

The initial candidate is [VoltAgent/awesome-design-md at 990a5dcc995d](https://github.com/VoltAgent/awesome-design-md/tree/990a5dcc995de6690a4af28ad65c2cad0b2eb475). Use the full revision `990a5dcc995de6690a4af28ad65c2cad0b2eb475` for repeatable checks. The repository's [MIT license](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/LICENSE) accompanies the packaged collection. Keep copyright and permission notices intact.

## Observed samples

The following files were read at that revision during planning. Links identify concrete test anchors.

| Reference | Evidence for the compiler and query tests |
| --- | --- |
| [Linear](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/linear.app/DESIGN.md#L502-L550) | Directory ID contains a dot. Responsive behavior nests the collapsing strategy. The gap notes separate the marketing site from the application. |
| [Airbnb](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/airbnb/DESIGN.md#L438-L545) | A shorter elevation heading, search and top navigation subsections, and a responsive table without a breakpoints subheading. |
| [Notion](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/notion/DESIGN.md#L776-L823) | Nested responsive sections and a distinction between unobserved timing and a suggested duration. |
| [Stripe](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/stripe/DESIGN.md#L1-L12) | The frontmatter name differs from the directory ID. The file has no dedicated Known Gaps heading. |

These observations establish examples only. The ticket 02 results below cover full inventory, catalog diagnostics, license preservation and catalog retrieval. Section and token coverage are evaluated in later tickets. Derive collection counts from the candidate tree at build time. Use the public files in the selected revision only. No hosted service, preview execution or paid catalog access is needed.

## Refresh record

Record each candidate's repository, revision, file hashes, compiler settings, indexed and rejected counts, partial reasons, changed aliases, assessment of lost results and selected image digest in the release report. Keep historical evidence attached to its original revision.

## Acquire and compile the pinned catalog

From the project root, install the [development dependencies](../CONTRIBUTING.md#set-up-the-development-environment), then run the following for a fresh candidate. The network fetch and local compiler are separate steps. The compiler reads blobs directly from the commit in the local repository. A dirty checkout or a moving branch cannot change its inputs.

```sh
revision=990a5dcc995de6690a4af28ad65c2cad0b2eb475
git init --bare build/upstream.git
git -C build/upstream.git fetch --depth=1 https://github.com/VoltAgent/awesome-design-md.git "$revision"
.venv/bin/python -m design_library.build build/upstream.git build/pinned-02 --revision "$revision"
.venv/bin/python tests/check_pinned_catalog.py build/upstream.git build/pinned-02
docker build --target pinned --build-context collection=build/pinned-02 -t design-library-mcp:catalog-990a5dcc995d .
.venv/bin/python tests/check_pinned_catalog.py build/upstream.git build/pinned-02 --image design-library-mcp:catalog-990a5dcc995d
```

Use a fresh destination for each build. A successful candidate contains the original documents and license, manifest, reconciliation report and closed index. A rejected source entry yields a nonzero build exit and a JSON reconciliation report on stderr. The compiler writes schema 5 with hierarchical sections, structured tokens and ranked discovery records. Older compiled artifacts remain readable for their existing features. Use a fresh destination such as `build/pinned-05` to compile the new index and pass that same directory as the Docker collection context.

The early ticket 02 catalog returned 134 references across nine pages. The [full release recording](evaluations/2026-12-27/questions/Q01.json) returned the same inventory across 39 pages with the release schema. Thirteen entries carry diagnostics. Review them before any release promotion. [Measured outcomes and partial reasons](../.scratch/design-library/issues/02-snapshot-catalog.md)
