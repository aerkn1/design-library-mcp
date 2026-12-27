import hashlib
import json
from pathlib import Path
import subprocess
import sys


def test_build_preserves_fixture_and_accounts_for_it(tmp_path):
    target = tmp_path / "snapshot"
    subprocess.run([sys.executable, "-m", "design_library.build", "fixtures",
                    str(target), "--synthetic", "folio-v1"], check=True)
    path = Path("design-md/folio/DESIGN.md")
    source = (Path("fixtures") / path).read_bytes()
    assert (target / path).read_bytes() == source
    manifest = json.loads((target / "manifest.json").read_text())
    assert manifest["snapshot"] == "synthetic:folio-v1"
    assert manifest["files"] == {str(path): hashlib.sha256(source).hexdigest()}
    report = json.loads((target / "build-report.json").read_text())
    assert report["complete"] == ["folio"]
    assert report["fts5"] is True


def test_rejects_symlink_without_publishing(tmp_path):
    import shutil

    source = tmp_path / "source"
    shutil.copytree("fixtures", source)
    document = source / "design-md/folio/DESIGN.md"
    document.unlink()
    document.symlink_to(source / "LICENSE")
    target = tmp_path / "snapshot"
    result = subprocess.run([sys.executable, "-m", "design_library.build", str(source),
                             str(target), "--synthetic", "folio-v1"], capture_output=True)
    assert result.returncode != 0 and b"expected regular file" in result.stderr
    assert not target.exists()
