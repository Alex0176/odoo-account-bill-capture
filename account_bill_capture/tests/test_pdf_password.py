# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import io
from unittest import mock

from PyPDF2 import PdfReader, PdfWriter

from odoo.exceptions import AccessError
from odoo.tests import new_test_user, tagged
from odoo.tests.common import TransactionCase

from ..engine import pdfunlock


def protected(password="K-4711"):
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.add_attachment("factur-x.xml", b"<x/>")
    writer.encrypt(password)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def embedded(data):
    names = PdfReader(io.BytesIO(data)).trailer["/Root"]["/Names"]["/EmbeddedFiles"]["/Names"]
    return {str(names[i]): names[i + 1].get_object()["/EF"]["/F"].get_object().get_data()
            for i in range(0, len(names), 2)}


@tagged("post_install", "-at_install")
class TestPdfPassword(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.supplier = cls.env["res.partner"].create({
            "name": "Muster Telekom", "email": "rechnung@muster-telekom.example",
            "bill_pdf_passwords": "wrong\nK-4711"})

    def assertOpen(self, data):
        reader = PdfReader(io.BytesIO(data))
        self.assertFalse(reader.is_encrypted)
        self.assertEqual(len(reader.pages), 1)

    def test_unlock_for_the_supplier_domain_only(self):
        locked = protected()
        self.assertTrue(pdfunlock.is_locked(locked))
        Partner = self.env["res.partner"]
        self.assertOpen(Partner._bill_pdf_unlock(locked, ["Billing <noreply@muster-telekom.example>"]))
        self.assertEqual(Partner._bill_pdf_unlock(locked, ["x@other.example"]), locked)
        self.assertOpen(Partner._bill_pdf_unlock(locked, partner=self.supplier))
        # the e-invoice XML inside the PDF survives
        self.assertEqual(embedded(Partner._bill_pdf_unlock(locked, partner=self.supplier)),
                         {"factur-x.xml": b"<x/>"})

    def test_explicit_domains_and_shared_providers(self):
        Partner = self.env["res.partner"]
        self.supplier.bill_pdf_domains = "billing.example"
        self.assertTrue(Partner._bill_pdf_passwords_for(["a@mail.billing.example"]))
        self.assertFalse(Partner._bill_pdf_passwords_for(["a@muster-telekom.example"]))
        self.supplier.write({"bill_pdf_domains": False, "email": "firma@gmail.com"})
        self.assertTrue(Partner._bill_pdf_passwords_for(["firma@gmail.com"]))
        self.assertFalse(Partner._bill_pdf_passwords_for(["jemand@gmail.com"]))

    def test_mail_alias_stores_the_open_file(self):
        message = (
            "From: noreply@muster-telekom.example\nTo: bills@example.com\nSubject: Rechnung\n"
            "Message-ID: <pdf-1@muster-telekom.example>\nMIME-Version: 1.0\n"
            'Content-Type: multipart/mixed; boundary="b"\n\n--b\nContent-Type: text/plain\n\nHallo\n'
            "--b\nContent-Type: application/pdf\nContent-Disposition: attachment; filename=r.pdf\n"
            "Content-Transfer-Encoding: base64\n\n")
        import base64
        message += base64.encodebytes(protected()).decode() + "--b--\n"
        journal = self.env["account.journal"].search([("type", "=", "purchase")], limit=1)
        move_id = self.env["mail.thread"].message_process(
            "account.move", message, custom_values={"move_type": "in_invoice", "journal_id": journal.id})
        attachment = self.env["ir.attachment"].search(
            [("res_model", "=", "account.move"), ("res_id", "=", move_id), ("name", "=", "r.pdf")])
        self.assertOpen(attachment.raw)

    def test_reading_opens_the_draft(self):
        journal = self.env["account.journal"].search([("type", "=", "purchase")], limit=1)
        move = self.env["account.move"].create(
            {"move_type": "in_invoice", "journal_id": journal.id, "partner_id": self.supplier.id})
        attachment = self.env["ir.attachment"].create(
            {"name": "r.pdf", "raw": protected(), "res_model": "account.move", "res_id": move.id})
        move._bill_unlock_attachments()
        self.assertOpen(attachment.raw)

    def test_fallback_when_pypdf_cannot(self):
        with mock.patch.object(pdfunlock, "_with_pypdf", side_effect=NotImplementedError):
            result = pdfunlock.unlock(protected(), ["K-4711"])
        self.assertTrue(result and not pdfunlock.is_locked(result))

    def test_passwords_only_for_accounting(self):
        user = new_test_user(self.env, "pdf_plain", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.supplier.with_user(user).read(["bill_pdf_passwords"])
