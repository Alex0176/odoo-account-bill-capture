# Changelog

All notable changes of `account_bill_capture`. Versions follow the Odoo scheme `19.0.x.y.z`.

## 19.0.1.14.2

### Changed
- Postage rule: freight and packing now count as shipping costs: Fracht, Frachtkosten, Fracht & Verpackung(skosten), Verpackung, Verpackungspauschale, Transportkosten, Lieferkosten, Spedition(skosten), freight, packing (also with "anteilig"). Before, freight was left out on purpose. Only lines without a product; the tax stays as read (a line read without a tax stays without one).

## 19.0.1.14.1

### Added
- Readings in progress: a reading is marked as running for the time it takes (in a transaction of its own, so everybody sees it at once). Settings, Accounting, vendor bills shows *Readings in progress* (number and age of the oldest); `env["account.bill.capture.reading"].status()` returns `{"running": n, "oldest_seconds": s, "stale": n}` and `SELECT count(*) FROM account_bill_capture_reading WHERE started > now() at time zone 'utc' - interval '15 minutes'` does the same in SQL. Stop the service when it is 0; a mark older than 15 minutes is a leftover of a killed process and is counted as stale.

## 19.0.1.14.0

### Added
- Train and flight tickets: with the setting *Train and flight tickets* (off by default, per company) lines about train, local transport and flight tickets (Fahrkarte, Einzelfahrt, Sparschiene, Standard-Ticket, 1./2. Klasse, Flug, Flugticket, Sitzplatzreservierung ... or a supplier such as ÖBB, Westbahn, VOR, Wiener Linien, Austrian, Lufthansa, Ryanair, Eurowings, Wizz, Flixbus) go to the travel accounts: domestic (code 7340, the tax stays as read) or abroad (code 7341, no input tax, total unchanged). A line with a tax is domestic; without tax the places of the line decide (a place outside Austria: abroad, only Austrian places: domestic); when that is unclear nothing is booked and the line gets a hint. Taxi, Uber, kilometre allowance and car trips are not taken. Only lines without a product; after the vehicle and telephone rules, before the services rule. Supplier flag *Bills are tickets and trips*.

## 19.0.1.13.1

### Fixed
- A reading that is interrupted because the service is stopped or restarted (the tool ends with SIGTERM) no longer stores a failure on the bill: it stays queued and is read again. With `ai_translation_consensus` 19.0.1.5.1 the provider is not paused either.

## 19.0.1.13.0

### Added
- Telephone and internet: with the setting *Telephone and internet* (off by default, per company) bills of mobile and internet providers (A1, Hutchison Drei, Magenta, T-Mobile, Telekom Austria, Yesss, Spusu, Tele2, UPC, kabelplus, LIWEST; whole names only, an energy or transport company with "Telekommunikation" in its name is not one) and tariff lines (Grundentgelt, Grundgebühr, Mobilfunk, Handy-/Mobiltarif, Roaming, SMS, Gesprächsentgelt, Internet, Festnetz, Nebenstelle, Rufnummer, Fax Online, Datenvolumen, SIM, Telefonie) go to the telephone account (code 7380 "Telefon- und Internetgebühren", changeable). Devices (smartphone, router, hardware, accessories) stay as they are. Only lines without a product, the tax stays as read; it comes after the vehicle rule and before the services rule. Supplier flag *Bills are telephone and internet*.

## 19.0.1.12.0

### Added
- Vehicle costs of a company car: with the setting *Motor club bills* (code 7320, changeable) the lines without a product that are about a car go to the vehicle account with their tax as read: PKW, KFZ, SUV, Van, tyres, wheels, wheel change/wash, balancing, tyre deposit package, rims, Pickerl/§57a, oil change, inspection, brakes, car wash, vignette, toll, number plate, wipers, fuel; or because the supplier is a tyre dealer or garage (Bestdrive, Reifen, Pneu, Autoservice, Werkstatt). A "Autohaus" alone is not enough (it sells cars: fixed assets). The vehicle rule goes before the services rule. Supplier flag *Bills are vehicle costs*.

