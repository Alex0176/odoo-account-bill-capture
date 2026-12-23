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
EXCLUDED = (r"[uü]bernachtung", r"n[aä]chtigung", r"ortstaxe", r"nächtigungsabgabe", r"tourismus", r"zimmer\b",
            r"\blogis\b", r"\bnacht\b", r"\bparken\b", r"parkgeb[uü]hr")
# the name of the supplier alone is enough only for these (catering businesses)
SUPPLIER = (r"restaurant", r"gasthaus", r"gasthof", r"wirtshaus", r"gastst[aä]tte", r"gastronomie", r"\bgastro\b",
            r"\bpub\b", r"\bbar\b", r"caf[eé]", r"bistro", r"imbiss", r"heuriger", r"brauhaus", r"pizzeria",
            r"buschenschank", r"kantine", r"catering", r"konditorei", r"eissalon", r"ausschank")
# a name that looks like a catering business and like something else: no rule
SUPPLIER_DOUBT = (r"\bhotel\b", r"\bbank\b", r"versicherung", r"apotheke", r"immobilien", r"energie", r"\bpension\b",
                  r"tankstelle", r"autohaus", r"\bmarkt\b", r"handel")
# menu and drink words: only counted when several lines of the bill read like that (or the supplier is a caterer)
MENU = (r"radler", r"\bcola\b", r"softdrink", r"\blimo", r"spritzer", r"espresso", r"kaffee", r"cappuccino", r"\bbier\b",
        r"\bwein\b", r"grappa", r"schnaps", r"sandwich", r"burger", r"pommes", r"\bfries\b", r"schnitzel", r"steak",
        r"\bsirl", r"salat", r"suppe", r"pizza", r"potatoes", r"\bsauce\b", r"\bsoda\b", r"mineral", r"\bsaft\b")

# accommodation (a line about the local tax is not accommodation)
ACCOMMODATION = (r"[uü]bernachtung", r"n[aä]chtigung", r"beherbergung", r"zimmer\b", r"\blogis\b")
NOT_ACCOMMODATION = (r"ortstaxe", r"tourismus", r"n[aä]chtigungsabgabe", r"abgabe", r"\btaxe\b")

_HOSP = re.compile("|".join(HOSPITALITY), re.I)
_EXCL = re.compile("|".join(EXCLUDED), re.I)
_SUPP = re.compile("|".join(SUPPLIER), re.I)
_SUPP_DOUBT = re.compile("|".join(SUPPLIER_DOUBT), re.I)
_MENU = re.compile("|".join(MENU), re.I)


def is_hospitality(line_text, supplier_name=""):
    """True for a meal or drinks line. Accommodation, local tax and the like never count."""
    text = line_text or ""
    if _EXCL.search(text):
        return False
    return bool(_HOSP.search(text) or gastro_supplier(supplier_name) == "yes")


def gastro_supplier(supplier_name):
    """``"yes"`` for a restaurant, café, pub ...; ``"doubt"`` when the name also looks like a hotel, bank ...; else ``""``."""
    name = supplier_name or ""
    if not _SUPP.search(name):
        return ""
    return "doubt" if _SUPP_DOUBT.search(name) else "yes"


def is_menu_text(line_text):
    """A line that reads like a menu or a drink."""
    return bool(_MENU.search(line_text or ""))


_ACC = re.compile("|".join(ACCOMMODATION), re.I)
_NOT_ACC = re.compile("|".join(NOT_ACCOMMODATION), re.I)


def is_accommodation(line_text):
    """True for an overnight stay line; the local tax (Ortstaxe, Tourismusabgabe) never counts."""
    text = line_text or ""
    return bool(_ACC.search(text)) and not _NOT_ACC.search(text)


LOCAL_TAX = (r"ortstaxe", r"tourismusabgabe", r"n[aä]chtigungsabgabe", r"kurtaxe", r"kurabgabe", r"nächtigungstaxe",
             r"n[aä]chtigungstaxe")
_LOCAL = re.compile("|".join(LOCAL_TAX), re.I)


def is_local_tax(line_text):
    """True for the local accommodation tax (Ortstaxe, Tourismusabgabe, Nächtigungsabgabe ...)."""
    return bool(_LOCAL.search(line_text or ""))


# motor clubs: membership fees and the like, no VAT; recognised by the name of the supplier only
MOTOR_CLUB = (r"[oö]e?amtc", r"\barb[oö]e?\b", r"automobil-?,?\s*motorrad", r"auto-?,?\s*motor-?\s*und\s*radfahrer",
              r"touringclub")
