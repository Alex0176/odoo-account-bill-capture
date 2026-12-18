# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
import logging

from odoo import SUPERUSER_ID, api, fields, models

_logger = logging.getLogger(__name__)

STALE_SECONDS = 900          # a reading that has not ended after this long is a leftover, not a running one


class AccountBillCaptureReading(models.Model):
    """The readings that are running right now. A row is written in a transaction of its own (so it is visible
    to everybody at once, also to somebody who looks before stopping the service) and removed when the reading
    ends. A row of a process that was killed stays and shows up as stale."""

    _name = "account.bill.capture.reading"
    _description = "Bill reading in progress"
    _order = "started"

    move_id = fields.Integer("Bill", index=True)
    company_id = fields.Integer()
    started = fields.Datetime(default=fields.Datetime.now, index=True)
    pid = fields.Integer()

    @api.model
    def _start(self, move):
        """Mark a reading as running (own transaction). Returns the id of the mark, or 0 when that failed:
        a mark that cannot be written must never stop a reading."""
        try:
            with self.pool.cursor() as cr:
                env = api.Environment(cr, SUPERUSER_ID, {})
                cr.execute("DELETE FROM account_bill_capture_reading WHERE started < now() at time zone 'utc' - interval '1 day'")
                row = env[self._name].create({"move_id": move.id, "company_id": move.company_id.id,
                                              "pid": __import__("os").getpid()})
                return row.id
        except Exception:  # noqa: BLE001
            _logger.warning("Bill capture: the 'reading in progress' mark could not be written", exc_info=True)
            return 0

    @api.model
    def _stop(self, mark_id):
        if not mark_id:
            return
        try:
            with self.pool.cursor() as cr:
                cr.execute("DELETE FROM account_bill_capture_reading WHERE id = %s", [mark_id])
        except Exception:  # noqa: BLE001
            _logger.warning("Bill capture: the 'reading in progress' mark could not be removed", exc_info=True)

    @api.model
    def status(self):
        """``{"running": n, "oldest_seconds": s, "stale": n}``: readings in progress now. Safe to stop the
        service when ``running`` is 0."""
        self.env.cr.execute("SELECT COALESCE(EXTRACT(EPOCH FROM (now() at time zone 'utc' - started)), 0) "
                            "FROM account_bill_capture_reading")
        ages = [float(row[0]) for row in self.env.cr.fetchall()]
        running = [a for a in ages if a <= STALE_SECONDS]
        return {"running": len(running), "oldest_seconds": int(max(running, default=0)),
                "stale": len(ages) - len(running)}
