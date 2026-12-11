from unittest.mock import patch

from psycopg2.errors import SerializationFailure

from odoo.tests import tagged

from .common import BillCase, ScriptedBillProvider


@tagged("post_install", "-at_install")
class TestConcurrency(BillCase):

    def test_locked_draft_is_not_read(self):
        move = self.new_bill()
        with patch.object(type(self.Move), "try_lock_for_update", lambda recs, **kw: recs.browse()):
            result = self.read_bill(move)
        self.assertEqual(result["state"], "wait")
        self.assertFalse(ScriptedBillProvider.calls)
        self.assertFalse(move.bill_ai_error)

    def test_conflict_is_left_to_the_retry(self):
        move = self.new_bill()

        def conflict(*args, **kwargs):
            raise SerializationFailure("could not serialize access due to concurrent update")

        with patch.object(type(self.Move), "_bill_ai_apply", conflict), self.assertRaises(SerializationFailure):
            self.read_bill(move)
