import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import register  # noqa: E402

DATA = register.load()


def broken(source_id, **change):
    data = copy.deepcopy(DATA)
    next(s for s in data["sources"] if s["id"] == source_id).update(change)
    return data


def test_shipped_register_is_valid():
    assert len(DATA["sources"]) >= 40


def test_document_matches_register():
    assert register.main(["--check"]) == 0


@pytest.mark.parametrize("change", [
    {"route": "scrape"}, {"evidence": "guess"}, {"rules": ""}, {"terms": ""},
    {"evidence": "none"}])
def test_invalid_entries_rejected(change):
    with pytest.raises(ValueError):
        register.validate(broken("pubmed", **change))


def test_duplicate_and_empty_rejected():
    data = copy.deepcopy(DATA)
    data["sources"].append(data["sources"][0])
    with pytest.raises(ValueError):
        register.validate(data)
    with pytest.raises(ValueError):
        register.validate(dict(DATA, sources=[]))


def test_retention_limit_forbids_index():
    with pytest.raises(ValueError):
        register.validate(broken("jstage", route="index"))


@pytest.mark.parametrize("source_id", ["cnki", "wanfang", "cyberleninka"])
def test_sources_barring_automation_stay_manual(source_id):
    source = next(s for s in DATA["sources"] if s["id"] == source_id)
    assert source["route"] == "link"


def test_jstage_records_expire_before_24_hours():
    assert register.may_store(DATA, "jstage", 23)
    assert not register.may_store(DATA, "jstage", 24)


def test_storage_rules():
    assert register.may_store(DATA, "pubmed", 10_000)
    assert not register.may_store(DATA, "cnki", 1)
    with pytest.raises(KeyError):
        register.may_store(DATA, "unknown", 1)


def test_every_probe_is_an_automated_source():
    probes = json.loads((ROOT / "data" / "probes.json").read_text(encoding="utf-8"))["probes"]
    routes = {s["id"]: s["route"] for s in DATA["sources"]}
    for probe in probes:
        assert probe["id"] in routes
        # Sources on hold may only be probed if listed here deliberately.
        assert routes[probe["id"]] in register.AUTOMATED or probe["id"] in {"core", "semanticscholar"}


def test_no_probe_for_sources_that_bar_automation():
    probes = json.loads((ROOT / "data" / "probes.json").read_text(encoding="utf-8"))["probes"]
    manual = {s["id"] for s in DATA["sources"] if s["route"] in ("link", "import", "ictrp")}
    assert not manual & {p["id"] for p in probes}
