# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo.tests.common import tagged

from ..engine import hospitality
from .common import BillCase, answer


def line(text, rate=10, price=50.0):
    return {"description": text, "item_number": None, "quantity": 1, "unit": None,
            "unit_price_net": price, "discount_percent": 0, "tax_rate": rate, "art": "dienstleistung"}


@tagged("post_install", "-at_install")
class TestHospitality(BillCase):

    def read(self, *lines):
        move = self.new_bill(partner=self.supplier)
        total = sum(l["unit_price_net"] * (1 + l["tax_rate"] / 100) for l in lines)
        self.read_bill(move, answer(lines=list(lines), total_net=sum(l["unit_price_net"] for l in lines),
                                    total_tax=0.0, total_gross=round(total, 2)))
        return move

    def accounts(self, move):
        return {l.name: l.account_id.code for l in move.invoice_line_ids}

    def test_keywords(self):
        self.assertTrue(hospitality.is_hospitality("Abendessen 2 Personen"))
        self.assertTrue(hospitality.is_hospitality("Getränke"))
        self.assertTrue(hospitality.is_hospitality("Tagesmenü"))
        self.assertTrue(hospitality.is_hospitality("Pauschale", "Gasthof Muster"))
        self.assertFalse(hospitality.is_hospitality("Übernachtung mit Frühstück"))
        self.assertFalse(hospitality.is_hospitality("Ortstaxe", "Gasthof Muster"))
        self.assertFalse(hospitality.is_hospitality("Schraube M6"))
        self.assertFalse(hospitality.is_hospitality("Essenz"))

    def test_off_by_default(self):
        self.assertFalse(self.company.bill_hospitality)
        move = self.read(line("Abendessen"))
        self.assertNotIn("7651", self.accounts(move).values())

    def test_missing_accounts_are_created_once(self):
        self.company.bill_hospitality = True
        tax20 = self.tax(20)
        self.company.account_purchase_tax_id = tax20
        Account = self.env["account.account"]
        for code in ("7650", "7651"):
            Account.search([("code", "=", code), ("company_ids", "in", self.company.id)]).unlink()
        move = self.read(line("Abendessen", 10), line("Mittagessen Getränke", 20))
        codes = self.accounts(move)
        self.assertEqual(codes["Abendessen"], "7651")
        self.assertEqual(codes["Mittagessen Getränke"], "7650")
        made = Account.search([("code", "in", ("7650", "7651")), ("company_ids", "in", self.company.id)])
        self.assertEqual(len(made), 2)
        self.assertEqual(set(made.mapped("account_type")), {"expense"})
        self.assertEqual(made.filtered(lambda a: a.code == "7650").tax_ids, tax20)   # the clear default tax
        self.read(line("Abendessen", 10))          # a second run creates nothing new
        again = Account.search([("code", "in", ("7650", "7651")), ("company_ids", "in", self.company.id)])
        self.assertEqual(again, made)

    def test_existing_account_is_used_and_only_meals(self):
        self.company.bill_hospitality = True
        self.tax(20), self.tax(10)
        existing = self.expense_account("7651")
        move = self.read(line("Abendessen", 10), line("Übernachtung", 10), line("Ortstaxe", 0, 5.0))
        codes = self.accounts(move)
        self.assertEqual(codes["Abendessen"], "7651")
        self.assertEqual(move.invoice_line_ids.filtered(lambda l: l.name == "Abendessen").account_id, existing)
        self.assertNotIn(codes["Übernachtung"], ("7650", "7651"))
        self.assertNotIn(codes["Ortstaxe"], ("7650", "7651"))


@tagged("post_install", "-at_install")
class TestAccommodation(BillCase):

    def read(self, *lines):
        move = self.new_bill(partner=self.supplier)
        total = sum(l["unit_price_net"] * (1 + l["tax_rate"] / 100) for l in lines)
        self.read_bill(move, answer(lines=list(lines), total_net=sum(l["unit_price_net"] for l in lines),
                                    total_tax=0.0, total_gross=round(total, 2)))
        return {l.name: l.account_id.code for l in move.invoice_line_ids}

    def test_keywords(self):
        for text in ("Übernachtung", "2 Nächtigungen", "Doppelzimmer", "Zimmer 12", "Logis", "Beherbergung"):
            self.assertTrue(hospitality.is_accommodation(text), text)
        for text in ("Ortstaxe", "Nächtigungsabgabe", "Tourismusabgabe", "Abendessen", "Zimmerservice Taxe"):
            self.assertFalse(hospitality.is_accommodation(text), text)
        for text in ("Ortstaxe", "Nächtigungsabgabe 2 Nächte", "Tourismusabgabe", "Kurtaxe"):
            self.assertTrue(hospitality.is_local_tax(text), text)
        self.assertFalse(hospitality.is_local_tax("Übernachtung"))

    def test_off_by_default_and_rate_ten_only(self):
        self.assertFalse(self.company.bill_accommodation)
        self.tax(10), self.tax(20)
        self.assertNotEqual(self.read(line("Übernachtung", 10))["Übernachtung"], "7360")
        self.company.bill_accommodation = True
        codes = self.read(line("Übernachtung", 10), line("Zimmer extra", 20), line("Ortstaxe", 0, 5.0))
        self.assertEqual(codes["Übernachtung"], "7360")
        self.assertNotEqual(codes["Zimmer extra"], "7360")      # only 10 %
        self.assertEqual(codes["Ortstaxe"], "7360")             # the local tax goes there too, without tax

    def test_created_once_and_beats_history(self):
        self.company.bill_accommodation = True
        self.tax(10)
        Account = self.env["account.account"]
        Account.search([("code", "=", "7360"), ("company_ids", "in", self.company.id)]).unlink()
        self.post_history(self.supplier, "Übernachtung alt", account=self.expense_account("5010"))
        self.assertEqual(self.read(line("Übernachtung", 10))["Übernachtung"], "7360")
        self.read(line("Übernachtung", 10))
        made = Account.search([("code", "=", "7360"), ("company_ids", "in", self.company.id)])
        self.assertEqual(len(made), 1)
        self.assertEqual(made.account_type, "expense")

    def test_overnight_with_breakfast_is_accommodation_not_hospitality(self):
        self.company.write({"bill_accommodation": True, "bill_hospitality": True})
        self.tax(10)
        codes = self.read(line("Übernachtung mit Frühstück", 10))
        self.assertEqual(codes["Übernachtung mit Frühstück"], "7360")

    def test_local_tax_stays_without_tax_and_total_unchanged(self):
        self.company.bill_accommodation = True
        tax10 = self.tax(10)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 10),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax10.id)]).active = False
        account = self.expense_account("7360")
        account.tax_ids = tax10                      # the account proposes 10 % by default
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(
            lines=[line("Übernachtung", 10, 100.0), line("Ortstaxe", 0, 5.0)],
            total_net=105.0, total_tax=10.0, total_gross=115.0))
        stay = move.invoice_line_ids.filtered(lambda l: l.name == "Übernachtung")
        local = move.invoice_line_ids.filtered(lambda l: l.name == "Ortstaxe")
        self.assertEqual(local.account_id, account)
        self.assertFalse(local.tax_ids)              # no tax came back with the account
        self.assertEqual(stay.tax_ids, tax10)
        self.assertEqual(move.amount_total, 115.0)
        self.assertEqual(move.amount_tax, 10.0)
        self.assertFalse(move.bill_ai_tax_unclear)
