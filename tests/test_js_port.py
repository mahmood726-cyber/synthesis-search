"""The JavaScript port must match the Python: the oracles run under Node (skipped without it)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node is not installed")


def run(*args):
    done = subprocess.run([NODE, *args], cwd=ROOT, capture_output=True, text=True, timeout=900)
    return done.returncode, done.stdout + done.stderr


def test_the_parser_translator_and_input_cleaning_match_the_python():
    code, out = run("js/test_golden.mjs")
    assert code == 0 and "ALL MATCH" in out, out[-1500:]


def test_the_client_xray_report_and_views_match_the_python():
    code, out = run("js/test_golden2.mjs")
    assert code == 0 and "ALL MATCH" in out, out[-1500:]


def test_the_clinicaltrials_gov_search_and_trial_grouping_match_the_python():
    code, out = run("js/test_golden3.mjs")
    assert code == 0 and "ALL MATCH" in out, out[-1500:]


def test_the_bundled_page_code_matches_too(tmp_path):
    build = subprocess.run([sys.executable, "scripts/build_html.py"], cwd=ROOT,
                           capture_output=True, text=True, timeout=300)
    assert build.returncode == 0, build.stdout + build.stderr
    code, out = run("js/test_bundle.mjs")
    assert code == 0 and "ALL MATCH" in out, out[-1500:]
    html = (ROOT / "app" / "synthesis-search.html").read_text(encoding="utf-8")
    assert "<script src=" not in html and "https://cdn" not in html   # nothing loaded from outside


def test_the_line_editor_never_changes_what_the_remaining_lines_search():
    code, out = run("js/test_builder.mjs")
    assert code == 0 and "ALL PASS" in out, out[-1500:]


def test_the_filters_are_stored_verbatim_and_translate_when_added_to_a_strategy():
    code, out = run("js/test_filters.mjs")
    assert code == 0 and "ALL PASS" in out, out[-1500:]


def test_an_ncbi_api_key_goes_only_in_the_request_body_to_ncbi():
    code, out = run("js/test_apikey.mjs")
    assert code == 0 and "ALL PASS" in out, out[-1500:]


def test_mesh_finder_preview_known_mesh_grid_and_kept_draft_logic():
    code, out = run("js/test_tools.mjs")
    assert code == 0 and "ALL PASS" in out, out[-1500:]
