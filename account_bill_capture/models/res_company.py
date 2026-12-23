# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    bill_capture_mode = fields.Selection([
        ("off", "Off"),
        ("manual", "Manual (button)"),
        ("auto", "Automatic"),
    ], string="Bill capture with AI", default="off", required=True,
        help="Off: no AI is used for vendor bills. Manual: the button 'Read with AI' on a draft bill. "
             "Automatic: new drafts with an attachment are read by a background job. Automatic only "
             "fills the draft; it never posts, pays or sends anything.")
    bill_capture_cash_upload = fields.Boolean(
        string="Receipts from cash, bank and credit card become vendor bills", default=True,
        help="A PDF or photo uploaded on the dashboard card of a cash, bank or credit card journal creates a draft "
             "vendor bill in the purchase journal (instead of an empty journal entry). Register the "
             "payment from that journal after posting. Only when reading bills is switched on.")
    bill_unknown_product_mode = fields.Selection([
        ("suggest", "Only suggest"),
        ("create", "Create products automatically"),
        ("general", "Treat as general line"),
    ], string="Positions without a product", default="suggest", required=True,
        help="What happens with a position of the bill for which no existing product is found. "
             "Only suggest: line without product, hint 'Product missing' and a button to create it. "
             "Create: new product (never stocked, not for sale, not on the website); running costs "
             "become general lines. General line: text and expense account only.")
    bill_general_product = fields.Boolean(
        string="Collective product per expense account",
        help="General lines get the collective product 'General expense' of their expense account, so "
             "reports by product stay possible. The collective products are services without stock.")
    bill_hospitality = fields.Boolean(
        string="Hospitality expenses to their own accounts",
        help="Lines of a bill that read as hospitality (restaurant, meals, drinks; never accommodation or "
             "local tax) are proposed on the hospitality expense account of their tax rate (20 % or 10 %). "
             "A missing account is created once, with its default tax.")
    bill_hospitality_code_20 = fields.Char(string="Account code, 20 % tax", default="7650")
    bill_hospitality_code_10 = fields.Char(string="Account code, 10 % tax", default="7651")
    bill_accommodation = fields.Boolean(
        string="Accommodation to its own account",
        help="Lines of a bill about an overnight stay (Übernachtung, Nächtigung, Zimmer, Logis, Beherbergung) "
             "with 10 % purchase tax are proposed on the accommodation account. The local tax is not "
             "accommodation. A missing account is created once.")
    bill_accommodation_code = fields.Char(string="Accommodation account code", default="7360")
    bill_motor_club = fields.Boolean(
        string="Motor club bills to the vehicle account",
        help="Bills of the motor clubs (ÖAMTC, ARBÖ: membership, club card, protection letter) are proposed on "
             "the vehicle expense account without tax, whatever the history of the supplier says. A line with "
             "a tax rate above 0 is not touched. A missing account is created once.")
    bill_motor_club_code = fields.Char(string="Vehicle account code", default="7320")
    bill_training = fields.Boolean(
        string="Driving school bills to the training account",
        help="Bills of a driving school (the supplier name contains Fahrschule) are proposed on the training "
             "account, whatever the history of the supplier says. The tax stays as read. A missing account is "
             "created once.")
    bill_training_code = fields.Char(string="Training account code", default="7770")
    bill_shipping = fields.Boolean(
        string="Postage and shipping to their own account",
        help="Bills of parcel and postal carriers (Österreichische Post, DHL, DPD, GLS, UPS, TNT, FedEx) and shipping "
             "cost lines of other bills (shipping, postage; not freight and not lines with a product) are proposed "
             "on the postage account. The tax stays as read. A missing account is created once.")
    bill_shipping_code = fields.Char(string="Postage account code", default="2755")
    bill_advertising = fields.Boolean(
        string="Advertising to its own accounts",
        help="Lines about advertising (ads, banners, sponsoring, advertising levy, marketing) are proposed on the "
             "advertising account: suppliers from Austria on the domestic one (tax as read), suppliers from abroad on "
             "the foreign one (no input tax). A missing account is created once.")
    bill_advertising_code = fields.Char(string="Advertising account code, domestic", default="7660")
    bill_advertising_code_foreign = fields.Char(string="Advertising account code, foreign", default="7661")
    bill_services = fields.Boolean(
        string="Services to their own account",
        help="Lines that are a service (repair, cleaning, calibration, maintenance, installation, consulting, hours ...; "
             "no product, not freight) are proposed on the services account instead of the purchase of goods. The "
             "other account rules go first. The tax stays as read. A missing account is created once.")
    bill_services_code = fields.Char(string="Services account code", default="5910")
    bill_telecom = fields.Boolean(
        string="Telephone and internet to their own account",
        help="Bills of mobile and internet providers (A1, Drei, Magenta, T-Mobile ...) and lines about tariffs "
             "(basic fee, mobile, roaming, SMS, internet, extensions ...) are proposed on the telephone account. "
             "Devices stay as they are. The tax stays as read. A missing account is created once.")
    bill_telecom_code = fields.Char(string="Telephone account code", default="7380")
    bill_travel = fields.Boolean(
        string="Train and flight tickets to their own accounts",
        help="Lines about train, local transport and flight tickets are proposed on the domestic travel account "
             "(tax as read) or, for a trip abroad, on the foreign one (no input tax). When it is unclear whether "
             "the trip is domestic or abroad nothing is booked and a hint is set. Taxi and car trips are not taken.")
    bill_travel_code = fields.Char(string="Travel account code, domestic", default="7340")
    bill_travel_code_foreign = fields.Char(string="Travel account code, abroad", default="7341")
    bill_official_fee = fields.Boolean(
        string="Fees of public authorities to their own account",
        help="Lines of a bill that read as a fee of a public authority (Stempelgebühr, Bundesstempelgebühr, "
             "Verwaltungsabgabe, Kommissionsgebühr, a charge under a tariff item such as 'gemäß TP 30') and carry no "
             "purchase tax are proposed on the account for fees and duties, whatever the history of the supplier "
             "says. The line stays without tax. Fees that belong to an investment are moved to the asset by hand. "
             "A missing account is created once.")
    bill_official_fee_code = fields.Char(string="Fees and duties account code", default="7180")
    bill_supplier_price_update = fields.Selection([
        ("off", "Off"),
        ("post", "When the bill is posted"),
        ("instant", "Immediately with the AI proposal"),
    ], string="Update vendor prices", default="post", required=True,
        help="When the vendor price on the product is corrected to the price of the bill. A draft is "
             "not reviewed yet, so the default waits for the posting.")
    bill_price_change_limit = fields.Float(
        string="Price change limit (%)", default=50.0,
        help="A new price that differs from the old one by more than this is not applied; it is "
             "suggested and needs a confirmation. 0 = every change needs a confirmation.")
    bill_update_standard_price = fields.Boolean(
        string="Update cost of products without stock",
        help="Also set the cost of products that are not stocked. The cost of stocked products is "
             "never changed (it is their valuation).")
    bill_margin_check = fields.Boolean(string="Warn about low selling prices", default=True)
    bill_min_margin_percent = fields.Float(
        string="Minimum margin (%)", default=10.0,
        help="Warn when the selling price is below the purchase price, or when the margin is below "
             "this value. 0 = warn about a loss only.")
    bill_margin_activity_user_id = fields.Many2one(
        "res.users", string="Activity for low selling prices",
        help="Optional: this user gets an activity on the product. No e-mail is sent. The selling "
             "price is never changed automatically.")
