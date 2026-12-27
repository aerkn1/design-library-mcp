# Contributing

Start with the [local tracker](.scratch/README.md) and the [public contract](docs/contract.md). The [documentation map](docs/README.md) links the specification, design decisions, validation questions and recorded results.

## Set up the development environment

Use Python 3.13.13. From the repository root with uv installed, run

```sh
uv venv --python 3.13.13 .venv
uv pip install --python .venv/bin/python -r requirements-test.txt
.venv/bin/python -m ruff check .
.venv/bin/python -m ruff format --check .
.venv/bin/python -m pytest -q tests
```

CI runs the same Ruff checks on pushes and pull requests. Use `.venv/bin/python -m ruff check --fix .` to apply safe lint fixes and `.venv/bin/python -m ruff format .` to apply formatting.

The suite compiles synthetic sources and exercises the serving process with the official MCP Python SDK. The colliding-ID fixture requires a case-sensitive filesystem.

## Run the fixture

Docker's default target packages the one-document synthetic fixture. Exercise it with the same stdio client used by CI.

```sh
docker build --target fixture -t design-library-mcp:fixture .
FIXTURE_IMAGE=design-library-mcp:fixture .venv/bin/python -m pytest -q tests/test_stdio.py
```

The client checks protocol initialization, discovery, Folio's cited overview, errors and shutdown. Use the [full-library quickstart](README.md#quickstart) to build the published collection instead.

## Verify a change

Run the relevant fixture checks, then inspect the actual responses and cited original lines. Keep compiler diagnostics and runtime evidence with the owning issue. Changes that affect the interface belong in the contract and validation cases. For a release, compare the pinned corpus and exercise update and rollback. [Replay the release evaluation](docs/evaluations/2026-12-27/reproduce.md)

Agent-assisted contributors can start from [AGENTS.md](AGENTS.md). The repository includes the engineering workflows under [.skills](.skills/). The Docker build excludes them.
