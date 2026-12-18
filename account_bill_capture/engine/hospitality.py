# Copyright 2026 Biricon IT Services GmbH
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).
"""Hospitality (meals, drinks) in the text of a bill line. No Odoo import."""
import re

# word starts, matched on the lower-cased text; german words as they stand on Austrian receipts
HOSPITALITY = (
    r"bewirtung", r"restaurant", r"gasthaus", r"gasthof", r"wirtshaus", r"abendessen", r"mittagessen",
    r"fr[uü]hst[uü]ck", r"getr[aä]nk", r"speisen", r"\bessen\b", r"men[uü]\b", r"\bcatering\b",
)
# lines that are not hospitality even when the bill comes from a restaurant or hotel
EXCLUDED = (r"[uü]bernachtung", r"n[aä]chtigung", r"ortstaxe", r"nächtigungsabgabe", r"tourismus", r"\bzimmer\b",
            r"\blogis\b", r"\bnacht\b", r"\bparken\b", r"parkgeb[uü]hr")
# the name of the supplier alone is enough only for these
SUPPLIER = (r"restaurant", r"gasthaus", r"gasthof", r"wirtshaus", r"gastst[aä]tte")

_HOSP = re.compile("|".join(HOSPITALITY), re.I)
_EXCL = re.compile("|".join(EXCLUDED), re.I)
_SUPP = re.compile("|".join(SUPPLIER), re.I)


def is_hospitality(line_text, supplier_name=""):
    """True for a meal or drinks line. Accommodation, local tax and the like never count."""
    text = line_text or ""
    if _EXCL.search(text):
        return False
    return bool(_HOSP.search(text) or _SUPP.search(supplier_name or ""))
