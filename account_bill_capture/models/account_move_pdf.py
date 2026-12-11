# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import api, models
from odoo.tools import email_split
from odoo.tools.mail import email_re


class AccountMove(models.Model):
    _inherit = "account.move"

    @api.model
    def message_new(self, msg_dict, custom_values=None):
        """Bills arriving through a mail alias: remove the PDF password before they are stored."""
        if (custom_values or {}).get("move_type", "entry") in ("in_invoice", "in_refund", "entry"):
            self._bill_unlock_mail(msg_dict)
        return super().message_new(msg_dict, custom_values=custom_values)

    @api.model
    def _bill_unlock_mail(self, msg_dict):
        attachments = msg_dict.get("attachments") or []
        if not attachments:
            return
        senders = email_split(msg_dict.get("from") or "")
        # forwarded by a colleague: the supplier address is in the text
        if self.env["res.users"].sudo().search_count(
                [("share", "=", False), ("partner_id.email", "in", senders)], limit=1):
            senders = senders + list(email_re.findall(str(msg_dict.get("body") or "")))
        Partner = self.env["res.partner"]
        for index, attachment in enumerate(attachments):
            content = attachment[1]
            if isinstance(content, bytes):
                unlocked = Partner._bill_pdf_unlock(content, senders)
                if unlocked is not content:
                    # changed in place: the same list is posted to the new bill afterwards
                    attachments[index] = attachment._replace(content=unlocked)

    def _bill_unlock_attachments(self):
        """Before reading: protected PDFs of a draft are opened with the passwords of its supplier."""
        for move in self.filtered(lambda m: m.state == "draft" and m.partner_id):
            files = self.env["ir.attachment"].sudo().search(
                [("res_model", "=", "account.move"), ("res_id", "=", move.id), ("res_field", "=", False),
                 ("mimetype", "=", "application/pdf")])
            for attachment in files:
                raw = attachment.raw
                unlocked = self.env["res.partner"]._bill_pdf_unlock(raw, partner=move.partner_id)
                if unlocked != raw:
                    attachment.write({"raw": unlocked})
