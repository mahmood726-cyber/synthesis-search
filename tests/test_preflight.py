import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preflight  # noqa: E402

JSON_PROBE = {"id": "a", "name": "A", "format": "json", "count_path": ["meta", "count"],
              "url": "https://example.org/?q={q}"}
XML_PROBE = {"id": "x", "name": "X", "format": "xml",
             "count_xml": {"tag": "allTrials", "attr": "totalCount"},
             "url": "https://example.org/?q={q}"}


def body(value):
    return json.dumps({"meta": {"count": value}}).encode()


@pytest.mark.parametrize("value,expected", [(12, 12), ("12", 12)])
def test_ok_counts(value, expected):
    assert preflight.classify(JSON_PROBE, 200, body(value))[:2] == ("ok", expected)


@pytest.mark.parametrize("value", [None, True, -1, 1.5, "many"])
def test_bad_count_is_schema_drift(value):
    assert preflight.classify(JSON_PROBE, 200, body(value))[0] == "schema_drift"


def test_zero_is_flagged_not_passed():
    assert preflight.classify(JSON_PROBE, 200, body(0))[0] == "suspicious_zero"


def test_missing_key_is_schema_drift():
    assert preflight.classify(JSON_PROBE, 200, b"{}")[0] == "schema_drift"


@pytest.mark.parametrize("status,outcome", [
    (429, "rate_limited"), (401, "access_refused"), (403, "access_refused"), (500, "http_error")])
def test_http_failures(status, outcome):
    assert preflight.classify(JSON_PROBE, status, b"")[0] == outcome


@pytest.mark.parametrize("payload", [b"<!DOCTYPE html><p>busy", b"  <html></html>",
                                     b'{"meta": ', b""])
def test_error_pages_and_truncation_fail_closed(payload):
    assert preflight.classify(JSON_PROBE, 200, payload)[0] == "bad_format"


def test_oversize_fails_closed():
    payload = b" " * (preflight.MAX_BYTES + 1)
    assert preflight.classify(JSON_PROBE, 200, payload)[0] == "bad_format"


def test_xml_count_with_namespace():
    payload = b'<allTrials xmlns="urn:t" totalCount="7"/>'
    assert preflight.classify(XML_PROBE, 200, payload)[:2] == ("ok", 7)


def test_xml_text_count():
    probe = dict(XML_PROBE, count_xml={"tag": "totalResults"})
    payload = b'<feed xmlns:o="urn:o"><o:totalResults>3</o:totalResults></feed>'
    assert preflight.classify(probe, 200, payload)[:2] == ("ok", 3)


def test_xml_entities_refused():
    payload = b'<!DOCTYPE a [<!ENTITY b "c">]><allTrials totalCount="1"/>'
    assert preflight.classify(XML_PROBE, 200, payload)[0] == "bad_format"


def test_network_error_is_recorded_not_raised():
    def broken(probe, query, timeout):
        raise TimeoutError("timed out")
    rows = preflight.run({"query": "q", "probes": [JSON_PROBE]}, fetcher=broken)
    assert rows[0]["outcome"] == "unreachable"
    assert rows[0]["reported_count"] is None


def test_report_lists_every_source_including_failures():
    def refused(probe, query, timeout):
        return probe["url"], 403, b""
    rows = preflight.run({"query": "q", "probes": [JSON_PROBE]}, fetcher=refused)
    text = preflight.to_markdown({"checked_at": "now", "query": "q", "results": rows})
    assert "access_refused" in text and "0 of 1 sources" in text


def test_shipped_config_is_valid():
    config = preflight.load_probes(ROOT / "data" / "probes.json")
    assert len(config["probes"]) >= 9


def test_requests_carry_no_personal_details():
    config_text = (ROOT / "data" / "probes.json").read_text(encoding="utf-8")
    for needle in ("@", "mailto", "email="):
        assert needle not in config_text
        assert needle not in preflight.USER_AGENT


@pytest.mark.parametrize("change", [
    {"url": "http://example.org"}, {"format": "csv"}, {"count_path": None}, {"name": ""}])
def test_invalid_probe_rejected(tmp_path, change):
    path = tmp_path / "p.json"
    path.write_text(json.dumps({"query": "q", "probes": [dict(JSON_PROBE, **change)]}))
    with pytest.raises(ValueError):
        preflight.load_probes(path)


def test_empty_config_rejected(tmp_path):
    path = tmp_path / "p.json"
    path.write_text('{"query": "q", "probes": []}')
    with pytest.raises(ValueError):
        preflight.load_probes(path)
