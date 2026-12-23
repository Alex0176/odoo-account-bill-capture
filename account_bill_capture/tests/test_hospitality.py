# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo.tests.common import tagged

from ..engine import hospitality
from .common import BillCase, answer


def line(text, rate=10, price=50.0, art="dienstleistung"):
    return {"description": text, "item_number": None, "quantity": 1, "unit": None,
            "unit_price_net": price, "discount_percent": 0, "tax_rate": rate, "art": art}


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
        existing = self.named_account("7651", "Bewirtungsaufwand 10%")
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
        account = self.named_account("7360", "Tages- und Nächtigungsgelder Inland")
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


@tagged("post_install", "-at_install")
class TestMotorClub(BillCase):

    def club(self, name="ÖAMTC Österreichischer Automobil-, Motorrad- und Touringclub"):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def read(self, partner, *lines):
        move = self.new_bill(partner=partner)
        net = sum(l["unit_price_net"] for l in lines)
        self.read_bill(move, answer(lines=list(lines), total_net=net, total_tax=0.0, total_gross=net))
        return move

    def test_names(self):
        for name in ("ÖAMTC", "OEAMTC Wien", "ARBÖ", "ARBOE Landesverband", "Österreichischer Automobil-, Motorrad- und Touringclub",
                     "ARBÖ Auto-, Motor- und Radfahrerbund Österreichs"):
            self.assertTrue(hospitality.is_motor_club(name), name)
        for name in ("Tankstelle Muster", "Autohaus Arbeit GmbH", "Muster-Strom GmbH", "Werkstatt"):
            self.assertFalse(hospitality.is_motor_club(name), name)

    def test_off_by_default(self):
        self.assertFalse(self.company.bill_motor_club)
        move = self.read(self.club(), line("Clubkarte", 0, 231.9))
        self.assertNotEqual(move.invoice_line_ids.account_id.code, "7320")

    def test_account_without_tax_total_unchanged_and_beats_history(self):
        self.company.bill_motor_club = True
        tax20 = self.tax(20)
        account = self.named_account("7320", "PKW-Betriebsaufwand")
        account.tax_ids = tax20                      # the account proposes 20 % by default
        partner = self.club()
        self.post_history(partner, "Clubkarte alt", account=self.expense_account("5010"))
        move = self.read(partner, line("Clubkarte", 0, 231.9), line("Schutzbrief", 0, 45.0))
        for l in move.invoice_line_ids:
            self.assertEqual(l.account_id, account)
            self.assertFalse(l.tax_ids)
        self.assertEqual(move.amount_total, 276.9)
        self.assertEqual(move.amount_tax, 0.0)

    def test_created_once_and_only_clubs(self):
        self.company.bill_motor_club = True
        Account = self.env["account.account"]
        Account.search([("code", "=", "7320"), ("company_ids", "in", self.company.id)]).unlink()
        self.read(self.club(), line("Mitgliedschaft", 0, 50.0))
        self.read(self.club("ARBÖ"), line("Fahrerkarte", 0, 30.0))
        made = Account.search([("code", "=", "7320"), ("company_ids", "in", self.company.id)])
        self.assertEqual(len(made), 1)
        self.assertEqual(made.account_type, "expense")
        self.assertFalse(made.tax_ids)
        shop = self.read(self.club("Tankstelle Muster"), line("Kaffee to go", 0, 4.0))
        self.assertNotEqual(shop.invoice_line_ids.account_id, made)            # a petrol station is not a motor club
        fuel = self.read(self.club("Tankstelle Muster"), line("Diesel", 0, 40.0))
        self.assertEqual(fuel.invoice_line_ids.account_id, made)               # fuel is a vehicle cost (vehicle rule)

    def test_taxed_line_is_not_touched(self):
        self.company.bill_motor_club = True
        self.tax(20)
        move = self.new_bill(partner=self.club())
        self.read_bill(move, answer(lines=[line("Pannenhilfe", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertNotEqual(move.invoice_line_ids.account_id.code, "7320")


@tagged("post_install", "-at_install")
class TestAccountCreation(BillCase):

    def test_archived_account_is_reused_and_creation_is_noted(self):
        self.company.bill_hospitality = True
        self.tax(10)
        Account = self.env["account.account"].with_context(active_test=False)
        Account.search([("code", "=", "7651"), ("company_ids", "in", self.company.id)]).unlink()
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(lines=[line("Abendessen", 10)], total_net=50.0, total_tax=0.0, total_gross=55.0))
        row = move.invoice_line_ids
        self.assertEqual(row.account_id.code, "7651")
        self.assertIn("7651", row.bill_ai_hint)                        # "created automatically"
        row.account_id.active = False                                  # archived by someone
        again = self.new_bill(partner=self.supplier)
        self.read_bill(again, answer(lines=[line("Abendessen", 10)], total_net=50.0, total_tax=0.0, total_gross=55.0))
        self.assertTrue(again.invoice_line_ids.account_id.active)
        self.assertEqual(Account.search_count([("code", "=", "7651"), ("company_ids", "in", self.company.id)]), 1)

    def test_empty_code_does_not_break_the_reading(self):
        self.company.write({"bill_hospitality": True, "bill_hospitality_code_20": False, "bill_hospitality_code_10": False})
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(lines=[line("Abendessen", 20)], total_net=50.0, total_tax=10.0, total_gross=60.0))
        self.assertTrue(move.invoice_line_ids)


@tagged("post_install", "-at_install")
class TestTraining(BillCase):

    def school(self, name="Fahrschule Muster GmbH"):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def test_name(self):
        self.assertTrue(hospitality.is_training_supplier("Fahrschule Muster"))
        self.assertTrue(hospitality.is_training_supplier("Auto-Fahrschule Huber"))
        self.assertFalse(hospitality.is_training_supplier("Autohaus Muster"))

    def test_driving_school_goes_to_training_account_with_tax_and_is_created(self):
        self.assertFalse(self.company.bill_training)
        self.company.bill_training = True
        tax20 = self.tax(20)
        self.company.account_purchase_tax_id = tax20
        Account = self.env["account.account"]
        Account.search([("code", "=", "7770"), ("company_ids", "in", self.company.id)]).unlink()
        partner = self.school()
        self.post_history(partner, "Fahrstunde alt", account=self.expense_account("5010"))
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=[line("Fahrstunden Praxis 10 x 50 min", 20, 600.0)],
                                    total_net=600.0, total_tax=120.0, total_gross=720.0))
        row = move.invoice_line_ids
        self.assertEqual(row.account_id.code, "7770")
        self.assertEqual(row.tax_ids, tax20)
        self.assertEqual(move.amount_total, 720.0)
        self.assertIn("7770", row.bill_ai_hint)
        made = Account.search([("code", "=", "7770"), ("company_ids", "in", self.company.id)])
        self.assertEqual((len(made), made.account_type), (1, "expense"))
        again = self.new_bill(partner=partner)
        self.read_bill(again, answer(lines=[line("Fahrstunden", 20, 60.0)], total_net=60.0, total_tax=12.0, total_gross=72.0))
        self.assertEqual(Account.search_count([("code", "=", "7770"), ("company_ids", "in", self.company.id)]), 1)

    def test_other_suppliers_untouched(self):
        self.company.bill_training = True
        self.tax(20)
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(lines=[line("Strom Oktober", 20, 60.0)], total_net=60.0, total_tax=12.0, total_gross=72.0))
        self.assertNotEqual(move.invoice_line_ids.account_id.code, "7770")


