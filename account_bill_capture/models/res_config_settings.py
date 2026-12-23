# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    bill_capture_mode = fields.Selection(related="company_id.bill_capture_mode", readonly=False)
    bill_readings_running = fields.Char(string="Readings in progress", compute="_compute_bill_readings_running")
    bill_capture_cash_upload = fields.Boolean(related="company_id.bill_capture_cash_upload", readonly=False)
    bill_unknown_product_mode = fields.Selection(related="company_id.bill_unknown_product_mode", readonly=False)
    bill_general_product = fields.Boolean(related="company_id.bill_general_product", readonly=False)
    bill_hospitality = fields.Boolean(related="company_id.bill_hospitality", readonly=False)
    bill_hospitality_code_20 = fields.Char(related="company_id.bill_hospitality_code_20", readonly=False)
    bill_hospitality_code_10 = fields.Char(related="company_id.bill_hospitality_code_10", readonly=False)
    bill_accommodation = fields.Boolean(related="company_id.bill_accommodation", readonly=False)
    bill_accommodation_code = fields.Char(related="company_id.bill_accommodation_code", readonly=False)
    bill_motor_club = fields.Boolean(related="company_id.bill_motor_club", readonly=False)
    bill_motor_club_code = fields.Char(related="company_id.bill_motor_club_code", readonly=False)
    bill_training = fields.Boolean(related="company_id.bill_training", readonly=False)
    bill_training_code = fields.Char(related="company_id.bill_training_code", readonly=False)
    bill_shipping = fields.Boolean(related="company_id.bill_shipping", readonly=False)
    bill_shipping_code = fields.Char(related="company_id.bill_shipping_code", readonly=False)
    bill_advertising = fields.Boolean(related="company_id.bill_advertising", readonly=False)
    bill_advertising_code = fields.Char(related="company_id.bill_advertising_code", readonly=False)
    bill_advertising_code_foreign = fields.Char(related="company_id.bill_advertising_code_foreign", readonly=False)
    bill_services = fields.Boolean(related="company_id.bill_services", readonly=False)
    bill_services_code = fields.Char(related="company_id.bill_services_code", readonly=False)
    bill_telecom = fields.Boolean(related="company_id.bill_telecom", readonly=False)
    bill_telecom_code = fields.Char(related="company_id.bill_telecom_code", readonly=False)
    bill_travel = fields.Boolean(related="company_id.bill_travel", readonly=False)
    bill_travel_code = fields.Char(related="company_id.bill_travel_code", readonly=False)
    bill_travel_code_foreign = fields.Char(related="company_id.bill_travel_code_foreign", readonly=False)
    bill_official_fee = fields.Boolean(related="company_id.bill_official_fee", readonly=False)
    bill_official_fee_code = fields.Char(related="company_id.bill_official_fee_code", readonly=False)
    bill_supplier_price_update = fields.Selection(related="company_id.bill_supplier_price_update", readonly=False)
    bill_price_change_limit = fields.Float(related="company_id.bill_price_change_limit", readonly=False)
    bill_update_standard_price = fields.Boolean(related="company_id.bill_update_standard_price", readonly=False)
    bill_margin_check = fields.Boolean(related="company_id.bill_margin_check", readonly=False)
    bill_min_margin_percent = fields.Float(related="company_id.bill_min_margin_percent", readonly=False)
    bill_margin_activity_user_id = fields.Many2one(related="company_id.bill_margin_activity_user_id", readonly=False)

    def _compute_bill_readings_running(self):
        status = self.env["account.bill.capture.reading"].sudo().status()
        text = "%s (oldest %s s)" % (status["running"], status["oldest_seconds"]) if status["running"] else "0"
        if status["stale"]:
            text += ", %s leftover" % status["stale"]
        for rec in self:
            rec.bill_readings_running = text
