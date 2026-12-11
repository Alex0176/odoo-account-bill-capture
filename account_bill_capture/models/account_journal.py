# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import models

# a scan or photo of a receipt; statement files (CAMT, CSV, OFX ...) are never touched
RECEIPT_TYPES = ("application/pdf", "image/jpeg", "image/png")
# cash box, bank account and credit card: where something has been paid, not where a bill is entered
PAYMENT_JOURNALS = ("cash", "bank", "credit")


class AccountJournal(models.Model):
    _inherit = "account.journal"

    def _bill_capture_target(self, attachment_ids):
        """Purchase journal for a receipt dropped on a cash, bank or credit card, else an empty recordset.

        Standard Odoo turns such a file into a journal entry without partner and lines, which can
        neither be read by the AI nor completed sensibly. The bill belongs into the purchase journal
        and is paid from that journal afterwards."""
        journal = self or self.browse(self.env.context.get("default_journal_id"))
        none = self.browse()
        if len(journal) != 1 or journal.type not in PAYMENT_JOURNALS:
            return none
        company = journal.company_id
        if company.bill_capture_mode == "off" or not company.bill_capture_cash_upload:
            return none
        if self.env.context.get("default_move_type", "entry") != "entry":
            return none
        attachments = self.env["ir.attachment"].browse(attachment_ids)
        if not attachments or any(a.mimetype not in RECEIPT_TYPES for a in attachments):
            return none
        return self.search([*self._check_company_domain(company), ("type", "=", "purchase")], limit=1)

    def _create_document_from_attachment(self, attachment_ids):
        target = self._bill_capture_target(attachment_ids)
        if target:
            self = target.with_context(default_move_type="in_invoice", default_journal_id=target.id)
        return super(AccountJournal, self)._create_document_from_attachment(attachment_ids)
