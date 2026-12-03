"""The one-page build: the package travels inside the page and the page names its pinned CDN."""
import base64
import io
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_single_page as build  # noqa: E402


def test_the_page_carries_the_whole_package_and_a_pinned_loader(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "OUT", tmp_path / "poc.html")
    path, size = build.build()
    html = path.read_text(encoding="utf-8")
    assert size > 50_000 and "<title>AllSearch in one page</title>" in html
    assert re.search(r"pyodide/v\d+\.\d+\.\d+/full/", html)      # an exact version, not "latest"
    packed = re.search(r'const PKG = "([A-Za-z0-9+/=]+)"', html).group(1)
    names = zipfile.ZipFile(io.BytesIO(base64.b64decode(packed))).namelist()
    for needed in ("allsearch/ovid.py", "allsearch/pubmed.py", "allsearch/web.py",
                   "allsearch/eutils.py", "allsearch/inputs.py"):
        assert needed in names
    assert "__PKG__" not in html and "__BOOT__" not in html and "__CSS__" not in html


def test_the_boot_code_is_valid_python():
    compile(build.BOOT.replace("PKG_B64", "''"), "boot", "exec")