## 19.0.1.11.0

### Added
- Services: with the setting *Services* (off by default, per company) lines that are a service (Reparatur, Reinigung, Kalibrierung, Dokumentation, Wartung, Instandhaltung, Prüfung, Montage, Installation, Beratung, Schulung, Arbeitsstunden, Service, Einrichtung, Programmierung, Übersetzung, Gutachten, Entsorgung, also as stems like "Repar." or "Kalibr.", or the AI kind "service") go to the services account (code 5910 "Fremdleistungen", changeable, type expense with direct cost) instead of the purchase of goods. Only lines without a product; freight, transport and shipping are not services; every other account rule goes first. Goods lines of the same bill stay. The tax stays as read. Supplier flag *Bills are services*.

## 19.0.1.10.0

### Added
- Advertising: with the setting *Advertising expenses* (off by default, per company) lines about advertising (Werbung, Werbeaufwand, Werbeabgabe, Werbeschaltung, Inserat, Einschaltung, Banner, Plakat, Sponsoring, Marketing, a page size such as "1/4 Seite") go to the advertising account: suppliers from Austria (country Austria or an ATU number) to the domestic one (code 7660 "Werbeaufwand", the tax stays as read, the advertising levy is part of it), suppliers from abroad to the foreign one (code 7661, no input tax; a foreign line with a tax rate above 0 is not changed and gets a hint). Supplier of unknown country: not booked, a hint says why. Discount lines and other lines stay. Supplier flag *Bills are advertising* books all lines of that supplier. Codes are changeable, the names must fit (advertising, Werbung, Marketing), a missing account is created once.

## 19.0.1.9.2

### Added
- Driving schools without "Fahrschule" in the supplier name (a sole trader): when a line of the bill is a driving lesson or the like (Fahrstunde, Fahrausbildung, Fahrprüfung, Führerschein, Lenkberechtigung, Perfektionsfahrt, Code 95, C95, CE-Fahrstunden, Praxisstunde, WH-Praxis ...) EVERY line of the bill goes to the training account. The tax stays as read.
- Supplier flag *Bills are training (education)* (contact, tab Accounting): all lines of that supplier go to the training account, whatever the wording.

## 19.0.1.9.1

### Fixed
- Hospitality rule: restaurants are recognised by more supplier names (Gastronomie, Gastro, Pub, Bar, Café, Bistro, Imbiss, Heuriger, Brauhaus, Pizzeria, Buschenschank, Kantine, Konditorei, Eissalon, Ausschank, Catering). A name that also looks like a hotel, bank, pharmacy ... is not taken. For a recognised supplier all lines with 10 % or 20 % go to the hospitality accounts. Menu and drink words (Radler, Cola, Espresso, Kaffee, Bier, Wein, Schnitzel, Burger, Pommes, Sauce ...) count too, but only when at least two lines of the bill read like that.
- Account codes in charts with longer codes: the exact code is searched first, the long variant (7651 -> 765100) only when the exact code does not exist; the length of the chart is measured from expense accounts only (customer and vendor accounts do not count).

## 19.0.1.9.0

### Added
- The preview of the document next to a bill remembers rotation and zoom per document: a receipt turned and enlarged once opens readable every time (the viewer used to show it small and lying on its side). The setting is stored on the attachment, so everybody who opens the bill sees the same view. Only documents of accounting entries are remembered.

## 19.0.1.8.1

### Fixed
- Charts with longer account codes: the codes of the rules (7650, 7651, 7360, 7320, 7770, 2755 ...) are written to the length of the chart of the company (measured from the account codes of the company, for example 6: 7651 becomes 765100). Finding, creating and the hints use the full code. A code entered as long as the chart or longer stays as entered. Charts with 4 digits are not affected.

## 19.0.1.8.0

