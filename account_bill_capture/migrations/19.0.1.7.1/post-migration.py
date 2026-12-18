# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
def migrate(cr, version):
    # 6660 is a payroll tax account in the Austrian chart: the training account is 7770
    cr.execute("UPDATE res_company SET bill_training_code = '7770' WHERE bill_training_code = '6660'")
