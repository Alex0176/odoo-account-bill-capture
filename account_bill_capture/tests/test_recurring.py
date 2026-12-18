# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import base64
from datetime import date

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestRecurringAttachments(TransactionCase):
    """Everything is invented."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        journal = cls.env["account.journal"].search([("company_id", "=", cls.env.company.id), ("type", "=", "general")], limit=1)
        if not journal:
            journal = cls.env["account.journal"].create({"name": "Misc test", "code": "MT9", "type": "general"})
        cls.move = cls.env["account.move"].create({
            "move_type": "entry", "journal_id": journal.id, "date": date(2026, 12, 1),
            "ref": "Rent Muster Office", "auto_post": "monthly"})
        cls.Attachment = cls.env["ir.attachment"]
        cls.doc = cls.Attachment.create({
            "name": "contract.pdf", "datas": base64.b64encode(b"%PDF-1.4 contract " + b"x" * 300),
            "res_model": "account.move", "res_id": cls.move.id})

    def _next(self):
        self.move._copy_recurring_entries()
        return self.env["account.move"].search([
            ("auto_post_origin_id", "=", self.move.auto_post_origin_id.id), ("id", "!=", self.move.id)])

    def test_attachment_is_linked_not_duplicated(self):
        nxt = self._next()
        self.assertEqual(len(nxt), 1)
        linked = self.Attachment.search([("res_model", "=", "account.move"), ("res_id", "=", nxt.id)])
        self.assertEqual(len(linked), 1)
        self.assertNotEqual(linked, self.doc)
        self.assertEqual(linked.checksum, self.doc.checksum)
        self.assertEqual(linked.store_fname, self.doc.store_fname)   # same stored file
        self.assertEqual(linked.name, "contract.pdf")

    def test_repeated_run_does_not_double(self):
        nxt = self._next()
        nxt._link_attachments_of(self.move)
        nxt._link_attachments_of(self.move)
        count = self.Attachment.search_count([("res_model", "=", "account.move"), ("res_id", "=", nxt.id)])
        self.assertEqual(count, 1)

    def test_sent_mail_files_are_not_taken(self):
        sent = self.Attachment.create({
            "name": "invoice-sent.pdf", "datas": base64.b64encode(b"%PDF-1.4 sent " + b"y" * 300),
            "res_model": "account.move", "res_id": self.move.id})
        self.move.message_post(body="Sent", attachment_ids=sent.ids)
        nxt = self._next()
        names = self.Attachment.search([("res_model", "=", "account.move"), ("res_id", "=", nxt.id)]).mapped("name")
        self.assertEqual(names, ["contract.pdf"])

    def test_reference_is_kept(self):
        nxt = self._next()
        self.assertEqual(nxt.ref, "Rent Muster Office")
        values = self.move._get_fields_to_copy_recurring_entries({"date": date(2027, 1, 1)})
        self.assertNotIn("payment_reference", values if self.move.payment_reference == self.move.name else {})
        self.move.payment_reference = "Rent 2027 Muster"
        values = self.move._get_fields_to_copy_recurring_entries({"date": date(2027, 1, 1)})
        self.assertEqual(values["payment_reference"], "Rent 2027 Muster")
