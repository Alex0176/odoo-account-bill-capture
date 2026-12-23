# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging
import re

from odoo import Command, _, models

from ..engine import hospitality

_logger = logging.getLogger(__name__)

# the name of an existing account must fit the purpose, else the rule does not book on it
FITS = {
    "travel": r"fahrt|reise|travel",
    "telecom": r"telefon|internet|nachricht|kommunikation|telecom",
    "services": r"fremdleist|dienstleist|bezogene leist|services",
    "advertising": r"werb|advertis|marketing",
    "hospitality": r"bewirt|hospitality|entertain",
    "accommodation": r"n[aä]chtig|[uü]bernacht|tagesgeld|tages-|accommodation|overnight|per diem|lodging",
    "motor_club": r"pkw|kfz|fahrzeug|vehicle|\bcar\b|motor",
    "training": r"ausbildung|fortbildung|schulung|weiterbildung|training|education|vocational",
    "shipping": r"post|versand|porto|shipping|postage|courier",
    "official_fee": r"geb[uü]hr|abgabe|stempel|\bfees?\b|\bduty\b|\bduties\b",
}

ACCOMMODATION_NAME = "Tages- und Nächtigungsgelder Inland"
MOTOR_CLUB_NAME = "PKW-Betriebsaufwand"
SHIPPING_NAME = "Postgebühren, Versandkosten"
ADVERTISING_NAMES = {"domestic": "Werbeaufwand", "foreign": "Werbeaufwand Ausland (ohne Vst)"}
SERVICES_NAME = "Fremdleistungen"
TELECOM_NAME = "Telefon- und Internetgebühren"
TRAVEL_NAMES = {"domestic": "Aufwand für Fahrten Inland", "foreign": "Aufwand für Fahrten Ausland"}
TRAINING_NAME = "Aus- und Fortbildung"
OFFICIAL_FEE_NAME = "Gebühren und Abgaben (Behörden)"
NAMES = {20: "Bewirtungsaufwand (100 % abzugsfähig)", 10: "Bewirtungsaufwand (100 % abzugsfähig) 10%"}


