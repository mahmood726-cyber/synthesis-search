"""Call each configured source once and record what actually answers.

Fails closed: a response only counts as "ok" when it parses in the declared
format and carries an integer record count where the source should report one.
Standard library only. Sends no personal details.
"""
import argparse
import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
USER_AGENT = "allsearch-preflight/0.1"
MAX_BYTES = 5_000_000
REQUIRED = ("id", "name", "format", "url")


def load_probes(path):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    probes = config.get("probes")
    if not probes:
        raise ValueError("no probes configured")
    seen = set()
    for probe in probes:
        missing = [key for key in REQUIRED if not probe.get(key)]
        if missing:
            raise ValueError(f"probe {probe.get('id')!r} is missing {missing}")
        if probe["id"] in seen:
            raise ValueError(f"duplicate probe id {probe['id']!r}")
        seen.add(probe["id"])
        if probe["format"] not in ("json", "xml"):
            raise ValueError(f"probe {probe['id']!r}: unknown format")
        if not probe["url"].startswith("https://"):
            raise ValueError(f"probe {probe['id']!r}: url must be https")
        if not (probe.get("count_path") or probe.get("count_xml")):
            raise ValueError(f"probe {probe['id']!r}: no way to read a count")
    return config


def _as_count(value):
    """Return a non-negative int, or None. Booleans and floats are rejected."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 0 else None
    if isinstance(value, str) and value.strip().isdecimal():
        return int(value.strip())
    return None


def _json_count(data, path):
    for key in path:
        if isinstance(data, dict) and key in data:
            data = data[key]
        elif isinstance(data, list) and isinstance(key, int) and 0 <= key < len(data):
            data = data[key]
        else:
            return None
    return _as_count(data)


def _xml_count(root, spec):
    """spec: {"tag": local name, "attr": optional attribute name}."""
    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] == spec["tag"]:
            raw = element.get(spec["attr"]) if spec.get("attr") else element.text
            return _as_count(raw)
    return None


def classify(probe, status, body):
    """Turn an HTTP status and body bytes into (outcome, count, detail)."""
    if status == 429:
        return "rate_limited", None, "HTTP 429"
    if status in (401, 403):
        return "access_refused", None, f"HTTP {status}"
    if status != 200:
        return "http_error", None, f"HTTP {status}"
    if len(body) > MAX_BYTES:
        return "bad_format", None, "response larger than the size limit"
    head = body.lstrip()[:200].lower()
    if head.startswith(b"<!doctype html") or head.startswith(b"<html"):
        return "bad_format", None, "HTML page where data was expected"
    try:
        if probe["format"] == "json":
            count = _json_count(json.loads(body.decode("utf-8-sig")), probe["count_path"])
        else:
            if b"<!doctype" in body.lower() or b"<!entity" in body.lower():
                return "bad_format", None, "XML with a DTD or entity declaration refused"
            count = _xml_count(ET.fromstring(body), probe["count_xml"])
    except (ValueError, ET.ParseError) as error:
        return "bad_format", None, f"could not parse: {type(error).__name__}"
    if count is None:
        return "schema_drift", None, "expected record count not found"
    if count == 0:
        return "suspicious_zero", 0, "zero records for a very common term"
    return "ok", count, ""


def fetch(probe, query, timeout):
    url = probe["url"].replace("{q}", urllib.parse.quote(query))
    data = probe.get("body")
    headers = {"User-Agent": USER_AGENT, "Accept": f"application/{probe['format']}"}
    if data is not None:
        data = json.dumps(data).replace("{q}", query).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return url, response.status, response.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as error:
        return url, error.code, b""


def run(config, timeout=30, only=None, fetcher=fetch):
    results = []
    for probe in config["probes"]:
        if only and probe["id"] not in only:
            continue
        started = time.monotonic()
        url = probe["url"]
        try:
            url, status, body = fetcher(probe, config["query"], timeout)
            outcome, count, detail = classify(probe, status, body)
        except (OSError, TimeoutError) as error:
            status, outcome, count = None, "unreachable", None
            detail = f"{type(error).__name__}: {error}"[:200]
        results.append({
            "id": probe["id"], "name": probe["name"], "outcome": outcome,
            "http_status": status, "reported_count": count, "detail": detail,
            "seconds": round(time.monotonic() - started, 2), "url": url,
        })
    return results


def to_markdown(report):
    lines = [
        f"# Source preflight {report['checked_at']}",
        "",
        f"Query: `{report['query']}`. One request per source. Counts are as reported by "
        "each source and are not comparable between sources.",
        "",
        "| Source | Outcome | HTTP | Reported count | Seconds | Detail |",
        "|---|---|---|---|---|---|",
    ]
    for row in report["results"]:
        count = "" if row["reported_count"] is None else f"{row['reported_count']:,}"
        status = "" if row["http_status"] is None else row["http_status"]
        detail = row["detail"].replace("|", "/")
        lines.append(f"| {row['name']} | {row['outcome']} | {status} | {count} | "
                     f"{row['seconds']} | {detail} |")
    ok = sum(row["outcome"] == "ok" for row in report["results"])
    lines += ["", f"{ok} of {len(report['results'])} sources answered with a usable count.", ""]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probes", default=ROOT / "data" / "probes.json")
    parser.add_argument("--out", default=ROOT / "reports")
    parser.add_argument("--only", nargs="*", help="probe ids to run")
    parser.add_argument("--timeout", type=int, default=30)
    args = parser.parse_args(argv)
    config = load_probes(args.probes)
    results = run(config, args.timeout, args.only)
    if not results:
        print("No probes matched.", file=sys.stderr)
        return 2
    now = dt.datetime.now(dt.timezone.utc)
    report = {"checked_at": now.strftime("%Y-%m-%d %H:%M UTC"),
              "query": config["query"], "results": results}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"preflight-{now.strftime('%Y-%m-%d-%H%M')}"
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    text = to_markdown(report)
    stem.with_suffix(".md").write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(text)
    return 0 if all(row["outcome"] == "ok" for row in results) else 1


if __name__ == "__main__":
    sys.exit(main())
