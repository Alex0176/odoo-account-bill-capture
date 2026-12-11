# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common import PDF


@tagged("post_install", "-at_install")
class TestCashUpload(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.company.bill_capture_mode = "manual"
        Journal = cls.env["account.journal"]
        cls.purchase = Journal.search([("type", "=", "purchase"), ("company_id", "=", cls.company.id)], limit=1)
        if not cls.purchase:
            cls.purchase = Journal.create({"name": "Test purchases", "code": "TPUR", "type": "purchase"})
        cls.cash = Journal.create({"name": "Test cash", "code": "TCSH", "type": "cash"})

    def _upload(self, name="receipt.pdf", raw=PDF, mimetype="application/pdf", journal=None):
        attachment = self.env["ir.attachment"].create({"name": name, "raw": raw, "mimetype": mimetype})
        journal = journal or self.cash
        action = journal.with_context(default_journal_id=journal.id).create_document_from_attachment(attachment.ids)
        return self.env["account.move"].browse(action["res_id"]), attachment

    def test_receipt_on_cash_card_becomes_vendor_bill(self):
        move, attachment = self._upload()
        self.assertEqual((move.move_type, move.journal_id, move.state), ("in_invoice", self.purchase, "draft"))
        self.assertEqual((attachment.res_model, attachment.res_id), ("account.move", move.id))
        self.assertTrue(move._bill_ai_is_candidate())

    def test_automatic_mode_queues_it(self):
        self.company.bill_capture_mode = "auto"
        move, _att = self._upload()
        self.assertEqual(move.bill_ai_state, "queued")

    def test_switched_off_keeps_odoo_behaviour(self):
        for values in ({"bill_capture_cash_upload": False}, {"bill_capture_mode": "off"}):
            with self.subTest(values=values):
                self.company.write(dict({"bill_capture_mode": "manual", "bill_capture_cash_upload": True}, **values))
                move, _att = self._upload()
                self.assertEqual((move.move_type, move.journal_id), ("entry", self.cash))

    def test_other_files_are_not_redirected(self):
        att = self.env["ir.attachment"].create({"name": "s.xml", "raw": b"<a/>", "mimetype": "application/xml"})
        self.assertFalse(self.cash._bill_capture_target(att.ids))

    def test_credit_card_card(self):
        card = self.env["account.journal"].create({"name": "Test card", "code": "TCRD", "type": "credit"})
        move, _att = self._upload(journal=card)
        self.assertEqual((move.move_type, move.journal_id), ("in_invoice", self.purchase))

    def test_existing_empty_entry_becomes_bill(self):
        self.company.bill_capture_cash_upload = False
        entry, original = self._upload()
        self.assertTrue(entry.bill_ai_convertible)
        action = entry.action_bill_from_entry()
        bill = self.env["account.move"].browse(action["res_id"])
        self.assertEqual((bill.move_type, bill.journal_id, bill.state), ("in_invoice", self.purchase, "draft"))
        self.assertEqual(bill.message_main_attachment_id.raw, original.raw)
        self.assertEqual((entry.state, original.res_id), ("draft", entry.id))
        self.assertFalse(bill.bill_ai_convertible)