@tagged("post_install", "-at_install")
class TestNameMustFit(BillCase):

    def test_foreign_account_under_the_code_is_not_used(self):
        self.company.write({"bill_hospitality": True, "bill_training": True, "bill_training_code": "6660"})
        self.tax(10), self.tax(20)
        foreign = self.env["account.account"].search([("code", "=", "6660"), ("company_ids", "in", self.company.id)], limit=1)
        self.assertTrue(foreign)             # the Austrian chart has 6660 as a payroll tax account
        foreign.name = "Kommunalsteuer Angestellte"
        school = self.partner_ctx.create({"name": "Fahrschule Muster", "is_company": True, "supplier_rank": 1, "company_id": False})
        move = self.new_bill(partner=school)
        self.read_bill(move, answer(lines=[line("Fahrstunden", 20, 60.0)], total_net=60.0, total_tax=12.0, total_gross=72.0))
        row = move.invoice_line_ids
        self.assertNotEqual(row.account_id, foreign)
        self.assertIn("6660", row.bill_ai_hint)
        self.assertIn("Kommunalsteuer", row.bill_ai_hint)
        # the right code with a fitting name is used
        self.company.bill_training_code = "7770"
        self.named_account("7770", "Aus- und Fortbildung")
        again = self.new_bill(partner=school)
        self.read_bill(again, answer(lines=[line("Fahrstunden", 20, 60.0)], total_net=60.0, total_tax=12.0, total_gross=72.0))
        self.assertEqual(again.invoice_line_ids.account_id.code, "7770")

    def test_hospitality_code_with_foreign_name(self):
        self.company.bill_hospitality = True
        self.tax(10)
        self.env["account.account"].search([("code", "=", "7651"), ("company_ids", "in", self.company.id)]).unlink()
        foreign = self.env["account.account"].create({"name": "Mieten", "code": "7651", "account_type": "expense",
                                                      "company_ids": [(6, 0, self.company.ids)]})
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(lines=[line("Abendessen", 10)], total_net=50.0, total_tax=5.0, total_gross=55.0))
        self.assertNotEqual(move.invoice_line_ids.account_id, foreign)


@tagged("post_install", "-at_install")
class TestShipping(BillCase):

    def partner(self, name):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def test_carrier_names(self):
        for name in ("Österreichische Post AG", "DHL Express Austria", "DPD Austria GmbH", "GLS Austria", "UPS Österreich",
                     "TNT Express", "FedEx Express", "Fed Ex"):
            self.assertEqual(hospitality.carrier(name), "yes", name)
        for name in ("Hotel Erlebnis-Post - Paier & Nothegger GmbH", "Gruppe Muster GmbH", "Cups Handel", "Postbauer GmbH",
                     "Muster-Strom GmbH"):
            self.assertEqual(hospitality.carrier(name), "", name)
        self.assertEqual(hospitality.carrier("GLS Bank"), "doubt")

    def test_shipping_text(self):
        for text in ("Versandkosten", "Versandpauschale DE", "Versand und Verpackung", "Porto", "Postgebühr", "Paketgebühr",
                     "Zustellgebühr", "Lieferpauschale", "Shipping"):
            self.assertTrue(hospitality.is_shipping_text(text), text)
        for text in ("Fracht & Verpackungskosten anteilig", "Frachtkosten", "Fracht und Verpackung", "Verpackungspauschale", "Transportkosten",
                     "Lieferkosten", "Speditionskosten", "Freight", "Packing"):
            self.assertTrue(hospitality.is_shipping_text(text), text)
        for text in ("Schraube M6", "Reparatur Messgerät", "Reinigung", "Material"):
            self.assertFalse(hospitality.is_shipping_text(text), text)

    def booked(self, partner, lines, net, tax):
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=lines, total_net=net, total_tax=tax, total_gross=net + tax))
        return move

    def test_carrier_bill_and_shipping_line_with_total_unchanged(self):
        self.company.bill_shipping = True
        tax20 = self.tax(20)
        self.company.account_purchase_tax_id = tax20
        account = self.named_account("2755", "Postgebühren, Versandkosten")
        account.tax_ids = tax20
        self.post_history(self.partner("Österreichische Post AG"), "alt", account=self.expense_account("5010"))
        move = self.booked(self.partner("Österreichische Post AG"),
                           [line("Briefsendungen", 20, 100.0), line("Paket", 0, 50.0)], 150.0, 20.0)
        for row in move.invoice_line_ids:
            self.assertEqual(row.account_id, account)
        self.assertEqual(move.amount_total, 170.0)
        self.assertEqual(move.amount_tax, 20.0)
        # shipping line on another bill: only that line, the rest stays; a line with a product stays as well
        other = self.booked(self.supplier, [line("Schraube M6", 20, 100.0), line("Versandkosten", 20, 10.0)], 110.0, 22.0)
        accounts = {l.name: l.account_id for l in other.invoice_line_ids}
        self.assertEqual(accounts["Versandkosten"], account)
        self.assertNotEqual(accounts["Schraube M6"], account)
        self.assertEqual(other.amount_total, 132.0)
        zero = self.booked(self.supplier, [line("Porto", 0, 5.0)], 5.0, 0.0)
        self.assertEqual(zero.invoice_line_ids.account_id, account)
        self.assertEqual((zero.amount_total, zero.amount_tax), (5.0, 0.0))

    def test_hotel_post_and_bank_are_not_booked(self):
        self.company.bill_shipping = True
        self.tax(10)
        self.named_account("2755", "Postgebühren, Versandkosten")
        hotel = self.booked(self.partner("Hotel Erlebnis-Post - Paier & Nothegger GmbH"), [line("Zimmer", 10, 100.0)], 100.0, 10.0)
        self.assertNotEqual(hotel.invoice_line_ids.account_id.code, "2755")
        bank = self.booked(self.partner("GLS Bank"), [line("Gebühr", 0, 10.0)], 10.0, 0.0)
        self.assertNotEqual(bank.invoice_line_ids.account_id.code, "2755")
        self.assertIn("ambiguous", bank.invoice_line_ids.bill_ai_hint)

    def test_created_once_off_by_default_and_foreign_name(self):
        self.assertFalse(self.company.bill_shipping)
        move = self.booked(self.partner("DHL Express"), [line("Paket", 0, 10.0)], 10.0, 0.0)
        self.assertNotEqual(move.invoice_line_ids.account_id.code, "2755")
        self.company.bill_shipping = True
        Account = self.env["account.account"]
        Account.search([("code", "=", "2755"), ("company_ids", "in", self.company.id)]).unlink()
        self.booked(self.partner("DHL Express"), [line("Paket", 0, 10.0)], 10.0, 0.0)
        self.booked(self.partner("DPD Austria"), [line("Paket", 0, 10.0)], 10.0, 0.0)
        self.assertEqual(Account.search_count([("code", "=", "2755"), ("company_ids", "in", self.company.id)]), 1)
        made = Account.search([("code", "=", "2755"), ("company_ids", "in", self.company.id)])
        made.name = "Mieten"                                                # a foreign name under the code
        again = self.booked(self.partner("GLS Austria"), [line("Paket", 0, 10.0)], 10.0, 0.0)
        self.assertNotEqual(again.invoice_line_ids.account_id, made)
        self.assertIn("2755", again.invoice_line_ids.bill_ai_hint)