_CLUB = re.compile("|".join(MOTOR_CLUB), re.I)


def is_motor_club(supplier_name):
    return bool(_CLUB.search(supplier_name or ""))


# driving schools: training of employees, recognised by the name of the supplier
TRAINING_SUPPLIER = (r"fahrschul", r"fahrschule", r"fahrausbildung")
_TRAIN = re.compile("|".join(TRAINING_SUPPLIER), re.I)


def is_training_supplier(supplier_name):
    return bool(_TRAIN.search(supplier_name or ""))


# parcel and postal carriers: whole names only ("Hotel Erlebnis-Post" is not a carrier)
CARRIER = (r"\b(dhl|dpd|tnt|gls|ups|fedex)\b", r"\bfed\s+ex\b", r"[oö]sterreichische\s+post", r"\bpost\s+ag\b",
           r"\bdeutsche\s+post\b")
CARRIER_DOUBT = (r"\bbank\b", r"versicherung", r"\bhotel\b", r"gasthof", r"gasthaus", r"restaurant", r"apotheke",
                 r"immobilien", r"energie", r"\bpension\b")
SHIPPING_TEXT = (r"versandkosten", r"versandpauschale", r"versand\s*(und|&)\s*verpackung", r"\bporto\b", r"portokosten",
                 r"postgeb[uü]hr", r"paketgeb[uü]hr", r"zustellgeb[uü]hr", r"versandgeb[uü]hr", r"lieferpauschale",
                 r"\bshipping\b", r"fracht", r"verpackung", r"transportkosten", r"lieferkosten", r"spedition", r"\bfreight\b",
                 r"\bpacking\b")
_CARRIER = re.compile("|".join(CARRIER), re.I)
_CARRIER_DOUBT = re.compile("|".join(CARRIER_DOUBT), re.I)
_SHIP_TEXT = re.compile("|".join(SHIPPING_TEXT), re.I)


def carrier(supplier_name):
    """``"yes"`` for a carrier, ``"doubt"`` when the name looks like one but also like something else, else ``""``."""
    name = supplier_name or ""
    if not _CARRIER.search(name):
        return ""
    return "doubt" if _CARRIER_DOUBT.search(name) else "yes"


def is_shipping_text(line_text):
    """A shipping cost line (freight, packing and delivery costs count as shipping)."""
    text = line_text or ""
    return bool(_SHIP_TEXT.search(text))


# lines of a driving school bill (the supplier may be a sole trader without "Fahrschule" in the name):
# one such line makes the whole bill a training bill
TRAINING_LINES = (r"fahrstunde", r"fahrschul", r"fahrausbildung", r"fahrpr[uü]fung", r"f[uü]hrerschein", r"lenkberechtigung",
                  r"perfektionsfahrt", r"perfektionsschulung", r"\bcode\s*95\b", r"\bc95\b", r"\b(c1?e?|d1?e?|be|b96)[-\s]+(fahr|schulung|praxis|theorie)",
                  r"(praxis|theorie)stunde", r"\b(wh|wdh)[-\s]*(praxis|theorie|fahrstunde)")
_TRAIN_LINES = re.compile("|".join(TRAINING_LINES), re.I)


def is_training_text(line_text):
    return bool(_TRAIN_LINES.search(line_text or ""))


# advertising: the text of the line (an ad is often only a size like "1/4 Seite")
ADVERTISING = (r"\bwerb", r"inserat",
               r"\beinschaltung", r"\bbanner\b", r"plakat", r"sponsoring", r"marketing", r"advertising",
               r"\b\d+\s*/\s*\d+\s*s(eite|\(eite\)|\.)?(?![a-z\u00e4\u00f6\u00fc])")
_ADV = re.compile("|".join(ADVERTISING), re.I)


def is_advertising_text(line_text):
    return bool(_ADV.search(line_text or ""))


# services (no product, no other rule): the stems also catch abbreviations like "Repar." or "Kalibr."
SERVICE = (r"\brepar", r"\breinig", r"\bkalibr", r"dokumentation", r"\bwartung", r"instandhalt", r"pr[uü]fung", r"pr[uü]fbericht",
           r"\bmontage", r"\binstallation", r"\bberatung", r"\bschulung", r"arbeitszeit", r"arbeitsstunde", r"stundensatz",
           r"\bservice\b", r"\beinrichtung", r"programmier", r"[uü]bersetz", r"gutachten", r"entsorg")
NOT_SERVICE = (r"fracht", r"transport", r"versand", r"porto")
_SERVICE = re.compile("|".join(SERVICE), re.I)
_NOT_SERVICE = re.compile("|".join(NOT_SERVICE), re.I)