### Added
- Postage and shipping: with the setting *Postage and shipping* (off by default, per company) every line of a bill from a parcel or postal carrier (Österreichische Post, Deutsche Post, DHL, DPD, GLS, UPS, TNT, FedEx; whole names only, so "Hotel Erlebnis-Post" is not a carrier) and the shipping cost lines of other bills (Versandkosten, Versandpauschale, Versand und Verpackung, Porto, Postgebühr, Paketgebühr, Zustellgebühr, Lieferpauschale, Shipping) are proposed on the postage account (code 2755 "Postgebühren, Versandkosten", changeable). Freight is not taken, lines with a product stay as they are. The tax stays as read, total and tax of the bill do not change. A name that looks like a carrier and like something else (for example "GLS Bank") is not booked: the line gets a hint.

## 19.0.1.7.1

### Fixed
- The training account code is 7770 ("Aus- und Fortbildung") by default; 6660 is a payroll tax account in the Austrian chart. An old default of 6660 is changed to 7770 on update.
- Safety for all account rules (hospitality, accommodation, motor club, training): an existing account is used only when its name fits the purpose (Bewirtung, Nächtigung/Tagesgelder, PKW/Fahrzeug, Aus-/Fortbildung/Schulung). Under a code with a foreign name the rule books nothing and the line gets a hint and the bill a warning, so nobody is booked on a foreign account.

## 19.0.1.7.0

### Added
- Driving schools: with the setting *Driving school bills* (off by default, per company) the lines of a bill from a supplier whose name contains Fahrschule are proposed on the training account (code 6660 "Aus- und Fortbildungsaufwand", changeable) instead of the account of the supplier history. The tax stays as read (normally 20 %). Missing account: created once.

## 19.0.1.6.0

### Added
- Motor clubs: with the setting *Motor club bills* (off by default, per company) the lines of bills from ÖAMTC and ARBÖ (recognised by the supplier name: membership, club card, protection letter) are proposed on the vehicle account (code 7320 "PKW-Betriebsaufwand", changeable) without tax, whatever the history of the supplier says. The total of the bill stays as read. A line with a tax rate above 0 is not touched; petrol stations and garages are not affected.
- All account rules: an account that does not exist is created automatically, an archived one is used again, and the line gets the hint "Account created automatically" (and a note on the bill).

### Fixed
- The hospitality rule no longer fails when an account code setting is empty.

## 19.0.1.5.1

### Changed
- The local accommodation tax (Ortstaxe, Tourismusabgabe, Nächtigungsabgabe, Kurtaxe) without tax is now booked on the accommodation account too, and the line stays without tax although the account proposes one by default (total and tax of the bill stay as read). A local tax line with a tax rate other than 0 is left as it was.

## 19.0.1.5.0

### Added
- Accommodation: with the setting *Accommodation expenses* (off by default, per company) lines about an overnight stay (Übernachtung, Nächtigung, Zimmer, Logis, Beherbergung) with 10 % purchase tax are proposed on the accommodation account (code 7360 "Tages- und Nächtigungsgelder Inland", changeable). The local tax is handled in 19.0.1.5.1. Same behaviour as the hospitality rule: the account is found by code, created once when missing, takes precedence over the supplier history; a stay with breakfast is accommodation, not hospitality.

## 19.0.1.4.0

### Added
- Hospitality expenses: with the setting *Hospitality expenses* (off by default, per company) lines that read as meals or drinks (restaurant, Gasthaus, Abendessen, Getränke, Menü, Bewirtung ...) are proposed on a hospitality expense account chosen by the tax rate of the line: 20 % account code 7650, 10 % account code 7651 (codes changeable in the settings; the account is found by code in the company, never by a fixed id). Accommodation, local tax and similar lines are never taken. A missing account is created once (type expense, this company, the clear default purchase tax of that rate if there is one); a second run finds it and creates nothing. Nothing is posted.

## 19.0.1.3.0

### Added
- Recurring invoices (`auto_post` monthly, quarterly, yearly): the next draft now keeps the documents and the references of the posted one. The attachments of the predecessor (plain files; not mail attachments and not the generated invoice PDF) become own attachment rows of the new draft that point to the same stored file, so the file is not duplicated. A repeated run adds nothing (checked by checksum). The reference and a manually entered payment reference are copied too (Odoo leaves both empty); an automatic payment reference (the old invoice number) is not copied.