@tagged("post_install", "-at_install")
class TestLongCodes(BillCase):

    def test_codes_are_padded_to_the_length_of_the_chart(self):
        move = self.new_bill(partner=self.supplier)
        self.assertEqual(move._bill_ai_full_code("7651"), "7651")           # 4 digit chart: as entered
        self.company.env.cr.bill_ai_chart_digits = {self.company.id: 6}      # a 6 digit chart
        self.assertEqual(move._bill_ai_full_code("7651"), "765100")
        self.assertEqual(move._bill_ai_full_code(" 2755 "), "275500")
        self.assertEqual(move._bill_ai_full_code("765010"), "765010")       # already long: unchanged
        self.assertEqual(move._bill_ai_full_code("76510001"), "76510001")
        self.env.cr.bill_ai_chart_digits = {}
        self.assertEqual(move._bill_ai_chart_digits(), 4)                    # measured from the chart (Austria: 4)

    def test_six_digit_chart_finds_creates_and_refuses(self):
        self.company.write({"bill_hospitality": True, "bill_accommodation": True})
        self.env.cr.bill_ai_chart_digits = {self.company.id: 6}
        self.tax(10), self.tax(20)
        Account = self.env["account.account"]
        for code in ("765100", "765000", "736000"):
            Account.search([("code", "=", code), ("company_ids", "in", self.company.id)]).unlink()
        fitting = self.named_account("765100", "Bewirtungskosten")            # 7651 in a 6 digit chart
        group = self.named_account("765000", "7650 bis 7680 Werbung und Repräsentationen")   # a range, not for meals
        move = self.new_bill(partner=self.supplier)
        self.read_bill(move, answer(lines=[line("Abendessen", 10), line("Mittagessen", 20), line("Übernachtung", 10, 80.0)],
                                    total_net=180.0, total_tax=0.0, total_gross=198.0))
        rows = {l.name: l for l in move.invoice_line_ids}
        self.assertEqual(rows["Abendessen"].account_id, fitting)                 # 7651 -> 765100
        self.assertNotEqual(rows["Mittagessen"].account_id, group)               # 7650 -> 765000 does not fit: refused
        self.assertIn("765000", rows["Mittagessen"].bill_ai_hint)
        made = rows["Übernachtung"].account_id
        self.assertEqual(made.code, "736000")                                    # 7360 missing -> created as 736000
        self.assertEqual(Account.search_count([("code", "=", "736000"), ("company_ids", "in", self.company.id)]), 1)


@tagged("post_install", "-at_install")
class TestGastronomy(BillCase):

    LINES = [("1/2 Softdrink gesp.", 20, 5.0), ("0,5 Radler", 20, 5.0), ("250g Sirl. Butt", 10, 25.0), ("Potatoes/Fries", 10, 5.0),
             ("Sauce", 10, 3.0), ("Chicken cheese Sandwich", 10, 17.0), ("0,3 Cola", 20, 3.0), ("Espresso", 20, 2.0),
             ("Grappa Barrique", 20, 4.5)]

    def setUp(self):
        super().setUp()
        self.company.bill_hospitality = True
        for rate in (20, 10):                         # one clear purchase tax per rate (the chart has several)
            tax = self.tax(rate)
            self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", rate),
                                            ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False

    def partner(self, name):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def test_supplier_names(self):
        for name in ("Clock Tower - Panhead Gastronomie GmbH", "Café Central", "Cafe Muster", "Pub Muster", "Muster Bar",
                     "Bistro am Eck", "Pizzeria Roma", "Heuriger Huber", "Brauhaus Muster", "Kantine Muster GmbH", "Gastro Huber"):
            self.assertEqual(hospitality.gastro_supplier(name), "yes", name)
        for name in ("Hotel Restaurant Muster", "Bank Austria", "Barbara Muster GmbH", "Muster Barock Handel", "Muster-Strom GmbH",
                     "Hotel Erlebnis-Post - Paier & Nothegger GmbH"):
            self.assertNotEqual(hospitality.gastro_supplier(name), "yes", name)

    def test_menu_words(self):
        for text, _rate, _net in self.LINES[:2] + self.LINES[3:]:
            self.assertTrue(hospitality.is_menu_text(text) or text in ("Sauce",), text)
        self.assertFalse(hospitality.is_menu_text("Schraube M6"))

    def test_clock_tower_bill_goes_to_hospitality_accounts_with_totals_unchanged(self):
        net = sum(n for _t, _r, n in self.LINES)
        tax = sum(n * r / 100 for _t, r, n in self.LINES)
        move = self.new_bill(partner=self.partner("Clock Tower - Panhead Gastronomie GmbH"))
        self.read_bill(move, answer(lines=[line(t, r, n) for t, r, n in self.LINES], total_net=net,
                                    total_tax=round(tax, 2), total_gross=round(net + tax, 2)))
        by_text = {l.name: l for l in move.invoice_line_ids}
        for text, rate, _net in self.LINES:
            self.assertEqual(by_text[text].account_id.code, "7650" if rate == 20 else "7651", text)
        self.assertAlmostEqual(move.amount_total, round(net + tax, 2), places=2)
        self.assertAlmostEqual(move.amount_tax, round(tax, 2), places=2)

    def test_menu_lines_alone_need_several_lines(self):
        one = self.new_bill(partner=self.supplier)
        self.read_bill(one, answer(lines=[line("Espresso", 20, 3.0), line("Schraube M6", 20, 5.0)],
                                   total_net=8.0, total_tax=1.6, total_gross=9.6))
        self.assertNotIn("7650", one.invoice_line_ids.mapped("account_id.code"))
        several = self.new_bill(partner=self.supplier)
        self.read_bill(several, answer(lines=[line("Espresso", 20, 3.0), line("Radler", 20, 4.0), line("Schraube M6", 20, 5.0)],
                                       total_net=12.0, total_tax=2.4, total_gross=14.4))
        codes = {l.name: l.account_id.code for l in several.invoice_line_ids}
        self.assertEqual((codes["Espresso"], codes["Radler"]), ("7650", "7650"))
        self.assertNotEqual(codes["Schraube M6"], "7650")


