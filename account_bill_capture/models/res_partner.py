# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    bill_advertising_supplier = fields.Boolean(
        string="Bills are advertising", company_dependent=True,
        help="Every line of this supplier's bills is proposed on the advertising account (setting *Advertising expenses*).")
    bill_services_supplier = fields.Boolean(
        string="Bills are services", company_dependent=True,
        help="Every line of this supplier's bills without a product is proposed on the services account (setting *Services*).")
    bill_vehicle_supplier = fields.Boolean(
        string="Bills are vehicle costs", company_dependent=True,
        help="Every line of this supplier's bills without a product is proposed on the vehicle account (setting *Motor club bills*), "
             "the tax stays as read.")
    bill_telecom_supplier = fields.Boolean(
        string="Bills are telephone and internet", company_dependent=True,
        help="Every line of this supplier's bills without a product and without a device is proposed on the telephone account (setting *Telephone and internet*).")
    bill_travel_supplier = fields.Boolean(
        string="Bills are tickets and trips", company_dependent=True,
        help="Every line of this supplier's bills without a product is proposed on the travel accounts (setting *Train and flight tickets*).")
    bill_training_supplier = fields.Boolean(
        string="Bills are training (education)", company_dependent=True,
        help="Every line of this supplier's bills is proposed on the training account (setting *Driving school bills*), "
             "for example a driving instructor without \"Fahrschule\" in the name.")
    bill_recurring = fields.Boolean(
        string="Standing invoice (every month)", company_dependent=True,
        help="This supplier sends one standing invoice (e.g. rent) that is booked every month. When such a bill "
             "is read with AI, its old invoice date and its invoice number that exists already are accepted: the "
             "bill gets today's date and the number gets the month, e.g. 01/2023 (11/2026).")
