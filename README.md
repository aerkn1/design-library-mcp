# Design Library MCP

A local MCP server for researching design decisions across 134 website design references. Search by component, read a section or compare design tokens. Each result points back to a pinned source file and line range. The server runs offline over stdio once the image is built.

## What an answer looks like

Ask your MCP client **“How does medium spacing differ between Linear and Airbnb?”** The agent can call `compare_designs` with these arguments.

```json
{
  "designs": ["linear.app", "airbnb"],
  "dimensions": [{"token": ["spacing", "md"]}]
}
```

| Reference | Returned value | Evidence in the evaluated snapshot |
| --- | --- | --- |
| Linear | `16px` | [DESIGN.md, line 125](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/linear.app/DESIGN.md#L125) |
| Airbnb | `12px` | [DESIGN.md, line 155](https://github.com/VoltAgent/awesome-design-md/blob/990a5dcc995de6690a4af28ad65c2cad0b2eb475/design-md/airbnb/DESIGN.md#L155) |

[Complete request and response](docs/evaluations/2026-12-27/questions/Q16.json) · [All 20 evaluated questions](docs/evaluations/2026-12-27/README.md#question-index)

## Quickstart

From a clone of this repository, use Git, uv and Docker with BuildKit. The build downloads the pinned collection and build dependencies, compiles the index, and tags the complete image locally. The evaluated serving platform is Linux arm64.

```sh
./scripts/build-pinned
```

Add this entry to an MCP client that supports stdio servers. The client launches the local image with a read-only filesystem and networking disabled.

```json
{
  "mcpServers": {
    "design-library": {
      "command": "docker",
      "args": ["run", "--rm", "-i", "--network=none", "--read-only", "design-library-mcp:990a5dcc995d"]
    }
  }
}
```

Try the spacing question above or read `design://catalog` to browse. When a result spans multiple pages, follow the returned `next_uri` for a resource read or pass `next_cursor` as the tool's next `cursor` argument.

## Tools

| To do this | Use |
| --- | --- |
| Find a reference by name, description or site surface | `search_designs` |
| Find a component or responsive behavior across references | `search_patterns` |
| Read an overview, named section or full original | `get_design` |
| Inspect token paths, raw values and units | `get_design_tokens` |
| Compare selected passages or tokens across designs | `compare_designs` |
| Assemble selected evidence within a response budget | `compose_design_context` |

The evaluation records all 20 questions, including one search result that matched the ink color when the question asked about the canvas. The full transcript, source ranges, size measurements and an offline HTML viewer accompany the report. [Evaluation](docs/evaluations/2026-12-27/README.md) · [Tool and resource contract](docs/contract.md) · [Documentation map](docs/README.md) · [Contributing](CONTRIBUTING.md)

## License and attribution

The Design Library MCP server code is [MIT-licensed](LICENSE). Each brand retains its rights in its own design specifications, trademarks and assets. The server distributes VoltAgent’s independently written DESIGN.md analyses under the [collection’s MIT license](docs/evaluations/2026-12-27/LICENSE). [Source and revision](docs/sources.md)

Synthetic fixtures and vendored engineering workflows retain their [fixture dedication](fixtures/LICENSE) and [workflow license](.skills/LICENSE).