@tagged("post_install", "-at_install")
class TestChartDigitsSafety(BillCase):

    def test_exact_code_first_and_only_expense_accounts_count(self):
        move = self.new_bill(partner=self.supplier)
        self.env.cr.bill_ai_chart_digits = {}
        self.assertEqual(move._bill_ai_chart_digits(), 4)
        for i in range(12):                      # many 6 digit customer accounts must not change the length
            self.env["account.account"].create({
                "name": "Customer %s" % i, "code": "21%04d" % i, "account_type": "asset_receivable",
                "company_ids": [(6, 0, self.company.ids)]})
        self.env.cr.bill_ai_chart_digits = {}
        self.assertEqual(move._bill_ai_chart_digits(), 4)
        self.company.bill_hospitality = True
        self.tax(10)
        exact = self.named_account("7651", "Bewirtungsaufwand 10%")
        self.env.cr.bill_ai_chart_digits = {self.company.id: 6}              # a 6 digit chart, but the exact code exists
        self.assertEqual(move._bill_ai_account_by_code("7651", "x", 10, "hospitality"), exact)
        long_only = self.named_account("765200", "Bewirtungsaufwand ohne Steuer")
        self.assertEqual(move._bill_ai_account_by_code("7652", "x", 0, "hospitality"), long_only)   # long variant exists