## 19.0.1.2.1

- Fix: a reading no longer fails with "could not serialize access due to concurrent update" when the draft is changed while the AI is reading. The draft is locked for the reading; remaining conflicts are repeated by Odoo instead of being stored as an error.

## 19.0.1.2.0 - 2026-12-11

### Added
- Password protected PDF bills: passwords and sender domains on the supplier contact (tab *Accounting*, visible to the accounting group only; stored as entered). A protected PDF that arrives through a mail alias from such a domain is stored without password; a draft with a known supplier is opened before it is read. Install `pycryptodome` for AES protected files: without it they are rewritten with poppler (`pdftocairo`), which drops files embedded in the PDF such as e-invoice XML.

## 19.0.1.1.0 - 2026-12-11

### Added
- A PDF or photo uploaded on the dashboard card of a cash, bank or credit card journal creates a draft vendor bill in the purchase journal, which can be read with AI. Before, Odoo created a journal entry without partner and lines. Setting *Receipts from cash, bank and credit card become vendor bills* (on by default, only when reading bills is switched on). Statement files are not affected. 
- Button *Enter as vendor bill* on an empty draft entry of such a journal that has a receipt: creates the vendor bill with a copy of the receipt. The entry itself is not changed or deleted.

### Fixed
- Supplier names with umlauts ("Österreichische ...") are found again: the candidate search uses the words as written, not the accent-folded tokens.
- When several purchase taxes share a rate, the one this supplier's earlier bills use most clearly is taken instead of leaving the tax empty (tested on 127 real positions: 127/127 identical to the hand-booked taxes).
- A position without any usable booking history no longer makes the draft fail with a database constraint error: it gets the expense account Odoo proposes for the supplier, the journal default or the product category default.

## 19.0.1.0.0 - 2026-11-13

First public release.

### Added
- Capture page `/bill-capture` (mobile friendly, no JavaScript framework) and menu *Accounting > Vendors > Capture a bill*.
  PDF, JPEG, PNG; HEIC is refused with a hint; size, count and time limits.
- Button *Read with AI* on draft vendor bills; strict JSON validation of the provider answer (never evaluated).
- Proposal: supplier (tax number, IBAN, fuzzy name), header, all positions, taxes from existing purchase taxes,
  account/product/tax from the supplier history, plausibility checks (sum, duplicate number, dates).
- Operating mode per company: Off / Manual / Automatic (queue job, 5 drafts per run, at most 3 attempts;
  fills the draft only, never posts, pays or mails).
- List *Bills to review* with a hints column and filters.
- Vendor prices on the product (`product.supplierinfo`) with undo, last bill and price in the vendor list.
- Selling price warning and the wizard *Adjust selling price...*.
- Log of every reading and price change.
- German translation (`de.po`), English source.
- Tests with a scripted provider (no network, no external AI service).

### Fixed during the visual review (before release)
- The required *Bill Date* blocked every header button of a fresh draft ("Missing required fields"), so *Read
  with AI* did nothing. With capture switched on the date is no longer required on the draft form (posting still
  needs it).
- The capture page ignored the user's language when the website module is installed (it followed the website
  language); it now uses the language of the user. Larger tap targets, readable links and result cards.
- *Bills to review*: one readable *Hints* column instead of eight narrow checkbox columns, positive totals,
  hints first so they stay visible on a phone.
- Margin warnings are listed in the hint box of the draft, not only in a hidden list column.
- The "several taxes with the same rate" hint names at most four taxes (charts with a dozen 20 % taxes made it
  unreadable).
- The proposal box uses a responsive grid (two columns on phones) instead of a wide table.

### Requires
- `ai_translation_consensus` 19.0.1.3.0 or newer (provider purposes and *read documents*).

### Notes
- Hook for a later feature (create a bill from a bank statement line) is documented in the README; not implemented.
