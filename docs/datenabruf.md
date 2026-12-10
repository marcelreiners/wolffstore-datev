# Datenabruf je Plattform (Stand 10.12.2026)

Ziel: Rohdaten je Anbieter, Konto und Monat lokal ablegen (`exports/rohdaten/...` mit
`manifest.json`), Buchungslogik arbeitet nur auf diesen Rohdaten.
Befehl: `wsdatev abruf <anbieter> --monat JJJJ-MM [--konto N]`.

## Befund WS-Datenbank (10.12.2026)

JTL legt einen Teil der Abrechnungen schon selbst ab (nur lesend geprüft):

- Amazon: `dbo.pf_amazon_settlement` (1.583 Abrechnungen) und `dbo.pf_amazon_settlementpos`
  (395.441 Positionen), Kostenarten über `Amazon.tSettlementPosKostentypen`. Zwei Amazon-Konten
  aktiv (kUser 3 bis 09.12.2026, kUser 14 seit 08/2026). Kopfbetrag = Summe Positionen seit 09/2026.
  -> Für diese Konten aus der DB lesen, SP-API nur für die beiden nicht angebundenen Konten.
- Bank/PayPal: `dbo.tZahlungsabgleichUmsatz` (174.287 Umsätze, Nov 2026: 1.057), Module 8 und 1015
  Bank, 1012 vermutlich PayPal mit Gebühren, 1018 nur Eingänge. Modul 1019 ohne Moduleintrag
  (20.738 Umsätze bis 23.05.2026).
- OTTO, Kaufland, TikTok, Temu: nur Aufträge (SCX), keine Abrechnungen. eBay: keine Auszahlungen/Gebühren.
  Shopify, Zalando, Mollie, Stripe, Klarna: keine Tabellen.
- Auffällig: Zahlungsart „Bar“ im Nov 2026 mit 37 Zahlungen über 678.598,84, fast alle aus dem
  Zahlungsabgleich (vermutlich falsche Zahlungsart). Sicherungstabellen `zz_bak_20261202b_*`,
  `zz_bak_20261204_amazon_extern`.

Amazon-Konten laut Marcel (10.12.): MoreWolff (Account Jägermeister-Deutschland), smartwash, wolffstore_gmbh.
CRAZE Toys hängt am wolffstore_gmbh-Account, wird nur für einen Kunden betreut und NICHT exportiert.

## Weg je Anbieter

| Anbieter | Weg | Stand | Risiko / offen |
| --- | --- | --- | --- |
| PayPal | REST Transaction Search (`/v1/reporting/transactions`, max. 31 Tage je Abfrage, nur `transaction_info`) | Code + Tests, ungetestet gegen echte API | REST-App mit Berechtigung „Transaction Search“ nötig; JTL2Datev nutzt bisher eigenen API-Zugang |
| Amazon (3 Konten) | MoreWolff (kUser 3) und smartwash (kUser 14) aus JTL-DB (pf_amazon_settlement); wolffstore_gmbh läuft über Billbee (zurückgestellt), später ggf. SP-API Reports, Typ `GET_V2_SETTLEMENT_REPORT_DATA_FLAT_FILE`, private App mit Selbstautorisierung | Code + Tests, ungetestet | Developer-Registrierung; Berichte nur 90 Tage abrufbar; Freigabe je Konto |
| eBay (2 Konten) | Sell Finances API (`getTransactions`, `getPayouts`) | offen | für EU-Verkäufer laut Drittquelle digitale Signatur nötig, prüfen |
| Mollie | Settlements/Balances API | offen | API-Key liegt in alter Konfiguration |
| Stripe | Balance Transactions / Payouts | offen | sporadisch genutzt |
| Shopify | Admin-API, Shopify Payments Payouts/Balance Transactions | offen | sporadisch genutzt |
| OTTO | Receipts-API v3 liefert Belege, keine Auszahlungen gefunden | offen | Auszahlungen vermutlich weiter Datei (heute manuell) |
| Kaufland | Seller API v2: Bestellungen/Rechnungen; Abrechnung per API nicht gefunden | offen | Doku nur mit Seller-Login |
| Zalando | Abrechnungsdatei im Partnerportal, evtl. SFTP | offen | Doku nur mit Partner-Login |

Quellen: developer-docs.amazon.com/sp-api (self-authorization, report-type-values-settlement),
developer.ebay.com/api-docs/sell/finances, api.otto.market/docs/functional-interfaces/receipts,
sellerapi-playground.kaufland.com, partner.zalando.com/university/pp/accounting-and-payments.