def is_service_text(line_text):
    text = line_text or ""
    return bool(_SERVICE.search(text)) and not _NOT_SERVICE.search(text)


def is_not_service_text(line_text):
    return bool(_NOT_SERVICE.search(line_text or ""))


# vehicle costs of a company car (tax stays as read): words in the line ...
VEHICLE_LINES = (r"\bpkw\b", r"\bkfz\b", r"\bsuv\b", r"\bvan\b", r"reifen", r"\br[aä]der\b", r"\brad(wechsel|w[aä]sche|montage)", r"\bwuchten",
                 r"depot-?paket", r"felgen", r"pickerl", r"\u00a7\s*57a", r"57a-?begutachtung", r"[oö]lwechsel", r"\binspektion",
                 r"bremse", r"autow[aä]sche", r"waschanlage", r"vignette", r"\bmaut\b", r"kennzeichen", r"wischer", r"\bdiesel\b",
                 r"\bbenzin\b", r"treibstoff", r"\btanken\b", r"fahrzeug")
# ... or in the name of the supplier (a "Autohaus" sells cars: fixed assets, never booked automatically by name)
VEHICLE_SUPPLIER = (r"bestdrive", r"reifen", r"\bpneu", r"autoservice", r"kfz-?\s*werkst", r"\bwerkstatt", r"kfz-?service", r"autowerkstatt")
_VEH_LINE = re.compile("|".join(VEHICLE_LINES), re.I)
_VEH_SUPP = re.compile("|".join(VEHICLE_SUPPLIER), re.I)


def is_vehicle_text(line_text):
    return bool(_VEH_LINE.search(line_text or ""))


def is_vehicle_supplier(supplier_name):
    return bool(_VEH_SUPP.search(supplier_name or ""))


# telephone and internet: operators by name (whole words; "Salzburg AG" and the like are not operators) ...
TELECOM_SUPPLIER = (r"\ba1\b", r"hutchison", r"^drei\s*(austria|mobil\w*|gmbh|ag)?\s*$", r"\bdrei\s+(austria|mobil)", r"\bmagenta\b", r"t-mobile", r"telekom austria",
                    r"\byesss", r"\bspusu", r"\btele2\b", r"\bupc\b", r"kabelplus", r"liwest", r"\bmobilkom")
TELECOM_DOUBT = (r"energie", r"verkehr", r"\bbank\b", r"versicherung", r"stadtwerke")
# ... or by the words of the line (a device is not a tariff)
TELECOM_LINES = (r"grundentgelt", r"grundgeb[uü]hr", r"mobilfunk", r"handy-?\s*tarif", r"mobil-?\s*tarif", r"\broaming", r"\bsms\b",
                 r"gespr[aä]chsentgelt", r"\binternet", r"festnetz", r"nebenstelle", r"rufnummer", r"fax\s+online", r"datenvolumen",
                 r"\bsim\b", r"telefonie", r"telefongeb[uü]hr")
TELECOM_DEVICE = (r"smartphone", r"iphone", r"\brouter\b", r"hardware", r"zubeh[oö]r", r"ger[aä]t", r"\bkauf\b", r"\bhandy\b(?!-?\s*tarif)")
_TEL_SUPP = re.compile("|".join(TELECOM_SUPPLIER), re.I)
_TEL_DOUBT = re.compile("|".join(TELECOM_DOUBT), re.I)
_TEL_LINE = re.compile("|".join(TELECOM_LINES), re.I)
_TEL_DEVICE = re.compile("|".join(TELECOM_DEVICE), re.I)


def telecom_supplier(supplier_name):
    name = supplier_name or ""
    if not _TEL_SUPP.search(name):
        return ""
    return "doubt" if _TEL_DOUBT.search(name) else "yes"


def is_telecom_text(line_text):
    return bool(_TEL_LINE.search(line_text or ""))


def is_telecom_device(line_text):
    return bool(_TEL_DEVICE.search(line_text or ""))


# train and flight tickets ------------------------------------------------------------------------------
TRAVEL_LINES = (r"fahrkarte", r"einzelfahrt", r"sparschiene", r"standard-?\s*ticket", r"(zug|bahn|flug)-?\s*ticket", r"flugschein",
                r"\bflug\b", r"\bflüge\b", r"\bzugfahrt", r"\bbahnfahrt", r"[12]\.\s*klasse", r"sitzplatzreservierung",
                r"platzreservierung", r"\brailjet\b", r"\bnightjet\b", r"\b(oebb|öbb)\b")
