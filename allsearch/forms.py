"""Read a multipart form without copying a large file many times.

Python's standard library no longer reads these, and its general message parser used
about ten times the file's size in memory. A form here is a few text fields and at most
one file; the number of parts is counted before anything is parsed.
"""
import re

MAX_PARTS = 200
_BOUNDARY = re.compile(r'boundary=(?:"([^"]{1,200})"|([^;\s]{1,200}))', re.IGNORECASE)
_NAME = re.compile(r'(?:^|;)\s*name="((?:[^"\\]|\\.)*)"', re.IGNORECASE)
_FILENAME = re.compile(r'(?:^|;)\s*filename="((?:[^"\\]|\\.)*)"', re.IGNORECASE)
_DISPOSITION = re.compile(r"^content-disposition:(.*)$", re.IGNORECASE | re.MULTILINE)


class FormError(ValueError):
    pass


def _unquote(text):
    return re.sub(r"\\(.)", r"\1", text)


def parse(content_type, body):
    """(fields, files): fields {name: [text]}, files {name: [(file name, bytes), ...]}.

    A file box left empty arrives with no file name or no content and is left out.
    """
    found = _BOUNDARY.search(content_type)
    if not found:
        raise FormError("the form has no boundary")
    delimiter = b"--" + (found.group(1) or found.group(2)).encode("latin-1", "replace")
    if body.count(delimiter) > MAX_PARTS + 1:
        raise FormError("the form has too many parts")
    fields, files = {}, {}
    for chunk in body.split(delimiter)[1:]:
        if chunk.startswith(b"--"):
            break  # the closing delimiter
        head, divider, data = chunk.lstrip(b"\r\n").partition(b"\r\n\r\n")
        if not divider:
            continue
        data = data[:-2] if data.endswith(b"\r\n") else data
        disposition = _DISPOSITION.search(head.decode("utf-8", "replace"))
        name = _NAME.search(disposition.group(1)) if disposition else None
        if not name:
            continue
        name = _unquote(name.group(1))
        filename = _FILENAME.search(disposition.group(1))
        if filename is None:
            fields.setdefault(name, []).append(data.decode("utf-8", "replace"))
        elif filename.group(1) and data:
            files.setdefault(name, []).append((_unquote(filename.group(1)), data))
    return fields, files
