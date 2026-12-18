# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo.tests.common import tagged

from .common import BillCase


@tagged("post_install", "-at_install")
class TestViewState(BillCase):

    def attachment(self):
        move = self.new_bill()
        return self.env["ir.attachment"].search([("res_model", "=", "account.move"), ("res_id", "=", move.id)])

    def test_rotation_and_zoom_are_remembered(self):
        attachment = self.attachment()
        Attachment = self.env["ir.attachment"].with_user(self.accountant)
        self.assertEqual(Attachment.bill_get_view_state(attachment.id), {"rotation": 0, "zoom": ""})
        self.assertTrue(Attachment.bill_save_view_state(attachment.id, 90, "2.5"))
        self.assertEqual(Attachment.bill_get_view_state(attachment.id), {"rotation": 90, "zoom": "2.5"})
        self.assertTrue(Attachment.bill_save_view_state(attachment.id, -90, "page-width"))
        self.assertEqual(Attachment.bill_get_view_state(attachment.id), {"rotation": 270, "zoom": "page-width"})

    def test_nonsense_is_refused_and_other_documents_are_not_touched(self):
        attachment = self.attachment()
        Attachment = self.env["ir.attachment"].with_user(self.accountant)
        self.assertFalse(Attachment.bill_save_view_state(attachment.id, 45, "2"))
        self.assertFalse(Attachment.bill_save_view_state(attachment.id, 90, "<script>"))
        self.assertEqual(attachment.bill_view_rotation, 0)
        other = self.env["ir.attachment"].create({"name": "x.pdf", "raw": b"x", "res_model": "res.partner",
                                                  "res_id": self.supplier.id})
        self.assertFalse(Attachment.bill_save_view_state(other.id, 90, "2"))
        self.assertEqual(other.bill_view_rotation, 0)
        self.assertFalse(Attachment.bill_save_view_state(0, 90, "2"))