TRAVEL_SUPPLIER = (r"\b(oebb|öbb)\b", r"[oö]sterreichische bundesbahnen", r"westbahn", r"\bvor\b", r"verkehrsverbund", r"wiener linien",
                   r"austrian airlines", r"lufthansa", r"ryanair", r"eurowings", r"wizz", r"laudamotion", r"flixbus", r"deutsche bahn", r"\bairlines?\b")
NOT_TRAVEL = (r"\btaxi\b", r"\buber\b", r"\bbolt\b", r"kilometergeld", r"\bkm-?geld\b", r"tankstelle", r"\bpkw\b", r"parkschein", r"parkgeb")
# places: a place outside Austria makes it a foreign trip, only Austrian places a domestic one
FOREIGN_PLACES = (r"deutschland", r"germany", r"frankfurt", r"\bfra\b", r"m[uü]nchen", r"muenchen", r"\bmuc\b", r"berlin", r"\bber\b",
                  r"hamburg", r"k[oö]ln", r"stuttgart", r"d[uü]sseldorf", r"\bdus\b", r"london", r"\blhr\b", r"paris", r"\bcdg\b", r"\brom\b",
                  r"rome", r"\bfco\b", r"mailand", r"milano", r"madrid", r"barcelona", r"z[uü]rich", r"zurich", r"\bzrh\b", r"genf", r"prag",
                  r"praha", r"budapest", r"br[uü]ssel", r"amsterdam", r"\bams\b", r"warschau", r"istanbul", r"new york", r"\bjfk\b",
                  r"schweiz", r"italien", r"frankreich", r"spanien", r"ungarn", r"tschechien", r"slowakei", r"bratislava", r"ljubljana",
                  r"laibach", r"zagreb", r"agram", r"venedig", r"verona", r"bozen", r"triest", r"salzburg\s*-\s*m[uü]nchen")
AUSTRIAN_PLACES = (r"\bwien\b", r"vienna", r"\bgraz\b", r"\blinz\b", r"salzburg", r"innsbruck", r"klagenfurt", r"villach", r"spittal",
                   r"st\.?\s*valentin", r"st\.?\s*p[oö]lten", r"bregenz", r"eisenstadt", r"\bwels\b", r"krems", r"leoben", r"bruck",
                   r"attnang", r"amstetten", r"\bmelk\b", r"neustadt", r"\bvie\b", r"\bgrz\b", r"\bsuedtirol\b", r"hbf", r"westbahnhof",
                   r"österreich", r"oesterreich", r"drau", r"millstatt")
_TRV_LINE = re.compile("|".join(TRAVEL_LINES), re.I)
_TRV_SUPP = re.compile("|".join(TRAVEL_SUPPLIER), re.I)
_NOT_TRV = re.compile("|".join(NOT_TRAVEL), re.I)
_FOREIGN = re.compile("|".join(FOREIGN_PLACES), re.I)
_AUSTRIAN = re.compile("|".join(AUSTRIAN_PLACES), re.I)


def is_travel_text(line_text):
    text = line_text or ""
    return bool(_TRV_LINE.search(text)) and not _NOT_TRV.search(text)


def is_travel_supplier(supplier_name):
    name = supplier_name or ""
    return bool(_TRV_SUPP.search(name)) and not _NOT_TRV.search(name)


def trip_place(line_text):
    """``"foreign"`` when a place outside Austria is named, ``"domestic"`` when only Austrian places are, else ``""``."""
    text = line_text or ""
    if _FOREIGN.search(text):
        return "foreign"
    if _AUSTRIAN.search(text):
        return "domestic"
    return ""


# fees of public authorities (stamp duty, administrative charges): no purchase tax, never the history of the supplier
OFFICIAL_FEE = (r"stempelgeb[uü]hr", r"bundesstempel", r"stempelmarke", r"verwaltungsabgabe", r"kommissionsgeb[uü]hr",
                r"eingabe(n)?geb[uü]hr", r"beilagengeb[uü]hr", r"zeugnisgeb[uü]hr", r"gerichtsgeb[uü]hr",
                r"bundesgeb[uü]hr", r"landesverwaltungsabgabe", r"geb[uü]hrengesetz", r"\bgebg\b",
                r"gem(\.|[aä](ss|ß))\s*tp\s*\d+", r"\btarifpost\s*\d+", r"\bstamp\s+duty\b")
_FEE = re.compile("|".join(OFFICIAL_FEE), re.I)


def is_official_fee(line_text):
    """A fee of a public authority: stamp duty, administrative charge, a charge under a tariff item (TP)."""
    return bool(_FEE.search(line_text or ""))
