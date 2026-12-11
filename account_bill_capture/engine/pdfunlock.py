# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
"""Remove the password of a PDF. No Odoo import. Never logs a password."""
import io
import logging
import os
import shutil
import subprocess
import tempfile

_logger = logging.getLogger(__name__)

MAX_BYTES = 20 * 1024 * 1024
MAX_PASSWORDS = 10
TIMEOUT = 30


def _reader(data):
    from PyPDF2 import PdfReader
    return PdfReader(io.BytesIO(data), strict=False)


def is_locked(data):
    """True when the PDF needs a password to be read (print or copy restrictions alone do not count)."""
    if not data or data[:4] != b"%PDF" or b"/Encrypt" not in data:
        return False
    try:
        reader = _reader(data)
        if not reader.is_encrypted:
            return False
        return not reader.decrypt("")
    except Exception:  # noqa: BLE001 -- e.g. AES without the optional library: ask poppler
        return _cairo(data, "") is None


def _with_pypdf(data, password):
    """Keeps the document as it is, embedded files (e-invoice XML) included."""
    from PyPDF2 import PdfWriter
    reader = _reader(data)
    if not reader.decrypt(password):
        return None
    writer = PdfWriter()
    writer.clone_document_from_reader(reader)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _cairo(data, password):
    """Fallback for encryption PyPDF2 cannot open here. Rewrites the pages with poppler."""
    tool = shutil.which("pdftocairo")
    if not tool:
        return None
    with tempfile.TemporaryDirectory(prefix="bill_pdf_") as folder:
        source, target = os.path.join(folder, "in.pdf"), os.path.join(folder, "out.pdf")
        with open(source, "wb") as handle:
            handle.write(data)
        command = [tool, "-pdf"] + (["-upw", password] if password else []) + [source, target]
        try:
            done = subprocess.run(command, capture_output=True, timeout=TIMEOUT, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if done.returncode or not os.path.exists(target):
            return None
        with open(target, "rb") as handle:
            return handle.read()


def unlock(data, passwords):
    """The PDF without password, or None when it is not locked or no password fits."""
    if not passwords or len(data or b"") > MAX_BYTES or not is_locked(data):
        return None
    for password in list(passwords)[:MAX_PASSWORDS]:
        try:
            result = _with_pypdf(data, password)
        except Exception:  # noqa: BLE001
            result = _cairo(data, password)
        if result:
            return result
    _logger.info("Protected PDF: none of %s stored passwords fits.", len(passwords))
    return None