class AccountMoveHospitality(models.Model):
    _inherit = "account.move"

    def _bill_ai_hospitality_account(self, line_data, partner, menu_lines=0):
        """The hospitality expense account for a meal or drinks line (20 % or 10 % tax), else empty.
        Looked up by code in the company, created once when it is missing."""
        Account = self.env["account.account"]
        company = self.company_id
        if not company.bill_hospitality:
            return Account
        text = line_data.get("description")
        if not (hospitality.is_hospitality(text, partner.name if partner else "")
                or (menu_lines >= 2 and hospitality.is_menu_text(text))):
            return Account
        rate = line_data.get("tax_rate")
        if rate is None or abs(rate - round(rate)) > 0.001 or int(round(rate)) not in NAMES:
            return Account
        rate = int(round(rate))
        code = ((company.bill_hospitality_code_20 if rate == 20 else company.bill_hospitality_code_10) or "").strip()
        if not code:
            return Account
        return self._bill_ai_account_by_code(code, NAMES[rate], rate, "hospitality")

    def _bill_ai_motor_club_line(self, line_data, supplier_name):
        """A line of a motor club bill without tax: vehicle account, the line stays without tax."""
        company = self.company_id
        rate = line_data.get("tax_rate")
        return bool(company.bill_motor_club and (company.bill_motor_club_code or "").strip()
                    and (rate is None or abs(rate) < 0.001) and hospitality.is_motor_club(supplier_name))

    def _bill_ai_motor_club_account(self, line_data, supplier_name):
        if not self._bill_ai_motor_club_line(line_data, supplier_name):
            return self.env["account.account"]
        return self._bill_ai_account_by_code(self.company_id.bill_motor_club_code.strip(), MOTOR_CLUB_NAME, 0, "motor_club")

    def _bill_ai_training_account(self, line_data, supplier_name, partner=None, training_bill=False):
        """Training account for a bill of a driving school: by the name of the supplier, by the supplier flag
        (*Bills are training*) or because a line of the bill is a driving lesson ... (then every line). The tax of
        the line stays as read."""
        company = self.company_id
        code = (company.bill_training_code or "").strip()
        if not (company.bill_training and code):
            return self.env["account.account"]
        if not (hospitality.is_training_supplier(supplier_name) or training_bill
                or (partner and partner.commercial_partner_id.bill_training_supplier)):
            return self.env["account.account"]
        rate = line_data.get("tax_rate")
        return self._bill_ai_account_by_code(code, TRAINING_NAME, int(round(rate)) if rate else 0, "training")

    def _bill_ai_shipping_account(self, line_data, supplier_name, product):
        """Postage account: every line of a carrier bill, and shipping cost lines (without a product) of other
        bills. A name that is ambiguous is not booked: a hint tells why."""
        company = self.company_id
        code = (company.bill_shipping_code or "").strip()
        if not (company.bill_shipping and code):
            return self.env["account.account"]
        kind = hospitality.carrier(supplier_name)
        if kind == "doubt":
            self._bill_ai_note_rule(_("Supplier name looks like a carrier but is ambiguous: not booked on postage"))
            return self.env["account.account"]
        if not (kind == "yes" or (not product and hospitality.is_shipping_text(line_data.get("description")))):
            return self.env["account.account"]
        rate = line_data.get("tax_rate")
        return self._bill_ai_account_by_code(code, SHIPPING_NAME, 0, "shipping")

    def _bill_ai_official_fee_line(self, line_data):
        """A fee of a public authority without purchase tax: the line stays without tax."""
        company = self.company_id
        rate = line_data.get("tax_rate")
        return bool(company.bill_official_fee and (company.bill_official_fee_code or "").strip()
                    and (rate is None or abs(rate) < 0.001)
                    and hospitality.is_official_fee(line_data.get("description")))

    def _bill_ai_official_fee_account(self, line_data):
        if not self._bill_ai_official_fee_line(line_data):
            return self.env["account.account"]
        return self._bill_ai_account_by_code(
            self.company_id.bill_official_fee_code.strip(), OFFICIAL_FEE_NAME, 0, "official_fee")

    def _bill_ai_note_rule(self, text):
        self.env.cr.__dict__.setdefault("bill_ai_rule_notes", []).append(text)

    def _bill_ai_take_rule_notes(self):
        return self.env.cr.__dict__.pop("bill_ai_rule_notes", [])

    def _bill_ai_services_account(self, line_data, partner, product):
        """Services account for a line without a product that is a service (text or AI kind) or belongs to a
        supplier flagged *Bills are services*; freight and shipping are not services. Last in line: the other
        rules go first."""
        company = self.company_id
        code = (company.bill_services_code or "").strip()
        if not (company.bill_services and code) or product:
            return self.env["account.account"]
        text = line_data.get("description")
        flagged = bool(partner and partner.commercial_partner_id.bill_services_supplier)
        service = hospitality.is_service_text(text) or (
            line_data.get("art") == "dienstleistung" and not hospitality.is_not_service_text(text))
        if not (flagged or service):
            return self.env["account.account"]
        return self._bill_ai_account_by_code(code, SERVICES_NAME, 0, "services", account_type="expense_direct_cost")

    def _bill_ai_vehicle_account(self, line_data, supplier_name, partner, product):
        """Vehicle account (the same as for the motor clubs) for lines about a car: PKW, tyres, wheel change,
        inspection ... or a tyre dealer / garage as supplier. Only lines without a product, the tax stays as read."""
        company = self.company_id
        code = (company.bill_motor_club_code or "").strip()
        if not (company.bill_motor_club and code) or product:
            return self.env["account.account"]
        flagged = bool(partner and partner.commercial_partner_id.bill_vehicle_supplier)
        if not (flagged or hospitality.is_vehicle_text(line_data.get("description"))
                or hospitality.is_vehicle_supplier(supplier_name)):
            return self.env["account.account"]
        return self._bill_ai_account_by_code(code, MOTOR_CLUB_NAME, 0, "motor_club")

    def _bill_ai_telecom_account(self, line_data, supplier_name, partner, product):
        """Telephone account for tariff lines or lines of a mobile/internet provider; a device (smartphone, router,
        accessories) stays as it is. Only lines without a product, the tax stays as read."""
        company = self.company_id
        code = (company.bill_telecom_code or "").strip()
        if not (company.bill_telecom and code) or product:
            return self.env["account.account"]
        text = line_data.get("description")
        if hospitality.is_telecom_device(text) and not hospitality.is_telecom_text(text):
            return self.env["account.account"]
        flagged = bool(partner and partner.commercial_partner_id.bill_telecom_supplier)
        kind = hospitality.telecom_supplier(supplier_name)
        if kind == "doubt" and not flagged and not hospitality.is_telecom_text(text):
            self._bill_ai_note_rule(_("Supplier name looks like a telephone provider but is ambiguous: not booked on telephone"))
            return self.env["account.account"]
        if not (flagged or kind == "yes" or hospitality.is_telecom_text(text)):
            return self.env["account.account"]
        return self._bill_ai_account_by_code(code, TELECOM_NAME, 0, "telecom")

    def _bill_ai_travel_kind(self, line_data, supplier_name, partner, product):
        """``"domestic"``, ``"foreign"`` or ``""`` for a ticket line (train, local transport, flight). A tax of
        10 % (or any tax) means a domestic trip; without tax the places of the line decide; unclear: nothing is
        booked and a hint is set."""
        company = self.company_id
        if not (company.bill_travel and (company.bill_travel_code or "").strip()) or product:
            return ""
        text = line_data.get("description")
        if not (hospitality.is_travel_text(text) or self._bill_ai_travel_flagged(partner, supplier_name)):
            return ""
        rate = line_data.get("tax_rate")
        if rate and abs(rate) > 0.001:
            return "domestic"
        place = hospitality.trip_place(text)
        if place:
            return place
        self._bill_ai_note_rule(_("Ticket: domestic or abroad is not clear, not booked on the travel accounts"))
        return ""

    def _bill_ai_travel_flagged(self, partner, supplier_name):
        return bool((partner and partner.commercial_partner_id.bill_travel_supplier)
                    or hospitality.is_travel_supplier(supplier_name))

    def _bill_ai_travel_account(self, kind):
        company = self.company_id
        if kind == "domestic":
            code = (company.bill_travel_code or "").strip()
        else:
            code = (company.bill_travel_code_foreign or "").strip()
        if not code:
            return self.env["account.account"]
        return self._bill_ai_account_by_code(code, TRAVEL_NAMES[kind], 10 if kind == "domestic" else 0, "travel")

    def _bill_ai_supplier_origin(self, partner):
        """``"domestic"`` for a supplier from Austria (country or ATU number), ``"foreign"`` for another country,
        ``""`` when nothing is known."""
        if not partner:
            return ""
        vat = (partner.vat or "").strip().upper()
        country = partner.country_id.code
        if country == "AT" or (not country and vat.startswith("ATU")):
            return "domestic"
        if country or vat:
            return "foreign"
        return ""

    def _bill_ai_advertising_account(self, line_data, partner):
        """Advertising account: domestic suppliers (tax as read) or foreign ones (without input tax). A foreign
        line with a tax rate above 0 is not changed: a hint says so."""
        company = self.company_id
        if not company.bill_advertising or not partner:
            return self.env["account.account"]
        by_flag = partner.commercial_partner_id.bill_advertising_supplier
        if not (by_flag or hospitality.is_advertising_text(line_data.get("description"))):
            return self.env["account.account"]
        origin = self._bill_ai_supplier_origin(partner)
        rate = line_data.get("tax_rate")
        if origin == "domestic":
            code, kind = company.bill_advertising_code, "domestic"
        elif origin == "foreign":
            if rate and abs(rate) > 0.001:
                self._bill_ai_note_rule(_("Advertising from abroad with a tax rate above 0: please check, not changed"))
                return self.env["account.account"]
            code, kind = company.bill_advertising_code_foreign, "foreign"
        else:
            self._bill_ai_note_rule(_("Advertising line: the country of the supplier is not known, not booked on the advertising account"))
            return self.env["account.account"]
        code = (code or "").strip()
        if not code:
            return self.env["account.account"]
        return self._bill_ai_account_by_code(code, ADVERTISING_NAMES[kind], 20 if kind == "domestic" else 0, "advertising")

    def _bill_ai_local_tax_line(self, line_data):
        """The local accommodation tax (Ortstaxe ...) without purchase tax: booked on the accommodation account
        and the line stays without tax."""
        company = self.company_id
        rate = line_data.get("tax_rate")
        return bool(company.bill_accommodation and (company.bill_accommodation_code or "").strip()
                    and (rate is None or abs(rate) < 0.001)
                    and hospitality.is_local_tax(line_data.get("description")))

    def _bill_ai_accommodation_account(self, line_data):
        """The accommodation account for an overnight stay line with 10 % tax and for the local tax
        without tax, else empty."""
        Account = self.env["account.account"]
        company = self.company_id
        code = (company.bill_accommodation_code or "").strip()
        if not company.bill_accommodation or not code:
            return Account
        if self._bill_ai_local_tax_line(line_data):
            return self._bill_ai_account_by_code(code, ACCOMMODATION_NAME, 10, "accommodation")
        rate = line_data.get("tax_rate")
        if rate is None or abs(rate - 10) > 0.001 or not hospitality.is_accommodation(line_data.get("description")):
            return Account
        return self._bill_ai_account_by_code(code, ACCOMMODATION_NAME, 10, "accommodation")

    def _bill_ai_chart_digits(self):
        """The usual length of the account codes of the company (the length of its chart), 0 when unknown."""
        cache = self.env.cr.__dict__.setdefault("bill_ai_chart_digits", {})
        company = self.company_id
        if company.id not in cache:
            self.env.cr.execute(
                "SELECT length(code_store ->> %s), count(*) FROM account_account WHERE code_store ? %s "
                "AND account_type LIKE 'expense%%' GROUP BY 1 ORDER BY 2 DESC LIMIT 1", [str(company.id), str(company.id)])
            row = self.env.cr.fetchone()
            cache[company.id] = row[0] if row and row[1] >= 10 else 0
        return cache[company.id]

    def _bill_ai_full_code(self, code):
        """The code of the rule in the length of the chart of the company: charts with 6 digits write 7651 as
        765100. A code that is already as long as the chart (or longer) stays as entered."""
        code = (code or "").strip()
        digits = self._bill_ai_chart_digits()
        return code.ljust(digits, "0") if digits and len(code) < digits else code

    def _bill_ai_account_by_code(self, code, name, rate, purpose, account_type="expense"):
        """The account of this code in the company: the exact code first, then the code in the length of the
        chart (7651 -> 765100) when only that exists; an archived one is taken back into use; else created
        (in the length of the chart) with the mandatory fields. The default tax only when it is clear."""
        company = self.company_id
        code = (code or "").strip()
        full = self._bill_ai_full_code(code)
        Account = self.env["account.account"].sudo().with_company(company).with_context(active_test=False)
        account = Account.browse()
        for candidate in dict.fromkeys([code, full]):
            account = Account.search([("code", "=", candidate), ("company_ids", "in", company.id)], limit=1)
            if account:
                code = candidate
                break
        else:
            code = full
        domain = [("code", "=", code), ("company_ids", "in", company.id)]
        if account and not self._bill_ai_name_fits(account, purpose):
            # a foreign account under this code: never book on it, tell the user
            self.env.cr.__dict__.setdefault("bill_ai_wrong_accounts", []).append((code, account.name or ""))
            return Account.browse()
        if account:
            if not account.active:
                account.active = True
                _logger.info("Account %s of company %s was archived and is used again", code, company.id)
                self._bill_ai_note_new_account(account)
            return account
        taxes = self.env["account.tax"]
        if rate:
            taxes, _problem = self._bill_ai_tax_for(rate, taxes)  # the clear one, else none
        values = {"code": code, "name": name, "account_type": account_type,
                  "company_ids": [Command.link(company.id)]}
        if taxes:
            values["tax_ids"] = [Command.set(taxes.ids)]
        try:
            with self.env.cr.savepoint():
                account = Account.create(values)
            _logger.info("Account %s created automatically for company %s", code, company.id)
            self._bill_ai_note_new_account(account)
        except Exception:  # noqa: BLE001 - created meanwhile by another reading: take that one
            account = Account.search(domain, limit=1)
            if not account:
                _logger.exception("Account %s could not be created", code)
        return account

    def _bill_ai_name_fits(self, account, purpose):
        """The name of the account in ANY language fits the purpose (charts name accounts in English, the
        company may have German names)."""
        self.env.cr.execute("SELECT name FROM account_account WHERE id = %s", [account.id])
        names = self.env.cr.fetchone()[0] or {}
        names = list(names.values()) if isinstance(names, dict) else [names]
        return any(re.search(FITS[purpose], n or "", re.I) for n in names)

    def _bill_ai_take_wrong_accounts(self):
        """The (code, name) of accounts a rule refused during this reading; the list is emptied."""
        return self.env.cr.__dict__.pop("bill_ai_wrong_accounts", [])

    def _bill_ai_note_new_account(self, account):
        """Remember accounts created or reactivated during this reading (hint on the line)."""
        self.env.cr.__dict__.setdefault("bill_ai_new_accounts", set()).add(account.id)