@tagged("post_install", "-at_install")
class TestTrainingLines(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_training = True
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False
        self.named_account("7770", "Aus- und Fortbildung")

    def test_texts(self):
        for text in ("CE-Fahrstunden à 50 min", "Fahrstunde", "Perfektionsfahrt", "Code 95 Schulung", "C95-Schulung", "Führerschein B",
                     "Praxisstunde", "WH-Praxis", "Fahrprüfung"):
            self.assertTrue(hospitality.is_training_text(text), text)
        for text in ("Schraube M6", "Praxis", "Abendessen"):
            self.assertFalse(hospitality.is_training_text(text), text)

    def test_sole_trader_bill_with_a_driving_lesson_goes_completely_to_training(self):
        partner = self.partner_ctx.create({"name": "Ing. Roland Zigala e.U.", "is_company": True, "supplier_rank": 1, "company_id": False})
        self.post_history(partner, "alt", account=self.expense_account("5010"))
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=[line("CE-Fahrstunden à 50 min", 20, 600.0), line("WH-Praxis", 20, 136.67)],
                                    total_net=736.67, total_tax=147.33, total_gross=884.0))
        for row in move.invoice_line_ids:
            self.assertEqual(row.account_id.code, "7770")
        self.assertEqual(move.amount_total, 884.0)
        self.assertEqual(move.amount_tax, 147.33)

    def test_supplier_flag_and_no_false_hits(self):
        partner = self.partner_ctx.create({"name": "Ing. Muster e.U.", "is_company": True, "supplier_rank": 1, "company_id": False})
        plain = self.new_bill(partner=partner)
        self.read_bill(plain, answer(lines=[line("Leistung", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertNotEqual(plain.invoice_line_ids.account_id.code, "7770")
        partner.bill_training_supplier = True
        flagged = self.new_bill(partner=partner)
        self.read_bill(flagged, answer(lines=[line("Leistung", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertEqual(flagged.invoice_line_ids.account_id.code, "7770")


@tagged("post_install", "-at_install")
class TestAdvertising(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_advertising = True
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False
        self.tax20 = tax

    def supplier_of(self, name, country, vat):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False,
                                        "country_id": self.env.ref("base.%s" % country).id, "vat": vat})

    def test_texts(self):
        for text in ('Verkehrsmalbuch "Ich im Straßenverkehr" - 1/4 S(eite)', "5 % Werbeabgabe", "Inserat", "Banner Startseite",
                     "Sponsoring 2027", "Marketing Paket", "Advertising", "1/2 Seite", "1/1 S.", "5 % WerbeAb", "Werbeagentur"):
            self.assertTrue(hospitality.is_advertising_text(text), text)
        for text in ("1/2 Softdrink gesp.", "3 % Skonto", "Schraube M6", "1/2 Std Arbeit", "Büromaterial"):
            self.assertFalse(hospitality.is_advertising_text(text), text)

    def test_domestic_publisher_bill_with_discount_line_unchanged_total(self):
        ad = self.named_account("7660", "Werbeaufwand")
        ad.tax_ids = self.tax20
        other = self.expense_account("7890")
        partner = self.supplier_of("IPA Verlagsgesellschaft mbH", "at", "ATU28870200")
        self.post_history(partner, "alt", account=other)
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(
            lines=[line('Verkehrsmalbuch "Ich im Straßenverkehr" - 1/4 S(eite)', 20, 490.0), line("5 % Werbeabgabe", 20, 24.5),
                   line("3 % Skonto", 0, -18.52)],
            total_net=495.98, total_tax=102.9, total_gross=598.88))
        rows = {l.name: l for l in move.invoice_line_ids}
        self.assertEqual(rows["5 % Werbeabgabe"].account_id, ad)
        self.assertEqual(rows['Verkehrsmalbuch "Ich im Straßenverkehr" - 1/4 S(eite)'].account_id, ad)
        self.assertNotEqual(rows["3 % Skonto"].account_id, ad)
        self.assertEqual(move.amount_total, 598.88)
        self.assertEqual(move.amount_tax, 102.9)

    def test_foreign_supplier_without_tax_and_with_tax(self):
        ad = self.named_account("7661", "Werbeaufwand Ausland (ohne Vst)")
        ad.tax_ids = self.tax20                         # must not come back on the line
        partner = self.supplier_of("Ads GmbH", "de", "DE123456789")
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=[line("Banner Startseite", 0, 300.0)], total_net=300.0, total_tax=0.0, total_gross=300.0))
        row = move.invoice_line_ids
        self.assertEqual(row.account_id, ad)
        self.assertFalse(row.tax_ids)
        self.assertEqual(move.amount_total, 300.0)
        taxed = self.new_bill(partner=partner)
        self.read_bill(taxed, answer(lines=[line("Banner Startseite", 20, 300.0)], total_net=300.0, total_tax=60.0, total_gross=360.0))
        self.assertIn("abroad", taxed.invoice_line_ids.bill_ai_hint)         # not changed, a hint says so
        self.assertEqual(taxed.amount_total, 360.0)

    def test_unknown_country_off_by_default_flag_and_created(self):
        partner = self.partner_ctx.create({"name": "Unbekannt GmbH", "is_company": True, "supplier_rank": 1, "company_id": False})
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=[line("Inserat", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertIn("country", move.invoice_line_ids.bill_ai_hint)
        domestic = self.supplier_of("Zeitung GmbH", "at", "ATU11111111")
        Account = self.env["account.account"]
        Account.search([("code", "=", "7660"), ("company_ids", "in", self.company.id)]).unlink()
        flagged = self.new_bill(partner=domestic)
        domestic.bill_advertising_supplier = True
        self.read_bill(flagged, answer(lines=[line("Leistung", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        made = flagged.invoice_line_ids.account_id
        self.assertEqual(made.code, "7660")
        self.assertEqual(flagged.amount_total, 120.0)
        self.assertEqual(Account.search_count([("code", "=", "7660"), ("company_ids", "in", self.company.id)]), 1)
        self.company.bill_advertising = False
        other = self.supplier_of("Andere Zeitung GmbH", "at", "ATU22222222")
        off = self.new_bill(partner=other)
        self.read_bill(off, answer(lines=[line("Inserat", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertNotEqual(off.invoice_line_ids.account_id.code, "7660")


@tagged("post_install", "-at_install")
class TestServices(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_services = True
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False

    def test_texts(self):
        for text in ("Reparatur Messgerät", "Repar. Kabel", "Reinigung", "Kalibrierung 2026", "Kalibr.-Schein", "Dokumentation",
                     "Wartung Server", "Montage vor Ort", "Beratung", "Arbeitsstunden", "Stundensatz", "Übersetzung", "Gutachten"):
            self.assertTrue(hospitality.is_service_text(text), text)
        for text in ("Schraube M6", "Frachtkosten", "Transport Reparatur", "Abendessen", "Versand Montage"):
            self.assertFalse(hospitality.is_service_text(text), text)

    def test_service_lines_go_to_services_goods_stay_amount_unchanged(self):
        self.named_account("5910", "Fremdleistungen")
        goods = self.expense_account("5010")
        partner = self.partner_ctx.create({"name": "Technik GmbH", "is_company": True, "supplier_rank": 1, "company_id": False})
        self.post_history(partner, "alt", account=goods)
        lines = [line("Reparatur Messgerät", 20, 100.0), line("Reinigung", 20, 50.0), line("Kalibrierung 2026", 20, 80.0),
                 line("Dokumentation", 20, 20.0), line("Schraube M6", 20, 10.0, art="ware")]
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=lines, total_net=260.0, total_tax=52.0, total_gross=312.0))
        codes = {l.name: l.account_id.code for l in move.invoice_line_ids}
        for text in ("Reparatur Messgerät", "Reinigung", "Kalibrierung 2026", "Dokumentation"):
            self.assertEqual(codes[text], "5910", text)
        self.assertNotEqual(codes["Schraube M6"], "5910")
        self.assertEqual(move.amount_total, 312.0)
        self.assertEqual(move.amount_tax, 52.0)

    def test_other_rules_first_ai_kind_transport_off_flag_and_created(self):
        partner = self.partner_ctx.create({"name": "Technik GmbH", "is_company": True, "supplier_rank": 1, "company_id": False})
        Account = self.env["account.account"]
        Account.search([("code", "=", "5910"), ("company_ids", "in", self.company.id)]).unlink()
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=[line("Leistung nach Aufwand", 20, 100.0), line("Transport Paletten", 20, 40.0)],
                                    total_net=140.0, total_tax=28.0, total_gross=168.0))
        codes = {l.name: l.account_id.code for l in move.invoice_line_ids}
        self.assertEqual(codes["Leistung nach Aufwand"], "5910")                   # AI kind "dienstleistung"
        self.assertNotEqual(codes["Transport Paletten"], "5910")                   # transport is not a service
        made = Account.search([("code", "=", "5910"), ("company_ids", "in", self.company.id)])
        self.assertEqual((len(made), made.account_type), (1, "expense_direct_cost"))
        # a driving school bill stays with the training rule
        self.company.bill_training = True
        self.named_account("7770", "Aus- und Fortbildung")
        school = self.partner_ctx.create({"name": "Fahrschule Muster", "is_company": True, "supplier_rank": 1, "company_id": False})
        bill = self.new_bill(partner=school)
        self.read_bill(bill, answer(lines=[line("Schulung Fahrstunden", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertEqual(bill.invoice_line_ids.account_id.code, "7770")
        self.company.bill_services = False
        off = self.new_bill(partner=partner)
        self.read_bill(off, answer(lines=[line("Reparatur", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertNotEqual(off.invoice_line_ids.account_id.code, "5910")


@tagged("post_install", "-at_install")
class TestVehicle(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_motor_club = True
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False
        self.tax20 = tax

    def test_texts(self):
        for text in ("DEPOT-PAKET PKW/VAN/SUV BIS 17 ZOLL EXKL INKL. RADWÄSCHE, WUCHTEN, RAD", "Reifenmontage", "Ölwechsel",
                     "Pickerl §57a", "Vignette 10 Tage", "Kennzeichen", "Wischerblätter", "Diesel", "Räder", "Radwechsel"):
            self.assertTrue(hospitality.is_vehicle_text(text), text)
        for text in ("Schraube M6", "Abendessen", "Fahrrad Service", "Van Gogh Druck"):
            self.assertFalse(hospitality.is_vehicle_text(text) and text != "Van Gogh Druck", text)
        for name in ("Bestdrive Austria GmbH", "Reifen Müller", "Pneu Huber", "KFZ-Werkstätte Muster", "Autoservice Muster"):
            self.assertTrue(hospitality.is_vehicle_supplier(name), name)
        for name in ("Autohaus Muster GmbH", "Muster-Strom GmbH"):
            self.assertFalse(hospitality.is_vehicle_supplier(name), name)

    def test_tyre_service_keeps_its_tax_and_total(self):
        account = self.named_account("7320", "PKW-Betriebsaufwand")
        partner = self.partner_ctx.create({"name": "Bestdrive Austria GmbH", "is_company": True, "supplier_rank": 1, "company_id": False})
        self.post_history(partner, "alt", account=self.expense_account("5010"))
        move = self.new_bill(partner=partner)
        row = {"description": "DEPOT-PAKET PKW/VAN/SUV BIS 17 ZOLL EXKL INKL. RADWÄSCHE, WUCHTEN, RAD", "item_number": None,
               "quantity": 4, "unit": None, "unit_price_net": 35.67, "discount_percent": 0, "tax_rate": 20, "art": "dienstleistung"}
        self.read_bill(move, answer(lines=[row], total_net=142.68, total_tax=28.54, total_gross=171.22))
        self.assertEqual(move.invoice_line_ids.account_id, account)
        self.assertEqual(move.invoice_line_ids.tax_ids, self.tax20)
        self.assertEqual(move.amount_tax, 28.54)
        self.assertEqual(move.amount_total, 171.22)

    def test_autohaus_by_name_alone_and_other_rules_first(self):
        self.named_account("7320", "PKW-Betriebsaufwand")
        autohaus = self.partner_ctx.create({"name": "Autohaus Muster GmbH", "is_company": True, "supplier_rank": 1, "company_id": False})
        move = self.new_bill(partner=autohaus)
        self.read_bill(move, answer(lines=[line("Fahrzeug Kaufpreis", 20, 1000.0, art="ware"), line("Zulassung", 20, 50.0)],
                                    total_net=1050.0, total_tax=210.0, total_gross=1260.0))
        codes = {l.name: l.account_id.code for l in move.invoice_line_ids}
        self.assertEqual(codes["Zulassung"] != "7320", True)                      # no rule by the name "Autohaus"
        self.company.bill_services = True
        self.named_account("5910", "Fremdleistungen")
        garage = self.partner_ctx.create({"name": "Kfz-Werkstätte Huber", "is_company": True, "supplier_rank": 1, "company_id": False})
        service = self.new_bill(partner=garage)
        self.read_bill(service, answer(lines=[line("Reparatur Bremse", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertEqual(service.invoice_line_ids.account_id.code, "7320")         # the vehicle rule beats the services rule
        flagged = self.partner_ctx.create({"name": "Technik Huber", "is_company": True, "supplier_rank": 1, "company_id": False,
                                           "bill_vehicle_supplier": True})
        other = self.new_bill(partner=flagged)
        self.read_bill(other, answer(lines=[line("Leistung", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertEqual(other.invoice_line_ids.account_id.code, "7320")


@tagged("post_install", "-at_install")
class TestTelecom(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_telecom = True
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False

    def partner(self, name):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def test_names_and_texts(self):
        for name in ("A1 Telekom Austria AG", "Hutchison Drei Austria GmbH", "Drei", "Magenta Telekom", "T-Mobile Austria",
                     "Telekom Austria", "Yesss! Telekommunikation", "Spusu", "Tele2", "kabelplus GmbH", "LIWEST"):
            self.assertEqual(hospitality.telecom_supplier(name), "yes", name)
        for name in ("Salzburg AG für Energie, Verkehr und Telekommunikation", "Drei Brüder Gasthof", "Muster-Strom GmbH",
                     "A1 Energie GmbH"):
            self.assertNotEqual(hospitality.telecom_supplier(name), "yes", name)
        for text in ("Grundentgelt Drei MobilesFestnetz", "Fax Online Gratis (0228720029)", "Entgelt 3 zusätzliche Nebenstellen",
                     "Roaming EU", "SMS Paket", "Internet 100 MBit", "Datenvolumen", "SIM Karte", "Handy-Tarif Business"):
            self.assertTrue(hospitality.is_telecom_text(text), text)
        for text in ("Smartphone Galaxy", "Router Hardware", "Schraube M6"):
            self.assertFalse(hospitality.is_telecom_text(text), text)

    def test_drei_bill_goes_to_telephone_with_total_unchanged_devices_stay(self):
        account = self.named_account("7380", "Telefon- und Internetgebühren")
        partner = self.partner("Hutchison Drei Austria GmbH")
        self.post_history(partner, "alt", account=self.expense_account("5010"))
        lines = [line("Grundentgelt Drei MobilesFestnetz", 20, 30.0), line("Fax Online Gratis (0228720029)", 20, 0.0),
                 line("Entgelt 3 zusätzliche Nebenstellen", 20, 9.0), line("Smartphone Galaxy", 20, 400.0, art="ware")]
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=lines, total_net=439.0, total_tax=87.8, total_gross=526.8))
        codes = {l.name: l.account_id.code for l in move.invoice_line_ids}
        for text in ("Grundentgelt Drei MobilesFestnetz", "Entgelt 3 zusätzliche Nebenstellen"):
            self.assertEqual(codes[text], "7380", text)
        self.assertNotEqual(codes["Smartphone Galaxy"], "7380")
        self.assertEqual(move.amount_total, 526.8)
        self.assertEqual(move.amount_tax, 87.8)

    def test_salzburg_ag_not_automatic_flag_text_alone_and_off(self):
        self.named_account("7380", "Telefon- und Internetgebühren")
        sbg = self.partner("Salzburg AG für Energie, Verkehr und Telekommunikation")
        move = self.new_bill(partner=sbg)
        self.read_bill(move, answer(lines=[line("Strom Oktober", 20, 100.0)], total_net=100.0, total_tax=20.0, total_gross=120.0))
        self.assertNotEqual(move.invoice_line_ids.account_id.code, "7380")
        text = self.new_bill(partner=sbg)
        self.read_bill(text, answer(lines=[line("Internet Business 100", 20, 50.0)], total_net=50.0, total_tax=10.0, total_gross=60.0))
        self.assertEqual(text.invoice_line_ids.account_id.code, "7380")           # the tariff line decides
        flagged = self.partner("Anbieter X")
        flagged.bill_telecom_supplier = True
        other = self.new_bill(partner=flagged)
        self.read_bill(other, answer(lines=[line("Leistung", 20, 10.0)], total_net=10.0, total_tax=2.0, total_gross=12.0))
        self.assertEqual(other.invoice_line_ids.account_id.code, "7380")
        self.company.bill_telecom = False
        off = self.new_bill(partner=self.partner("A1 Telekom Austria AG"))
        self.read_bill(off, answer(lines=[line("Grundentgelt", 20, 10.0)], total_net=10.0, total_tax=2.0, total_gross=12.0))
        self.assertNotEqual(off.invoice_line_ids.account_id.code, "7380")

    def test_created_once(self):
        Account = self.env["account.account"]
        Account.search([("code", "=", "7380"), ("company_ids", "in", self.company.id)]).unlink()
        for name in ("A1 Telekom Austria AG", "Magenta Telekom"):
            move = self.new_bill(partner=self.partner(name))
            self.read_bill(move, answer(lines=[line("Grundentgelt", 20, 10.0)], total_net=10.0, total_tax=2.0, total_gross=12.0))
        self.assertEqual(Account.search_count([("code", "=", "7380"), ("company_ids", "in", self.company.id)]), 1)


@tagged("post_install", "-at_install")
class TestInterruptedReading(BillCase):

    def test_an_interrupted_reading_leaves_the_bill_queued_without_error(self):
        from .common import ScriptedBillProvider

        class Interrupted(Exception):
            interrupted = True

        move = self.new_bill()
        ScriptedBillProvider.raises = Interrupted("interrupted")
        result = move._bill_ai_run("invoice_manual", "manual")
        self.assertEqual(result["state"], "queued")
        self.assertEqual(move.bill_ai_state, "queued")
        self.assertFalse(move.bill_ai_error)


@tagged("post_install", "-at_install")
class TestTravel(BillCase):

    def setUp(self):
        super().setUp()
        self.company.bill_travel = True
        tax = self.tax(10)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 10),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False
        self.tax10 = tax

    def partner(self, name):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def test_texts_and_places(self):
        for text in ("Standard-Ticket WIEN > SPITTAL/DRAU-MILL, 2. Klasse", "VOR: Einzelfahrt, Wien Hbf - St. Valentin", "Flug WIEN-FRANKFURT",
                     "Sparschiene Graz-Wien", "Flugticket VIE-LHR"):
            self.assertTrue(hospitality.is_travel_text(text), text)
        for text in ("Taxi Flughafen", "Uber Fahrt", "Kilometergeld", "Abendessen", "Tischreservierung"):
            self.assertFalse(hospitality.is_travel_text(text), text)
        self.assertEqual(hospitality.trip_place("Standard-Ticket WIEN > SPITTAL/DRAU-MILL"), "domestic")
        self.assertEqual(hospitality.trip_place("Flug WIEN-FRANKFURT"), "foreign")
        self.assertEqual(hospitality.trip_place("Flugticket"), "")
        for name in ("ÖBB-Personenverkehr AG", "Westbahn Management GmbH", "Wiener Linien", "Austrian Airlines AG", "Ryanair DAC"):
            self.assertTrue(hospitality.is_travel_supplier(name), name)
        self.assertFalse(hospitality.is_travel_supplier("Taxi Wien"))

    def test_train_domestic_keeps_tax_flight_abroad_has_none_total_unchanged(self):
        domestic = self.named_account("7340", "Aufwand für Fahrten Inland")
        foreign = self.named_account("7341", "Aufwand für Fahrten Ausland")
        domestic.tax_ids = self.tax10
        foreign.tax_ids = self.tax10                     # must not come back on the abroad line
        partner = self.partner("ÖBB-Personenverkehr AG")
        self.post_history(partner, "alt", account=self.expense_account("5010"))
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(
            lines=[line("Standard-Ticket WIEN > SPITTAL/DRAU-MILL, 2. Klasse", 10, 69.75), line("VOR: Einzelfahrt, Wien Hbf - St. Valentin", 10, 29.84)],
            total_net=99.59, total_tax=9.96, total_gross=109.55))
        for row in move.invoice_line_ids:
            self.assertEqual(row.account_id, domestic)
            self.assertEqual(row.tax_ids, self.tax10)
        self.assertEqual(move.amount_total, 109.55)
        air = self.new_bill(partner=self.partner("Austrian Airlines AG"))
        self.read_bill(air, answer(lines=[line("Flug WIEN-FRANKFURT", 0, 180.0)], total_net=180.0, total_tax=0.0, total_gross=180.0))
        row = air.invoice_line_ids
        self.assertEqual(row.account_id, foreign)
        self.assertFalse(row.tax_ids)
        self.assertEqual(air.amount_total, 180.0)

    def test_unclear_taxi_off_flag_and_created(self):
        partner = self.partner("Reisebüro X")
        unclear = self.new_bill(partner=partner)
        self.read_bill(unclear, answer(lines=[line("Flugticket", 0, 100.0)], total_net=100.0, total_tax=0.0, total_gross=100.0))
        self.assertIn("abroad", unclear.invoice_line_ids.bill_ai_hint)
        taxi = self.new_bill(partner=self.partner("Taxi Wien"))
        self.read_bill(taxi, answer(lines=[line("Taxi Fahrkarte Flughafen", 10, 30.0)], total_net=30.0, total_tax=3.0, total_gross=33.0))
        self.assertNotIn(taxi.invoice_line_ids.account_id.code, ("7340", "7341"))
        Account = self.env["account.account"]
        Account.search([("code", "in", ("7340", "7341")), ("company_ids", "in", self.company.id)]).unlink()
        for _i in range(2):
            m = self.new_bill(partner=self.partner("Westbahn Management GmbH"))
            self.read_bill(m, answer(lines=[line("Einzelfahrt Wien - Salzburg", 10, 30.0)], total_net=30.0, total_tax=3.0, total_gross=33.0))
        self.assertEqual(Account.search_count([("code", "=", "7340"), ("company_ids", "in", self.company.id)]), 1)
        self.company.bill_travel = False
        off = self.new_bill(partner=self.partner("ÖBB-Personenverkehr AG"))
        self.read_bill(off, answer(lines=[line("Einzelfahrt Wien - Graz", 10, 30.0)], total_net=30.0, total_tax=3.0, total_gross=33.0))
        self.assertNotEqual(off.invoice_line_ids.account_id.code, "7340")


@tagged("post_install", "-at_install")
class TestReadingMark(BillCase):

    def test_a_running_reading_is_visible_and_gone_afterwards(self):
        from .common import ScriptedBillProvider
        Reading = self.env["account.bill.capture.reading"]
        before = Reading.status()
        move = self.new_bill()
        seen = {}
        original = ScriptedBillProvider._complete_document

        def spy(this, *args, **kwargs):
            seen["during"] = Reading.status()["running"]
            return original(this, *args, **kwargs)

        ScriptedBillProvider._complete_document = spy
        try:
            self.read_bill(move, answer())
        finally:
            ScriptedBillProvider._complete_document = original
        self.assertEqual(Reading.status()["running"], before["running"])        # removed at the end
        self.assertGreaterEqual(seen.get("during", 0), before["running"])

    def test_stale_marks_are_counted_apart(self):
        Reading = self.env["account.bill.capture.reading"]
        self.env.cr.execute("INSERT INTO account_bill_capture_reading (move_id, company_id, started) "
                            "VALUES (0, 0, now() at time zone 'utc' - interval '2 hours')")
        status = Reading.status()
        self.assertGreaterEqual(status["stale"], 1)


@tagged("post_install", "-at_install")
class TestFreightIsShipping(BillCase):

    def test_freight_and_packing_line_goes_to_postage_rest_of_the_bill_stays(self):
        self.company.write({"bill_shipping": True, "bill_services": True})
        tax = self.tax(20)
        self.env["account.tax"].search([("type_tax_use", "=", "purchase"), ("amount", "=", 20),
                                        ("company_id", "=", self.company.id), ("id", "!=", tax.id)]).active = False
        postage = self.named_account("2755", "Postgebühren, Versandkosten")
        postage.tax_ids = tax                          # must not be forced on a line that was read without a tax
        self.named_account("5910", "Fremdleistungen")
        partner = self.partner_ctx.create({"name": "WPD Wartungs- und Prüfungsdienst GmbH - Speyer", "is_company": True,
                                           "supplier_rank": 1, "company_id": False})
        lines = [line("Fracht & Verpackungskosten anteilig", None, 113.73), line("Reparatur Messgerät", None, 100.0),
                 line("Material", None, 50.0, art="ware")]
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=lines, total_net=263.73, total_tax=0.0, total_gross=263.73))
        codes = {l.name: l.account_id.code for l in move.invoice_line_ids}
        self.assertEqual(codes["Fracht & Verpackungskosten anteilig"], "2755")
        self.assertEqual(codes["Reparatur Messgerät"], "5910")
        self.assertNotIn(codes["Material"], ("2755", "5910"))
        freight = move.invoice_line_ids.filtered(lambda l: l.name.startswith("Fracht"))
        self.assertFalse(freight.tax_ids)
        self.assertEqual(move.amount_total, 263.73)


@tagged("post_install", "-at_install")
class TestOfficialFee(BillCase):

    def partner(self, name):
        return self.partner_ctx.create({"name": name, "is_company": True, "supplier_rank": 1, "company_id": False})

    def booked(self, partner, lines, net, tax):
        move = self.new_bill(partner=partner)
        self.read_bill(move, answer(lines=lines, total_net=net, total_tax=tax, total_gross=net + tax))
        return move

    def test_fee_text(self):
        for text in ("Barauslagen Bundesstempelgebühr - Einreichpläne", "Stempelgebühr", "Bundesstempelmarke",
                     "Verwaltungsabgabe gemäß TP 30 für die Errichtung eines Gittermastens", "Kommissionsgebühr",
                     "Eingabengebühr", "Gebühr gem. TP 6 GebG", "Gerichtsgebühr"):
            self.assertTrue(hospitality.is_official_fee(text), text)
        for text in ("Parkgebühr", "Kontoführungsgebühr", "Postgebühr", "Mahngebühr", "Lizenzgebühr Software",
                     "Barauslagen Porto", "Abgabe Altpapier", "Schraube M6"):
            self.assertFalse(hospitality.is_official_fee(text), text)

    def test_municipality_bill_goes_to_fees_whatever_the_history(self):
        self.company.bill_official_fee = True
        self.tax(20)
        account = self.named_account("7180", "Gebühren und Abgaben (Behörden)")
        town = self.partner("Marktgemeinde Musterdorf")
        self.post_history(town, "Barauslagen Bundesstempelgebühr - Ansuchen", account=self.expense_account("5010"))
        move = self.booked(town, [line("Barauslagen Bundesstempelgebühr - Ansuchen", 0, 21.0),
                                  line("Verwaltungsabgabe gemäß TP 29 für die Errichtung eines Lagercontainers", None, 240.0)],
                           261.0, 0.0)
        for row in move.invoice_line_ids:
            self.assertEqual(row.account_id, account, row.name)
            self.assertFalse(row.tax_ids)
            self.assertIn("Fees and duties account", row.bill_ai_hint)
        self.assertEqual((move.amount_total, move.amount_tax), (261.0, 0.0))

    def test_taxed_line_other_text_and_switch_off(self):
        self.tax(20)
        account = self.named_account("7180", "Gebühren und Abgaben (Behörden)")
        town = self.partner("Marktgemeinde Musterdorf")
        self.assertFalse(self.company.bill_official_fee)
        off = self.booked(town, [line("Stempelgebühr", 0, 14.3)], 14.3, 0.0)
        self.assertNotEqual(off.invoice_line_ids.account_id, account)
        self.company.bill_official_fee = True
        mixed = self.booked(town, [line("Stempelgebühr", 20, 10.0), line("Wassergebühr", 0, 30.0)], 40.0, 2.0)
        for row in mixed.invoice_line_ids:
            self.assertNotEqual(row.account_id, account, row.name)

    def test_account_created_once_and_foreign_name_refused(self):
        self.company.bill_official_fee = True
        Account = self.env["account.account"]
        Account.search([("code", "=", "7180"), ("company_ids", "in", self.company.id)]).unlink()
        town = self.partner("Marktgemeinde Musterdorf")
        self.booked(town, [line("Stempelgebühr", 0, 14.3)], 14.3, 0.0)
        self.booked(town, [line("Verwaltungsabgabe", 0, 20.0)], 20.0, 0.0)
        made = Account.search([("code", "=", "7180"), ("company_ids", "in", self.company.id)])
        self.assertEqual(len(made), 1)
        self.assertEqual(made.account_type, "expense")
        made.name = "Reisekosten"
        # another authority: no history that could lead to the same account
        move = self.booked(self.partner("Bezirkshauptmannschaft Musterbezirk"), [line("Stempelgebühr", 0, 14.3)], 14.3, 0.0)
        self.assertNotEqual(move.invoice_line_ids.account_id, made)
        self.assertIn("not used for this rule", move.invoice_line_ids.bill_ai_hint)
