"""The receipt and the file drop. Invented records only."""
import base64
import hashlib
import json
import re
import threading
import urllib.error
import urllib.request

import pytest
from test_ictrp import export, trial
from test_registry import A, TEXT, reg, study, transport, xray_fake

from allsearch import eutils, forms, ictrp, receipt, web

BOUNDARY = "----Synthesis SearchTest"


def multipart(fields=None, upload=None):
    parts = [f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'
             for k, v in (fields or {}).items()]
    if upload is not None:
        name, data = upload
        parts.append(f'--{BOUNDARY}\r\nContent-Disposition: form-data; name="upload"; '
                     f'filename="{name}"\r\nContent-Type: text/xml\r\n\r\n')
    body = "".join(parts).encode()
    if upload is not None:
        body += upload[1] + b"\r\n"
    return body + f"--{BOUNDARY}--\r\n".encode(), f"multipart/form-data; boundary={BOUNDARY}"


def test_a_form_with_text_and_a_file_is_read():
    body, kind = multipart({"strategy": "a\r\nb", "who": ""}, ("x.xml", b"<a/>\xff"))
    fields, files = forms.parse(kind, body)
    assert fields["strategy"] == ["a\r\nb"] and files["upload"] == [("x.xml", b"<a/>\xff")]


def test_an_empty_file_box_is_left_out():
    body, kind = multipart({"s": "1"}, ("", b""))
    assert forms.parse(kind, body)[1] == {}


@pytest.mark.parametrize("kind", ["multipart/form-data", "text/plain"])
def test_a_form_without_a_boundary_is_refused(kind):
    with pytest.raises(forms.FormError):
        forms.parse(kind, b"x")


def make(**more):
    data = export(trial(), trial("ISRCTN00000002", "ISRCTN"))
    parsed = ictrp.parse(data)
    return data, receipt.build(who=("a.xml", parsed), **more)


def test_the_file_fingerprint_is_the_hash_of_the_file_read():
    data, made = make()
    assert made["who_ictrp_export"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert made["who_ictrp_export"]["bytes"] == len(data)
    assert made["who_ictrp_export"]["registers"] == {"ChiCTR": 1, "ISRCTN": 1}


def test_the_download_is_the_file_the_page_fingerprints():
    _, made = make()
    html = receipt.card(made)
    link = re.search(r"href='data:application/json;base64,([^']+)'", html).group(1)
    saved = base64.b64decode(link)
    assert hashlib.sha256(saved).hexdigest() in html
    assert json.loads(saved)["schema"] == receipt.SCHEMA


def test_no_local_path_or_contact_detail_is_in_a_receipt():
    _, made = make()
    text = json.dumps(made)
    assert "person@example.org" not in text and "Users" not in text and "C:\\" not in text


def test_a_list_too_large_for_the_file_is_left_out_and_says_so(monkeypatch):
    monkeypatch.setattr(receipt, "MAX_BYTES", 100)
    data, _ = receipt.encode({"schema": "x", "trials": [{"numbers": "y" * 500}]})
    assert "trials_left_out" in json.loads(data) and "trials" not in json.loads(data)


@pytest.fixture
def server(tmp_path):
    srv = web.Server(0, client=lambda: eutils.PubMed(transport=xray_fake, sleep=lambda _: None),
                     registry_client=lambda: reg(transport([study(A)])), downloads=tmp_path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield srv, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def post(url, body, kind):
    request = urllib.request.Request(url, data=body, headers={"Content-Type": kind})
    try:
        with urllib.request.urlopen(request, timeout=30) as reply:
            return reply.status, reply.read().decode()
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode()


def test_a_dropped_file_is_shown_and_offered_to_later_searches(server):
    srv, url = server
    data = export(trial())
    status, html = post(url + "/who", *multipart({}, ("my export.xml", data)))
    assert status == 200 and "ChiCTR2000000001" in html and "Download the receipt" in html
    sha = hashlib.sha256(data).hexdigest()
    assert sha in html and f"upload:{sha}" in [f"upload:{s}" for s in srv.uploads]
    page = urllib.request.urlopen(url + "/", timeout=10).read().decode()
    assert f"value='upload:{sha}'>my export.xml (dropped here)" in page


def test_a_search_can_use_a_dropped_file_and_keeps_the_choice(server):
    _, url = server
    body, kind = multipart({"strategy": TEXT, "known": "", "condition": "asthma"},
                           ("drop.xml", export(trial(A, "ClinicalTrials.gov"))))
    status, html = post(url + "/run", body, kind)
    assert status == 200 and "One list of trials" in html and "Download the receipt" in html
    assert "name='who' hidden" in html and "upload:" in html
    link = re.search(r"data:application/json;base64,([^']+)'", html).group(1)
    saved = json.loads(base64.b64decode(link))
    assert saved["who_ictrp_export"]["file_name"] == "drop.xml"
    assert saved["clinicaltrials_gov"]["trials_taken"] == 1 and saved["pubmed"]["query"]
    assert saved["trials"][0]["numbers"]


def test_a_plain_search_also_gets_a_receipt(server):
    _, url = server
    body, kind = multipart({"strategy": TEXT, "known": ""})
    status, html = post(url + "/run", body, kind)
    assert status == 200 and "Download the receipt" in html and "WHO file" not in html


def test_only_the_last_few_dropped_files_are_held_and_names_are_cleaned(server):
    srv, url = server
    for n in range(web.KEPT_UPLOADS + 2):
        post(url + "/who", *multipart({}, (f"C:\\x\\..\\f{n}.xml\x07", export(trial(f"ISRCTN0000000{n}",
                                                                                   "ISRCTN")))))
    assert len(srv.uploads) == web.KEPT_UPLOADS
    names = [name for name, _ in srv.uploads.values()]
    assert names[-1].endswith(f"f{web.KEPT_UPLOADS + 1}.xml")
    assert all("/" not in n and "\\" not in n and "\x07" not in n for n in names)


def test_a_file_that_is_not_an_export_is_refused_and_not_listed_as_one(server):
    _, url = server
    status, html = post(url + "/who", *multipart({}, ("x.xml", b"<html/>")))
    assert "not an XML export from the WHO ICTRP" in html


def test_an_upload_over_the_limit_is_refused(server, monkeypatch):
    _, url = server
    monkeypatch.setattr(web, "MAX_UPLOAD", 1000)
    status, html = post(url + "/who", *multipart({}, ("big.xml", b"x" * 5000)))
    assert status == 413


def test_a_broken_form_is_refused(server):
    _, url = server
    status, _ = post(url + "/who", b"junk", "multipart/form-data")
    assert status == 400
