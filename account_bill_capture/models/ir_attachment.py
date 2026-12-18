# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import re

from odoo import api, fields, models

ZOOM = re.compile(r"^(auto|page-fit|page-width|page-actual|\d{1,4}(\.\d{1,3})?)$")


class IrAttachment(models.Model):
    _inherit = "ir.attachment"

    bill_view_rotation = fields.Integer(
        string="Rotation in the preview", copy=False,
        help="Degrees (0, 90, 180, 270) the document is turned in the preview next to a bill.")
    bill_view_zoom = fields.Char(
        string="Zoom in the preview", copy=False,
        help="Zoom of the preview next to a bill: a percent factor or a pdf.js preset.")

    @api.model
    def bill_get_view_state(self, attachment_id):
        """Rotation and zoom saved for a document, for everybody who may read it."""
        attachment = self.browse(attachment_id).exists()
        if not attachment:
            return {"rotation": 0, "zoom": ""}
        attachment.check_access("read")
        attachment = attachment.sudo()
        return {"rotation": attachment.bill_view_rotation or 0, "zoom": attachment.bill_view_zoom or ""}

    @api.model
    def bill_save_view_state(self, attachment_id, rotation, zoom):
        """Remember how a document is turned and zoomed, so it is readable when opened again. Only a
        document of an accounting entry that the user can read; nothing else is written."""
        attachment = self.browse(attachment_id).exists()
        if not attachment:
            return False
        attachment.check_access("read")
        attachment = attachment.sudo()
        if attachment.res_model != "account.move":
            return False
        rotation = int(rotation or 0) % 360
        if rotation % 90:
            return False
        zoom = str(zoom or "")
        if zoom and not ZOOM.match(zoom):
            return False
        attachment.write({"bill_view_rotation": rotation, "bill_view_zoom": zoom})
        return True
