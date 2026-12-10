# Datenabruf je Plattform (Stand 10.12.2026)

Ziel: Rohdaten je Anbieter, Konto und Monat lokal ablegen (`exports/rohdaten/...` mit
`manifest.json`), Buchungslogik arbeitet nur auf diesen Rohdaten.
Befehl: `wsdatev abruf <anbieter> --monat JJJJ-MM [--konto N]`.

| Anbieter | Weg | Stand | Risiko / offen |
| --- | --- | --- | --- |
| PayPal | REST Transaction Search (`/v1/reporting/transactions`, max. 31 Tage je Abfrage, nur `transaction_info`) | Code + Tests, ungetestet gegen echte API | REST-App mit Berechtigung „Transaction Search“ nötig; JTL2Datev nutzt bisher eigenen API-Zugang |
| Amazon (4 Konten) | SP-API Reports, Typ `GET_V2_SETTLEMENT_REPORT_DATA_FLAT_FILE`, private App mit Selbstautorisierung | Code + Tests, ungetestet | Developer-Registrierung; Berichte nur 90 Tage abrufbar; Freigabe je Konto |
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
