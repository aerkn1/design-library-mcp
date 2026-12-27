# Evaluation-only image. The shipping server and its runtime come from the candidate.
FROM candidate
USER root
COPY requirements.txt requirements-build.txt ./
COPY --from=testlocks requirements-test.txt ./
RUN /opt/runtime/bin/pip install --only-binary=:all: --no-cache-dir -r requirements-test.txt && /opt/runtime/bin/pip check
COPY design_library/build.py design_library/sources.py design_library/metadata.py design_library/frontmatter.py design_library/search_index.py ./design_library/
COPY fixtures ./fixtures
COPY --from=cases test_*.py ./tests/
COPY --from=cases fixtures ./tests/fixtures
USER 65532:65532
ENTRYPOINT ["/opt/runtime/bin/python", "-m", "pytest", "-p", "no:cacheprovider", "-v", "tests"]
