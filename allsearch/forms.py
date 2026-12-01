"""Read a multipart form, which Python's standard library no longer does for us."""
import email.policy
from email.parser import BytesParser

MAX_PARTS = 200


class FormError(ValueError):
    pass


def parse(content_type, body):
    """(fields, files): fields {name: [text]}, files {name: (file name, bytes)}.

    A file box left empty arrives with no file name and is left out.
    """
    if "boundary=" not in content_type.lower():
        raise FormError("the form has no boundary")
    message = BytesParser(policy=email.policy.HTTP).parsebytes(
        b"Content-Type: " + content_type.encode("latin-1", "replace")
        + b"\r\nMIME-Version: 1.0\r\n\r\n" + body)
    if not message.is_multipart():
        raise FormError("the form could not be read")
    parts = list(message.iter_parts())
    if len(parts) > MAX_PARTS:
        raise FormError("the form has too many parts")
    fields, files = {}, {}
    for part in parts:
        name = part.get_param("name", header="content-disposition")
        if not name or part.get_content_disposition() != "form-data":
            continue
        data = part.get_payload(decode=True) or b""
        filename = part.get_filename()
        if filename is None:
            fields.setdefault(name, []).append(data.decode("utf-8", "replace"))
        elif filename and data:
            files[name] = (filename, data)
    return fields, files
