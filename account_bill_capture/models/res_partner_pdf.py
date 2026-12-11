# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import api, fields, models
from odoo.tools import email_split

from ..engine import pdfunlock

# a domain of these providers belongs to everybody: only the exact address counts
SHARED_DOMAINS = {
    "gmail.com", "googlemail.com", "outlook.com", "hotmail.com", "live.com", "live.at", "icloud.com",
    "yahoo.com", "gmx.at", "gmx.de", "gmx.net", "web.de", "aon.at", "a1.net", "chello.at", "proton.me",
}


class ResPartner(models.Model):
    _inherit = "res.partner"

    bill_pdf_passwords = fields.Text(
        string="PDF passwords", copy=False, groups="account.group_account_invoice",
        help="Passwords of the protected PDF bills of this supplier, one per line. A bill that arrives "
             "by e-mail from the supplier is stored without password, so that it can be opened and read.")
    bill_pdf_domains = fields.Char(
        string="Sender domains", copy=False, groups="account.group_account_invoice",
        help="Domains the protected bills come from, separated by commas. Empty: the domain of the "
             "e-mail address of this contact.")

    @api.model
    def _bill_pdf_passwords_for(self, senders=(), partner=None):
        """Passwords that may be tried for a mail from ``senders`` or a bill of ``partner``."""
        addresses = [a.lower() for s in senders or () for a in email_split(s or "")]
        found = []
        if partner:
            commercial = partner.sudo().commercial_partner_id
            found += [p for p in (partner.sudo() | commercial) if p.bill_pdf_passwords]
        if addresses:
            for record in self.sudo().search([("bill_pdf_passwords", "!=", False)]):
                wanted = [d.strip().lower().lstrip("@") for d in (record.bill_pdf_domains or "").split(",")
                          if d.strip()]
                own = [a.lower() for a in email_split(record.email or "")]
                for address in addresses:
                    domain = address.rsplit("@", 1)[-1]
                    if wanted:
                        match = any(domain == d or domain.endswith("." + d) for d in wanted)
                    else:
                        match = any(address == o if o.rsplit("@", 1)[-1] in SHARED_DOMAINS
                                    else domain == o.rsplit("@", 1)[-1] for o in own)
                    if match:
                        found.append(record)
                        break
        passwords = []
        for record in found:
            for line in (record.bill_pdf_passwords or "").splitlines():
                if line.strip() and line.strip() not in passwords:
                    passwords.append(line.strip())
        return passwords

    @api.model
    def _bill_pdf_unlock(self, data, senders=(), partner=None):
        """``data`` without password when a stored password fits, else unchanged."""
        if not data or data[:4] != b"%PDF" or b"/Encrypt" not in data:
            return data
        return pdfunlock.unlock(data, self._bill_pdf_passwords_for(senders, partner)) or data
