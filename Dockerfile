FROM python:3.13.13-slim-bookworm AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

FROM base AS deps
COPY requirements.txt ./
RUN python -m venv /opt/runtime && /opt/runtime/bin/pip install --only-binary=:all: --no-cache-dir -r requirements.txt && /opt/runtime/bin/pip check

FROM base AS compiler
COPY requirements-build.txt ./
RUN pip install --only-binary=:all: --no-cache-dir -r requirements-build.txt
COPY design_library/selectors.py design_library/build.py design_library/sources.py design_library/metadata.py design_library/frontmatter.py design_library/search_index.py ./design_library/
COPY fixtures fixtures
RUN python -m design_library.build fixtures /snapshot --synthetic folio-v1 && chmod -R a=rX /snapshot

FROM base AS runtime
COPY LICENSE /app/LICENSE
COPY --from=deps /opt/runtime /opt/runtime
COPY design_library/selectors.py design_library/brief.py design_library/comparison.py design_library/patterns.py design_library/paging.py design_library/passages.py design_library/token_reads.py design_library/discovery.py design_library/library.py design_library/server.py ./design_library/
USER 65532:65532
ENTRYPOINT ["/opt/runtime/bin/python", "-m", "design_library.server", "/snapshot"]

FROM runtime AS pinned
COPY --from=collection --chmod=0555 / /snapshot/

FROM runtime AS fixture
COPY --from=compiler /snapshot /snapshot
