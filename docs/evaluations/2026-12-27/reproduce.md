# Replay the release evaluation

Run from the project root using Docker with BuildKit, Git and Python 3.13.13. Acquisition and image builds may need network access. The SDK launches serving sessions with `--network=none --read-only`. To use the already-built local image, see the [recorded MCP client configuration](client.json).

## Build from the pinned sources

Use a fresh directory for each run. The snapshot compiler and evaluator preserve existing results by requiring a new output directory. The recorded compiler ran on macOS arm64 with SQLite 3.51.3. The Docker base tag resolved to `python:3.13.13-slim-bookworm@sha256:355bfa66770995d7e9a0da4b3473b44d0cb451f6b56f5615ad9c39e3c4eca03f`. The archived Dockerfile hash and image ID predate packaging the service license at `/app/LICENSE`. Rebuilding this checkout can produce a different local image ID. Use the ID produced by your build in subsequent commands.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements-test.txt

mkdir -p build
run_dir=$(mktemp -d "$PWD/build/replay-09.XXXXXX")
revision=990a5dcc995de6690a4af28ad65c2cad0b2eb475
parent=57a564ab52bed28156ffb6547d0a9a2b00f4416a
repository=https://github.com/VoltAgent/awesome-design-md.git
mkdir -p "$run_dir/report" "$run_dir/testlocks"
git init --bare "$run_dir/upstream.git"
git -C "$run_dir/upstream.git" fetch --depth=1 "$repository" "$revision" "$parent"
.venv/bin/python -m design_library.build "$run_dir/upstream.git" "$run_dir/snapshot" --revision "$revision"
.venv/bin/python -m design_library.build "$run_dir/upstream.git" "$run_dir/parent" --revision "$parent"
.venv/bin/python tests/check_pinned_catalog.py "$run_dir/upstream.git" "$run_dir/snapshot"

docker build --target pinned --build-context "collection=$run_dir/snapshot" --iidfile "$run_dir/image-id" -t design-library-mcp:release-replay .
docker build --target pinned --build-context "collection=$run_dir/parent" --iidfile "$run_dir/parent-image-id" -t design-library-mcp:release-replay-parent .
release_image=$(cat "$run_dir/image-id")
parent_image=$(cat "$run_dir/parent-image-id")
```

## Record the questions and resource usage

The SDK client starts the immutable release image. It captures initialization, discovery and every request, response and continuation, verifies evidence against the compiled originals and writes the measurements. The renderer checks all page IDs and data against the raw transcript before writing the HTML log. The supplementary sessions check the resource forms, partial sources and revision switch.

```sh
.venv/bin/python tests/release/evaluate.py "$run_dir/snapshot" "$run_dir/report/questions" --image "$release_image"
.venv/bin/python tests/release/review_log.py "$run_dir/report"
.venv/bin/python tests/release/resource_parity.py "$run_dir/snapshot" "$run_dir/report/resource-forms" "$release_image"
.venv/bin/python tests/release/lifecycle.py "$run_dir/parent" "$run_dir/snapshot" "$run_dir/report/lifecycle" "$parent_image" "$release_image"

cp "$run_dir/snapshot/manifest.json" "$run_dir/snapshot/build-report.json" "$run_dir/snapshot/LICENSE" "$run_dir/report/"
docker run --rm --network=none --read-only --entrypoint /opt/runtime/bin/python "$release_image" -c '
import importlib.metadata as metadata
import json, os, platform, sqlite3
print(json.dumps(dict(python=platform.python_version(), sqlite=sqlite3.sqlite_version,
    arch=platform.machine(), os=platform.system(), uid=os.getuid(), gid=os.getgid(),
    dependencies={d.metadata["Name"]: d.version for d in metadata.distributions()}), indent=2))
' > "$run_dir/report/runtime.json"
.venv/bin/python tests/release/provenance.py "$run_dir/upstream.git" "$run_dir/snapshot" "$run_dir/report"
```

Open `$run_dir/report/index.html` to inspect the new question log. The [archived release decision](README.md) refers to the recorded image and measurements.

## Run the synthetic fixture suite

The evaluation build adds test-only dependencies to the tagged release image. The temporary filesystem holds per-test synthetic snapshots. The recorded fixture image ID was `sha256:90d6b4773aa633fb80fe42173b2cee04f8ba042032d5be4bd5bf5f4d094a849b`.

```sh
cp requirements-test.txt "$run_dir/testlocks/"
docker build -f tests/release-fixtures.Dockerfile --build-context candidate=docker-image://design-library-mcp:release-replay --build-context cases=tests --build-context "testlocks=$run_dir/testlocks" --iidfile "$run_dir/fixture-image-id" .
fixture_image=$(cat "$run_dir/fixture-image-id")
docker run --rm --network=none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m "$fixture_image" > "$run_dir/report/fixture-suite.txt"
cat "$run_dir/report/fixture-suite.txt"
```
