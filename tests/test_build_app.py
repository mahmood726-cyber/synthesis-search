"""The folder build: structure only. It has NOT been run in a browser (see README)."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_app  # noqa: E402
import fetch_pyodide  # noqa: E402


def test_the_folder_has_the_page_the_worker_and_the_package_and_no_cdn(tmp_path):
    out = build_app.build(tmp_path / "app")
    names = {p.name for p in out.iterdir()}
    assert {"index.html", "worker.js", "allsearch-pkg.zip"} <= names
    for page in ("index.html", "worker.js"):
        text = (out / page).read_text(encoding="utf-8")
        assert "cdn." not in text and 'src="http' not in text and 'importScripts("http' not in text
    assert 'importScripts("pyodide/pyodide.js")' in (out / "worker.js").read_text(encoding="utf-8")
    inside = zipfile.ZipFile(out / "allsearch-pkg.zip").namelist()
    for needed in ("allsearch/web.py", "allsearch/ovid.py", "reports/scoreboard.json",
                   "data/benchmark/clef2019-intervention-dev.json"):
        assert needed in inside


def test_a_page_opened_from_a_file_is_told_why_it_cannot_start(tmp_path):
    text = (build_app.build(tmp_path / "app") / "index.html").read_text(encoding="utf-8")
    assert 'location.protocol === "file:"' in text and "python -m http.server" in text


def test_the_python_that_runs_in_the_worker_compiles():
    compile(build_app.BOOT, "boot", "exec")


def test_every_runtime_file_is_pinned_with_a_size_and_a_checksum():
    assert fetch_pyodide.VERSION in fetch_pyodide.BASE
    for name, (size, digest) in fetch_pyodide.FILES.items():
        assert size > 0 and digest.endswith("=") and len(digest) == 44, name
