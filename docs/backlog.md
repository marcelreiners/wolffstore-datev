# Backlog

## Später: Modul Billbee (wolffstore_gmbh)

Auf Wunsch von Marcel (10.12.2026) als eigenes Modul, nach den übrigen Modulen.

- Amazon-Konto wolffstore_gmbh hängt an Billbee, nicht an JTL. Billbee schreibt die Rechnungen.
- Heute: Marcel zieht einen DATEV-Export aus Billbee und lädt Amazon-Rechnungen und
  Auszahlungen manuell herunter.
- Umfang:
  - Rechnungen/Gutschriften aus Billbee (Billbee-API oder dessen DATEV-Export einlesen)
  - Amazon-Abrechnungen und Auszahlungen des Kontos wolffstore_gmbh (SP-API, Abrufmodul
    `wsdatev.abruf.amazon` vorhanden, oder Berichts-Download)
  - Kontierung wie die übrigen Amazon-Konten, eigener Debitor/Geldkonto mit Steuerberater klären
- CRAZE Toys hängt am selben Amazon-Account, wird nur für einen Kunden betreut und NICHT exportiert.
