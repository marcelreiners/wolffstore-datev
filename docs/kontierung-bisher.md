# Bisherige Kontierung durch JTL2Datev (Analyse 10.12.2026)

Abgeleitet aus Aggregaten der Exporte VK-Belege 11/2026 und OTTO 10/2026 sowie der WS-Datenbank.
Keine Einzeldaten von Endkunden. Kontenrahmen: SKR04 (Erlöse 4xxx).

## Lieferland und Steuer

- `Rechnung.tRechnung.cVersandlandISO` ist das Versandland (Lager, immer DE), **nicht** das Zielland.
- Zielland = `Rechnung.tRechnungAdresse.cISO` mit `nTyp = 0` (Lieferadresse); `nTyp = 1` ist die Rechnungsadresse.
- November 2026: 2.803 DE, 104 Ausland (AT 81, LU 6, GR 3, DK 2, PL 2, FR 2, je 1 AE, FI, BG, EE, HU, RS, IT, NL).
- OSS wird mit dem Steuersatz des Ziellands berechnet (AT 20 %, LU 17 %, DK 25 %, GR 24 %, IT 22 % ...).
- `cKundeUstId` bei 38 Rechnungen gesetzt; 4 Werte sehen nicht wie USt-IDs aus (Prüfung nötig).
- `cUstId` = eigene USt-ID (DE).

## Debitoren je Kanal (Sammeldebitoren)

| Kanal | Debitor | Belegfeld 1 |
| --- | --- | --- |
| JTL-Wawi manuell | 20000 | JTL-Rechnungsnummer |
| Amazon | 20001 | Amazon-Bestellnummer (999-9999999-9999999) statt Rechnungsnummer |
| Onlineshop (Shopify) | 20300 | JTL-Rechnungsnummer |
| eBay | 20400 | JTL-Rechnungsnummer |
| OTTO | 20450 | OTTO-Rechnungsnummer R-DE-244105037-JJJJ-nnnn |
| Docmorris-Shop | 20500 | JTL-Rechnungsnummer |
| DE Channel | 20600 | JTL-Rechnungsnummer |
| B2B/Dienstleistung | Einzeldebitoren 10xxx, 11100 | gegen 4409 |

## Erlöskonten

| Fall | Konto |
| --- | --- |
| Inland 19 % | 4400 |
| Inland 7 % | 4300 |
| B2B/Dienstleistung | 4409 |
| OSS AT / LU / DK / GR | 4016 / 4013 / 4003 / 4007 |
| OSS weitere | 4002, 4006 |
| IGL mit USt-ID (z. B. GR, NL) | 4125 |

BU-Schlüssel wird im VK-Stapel nie gesetzt (Automatikkonten). Bei OSS sind
„EU-Land und UStID (Bestimmung)“ (70 Zeilen) und „EU-Steuersatz (Bestimmung)“ (58 Zeilen) befüllt.

## OTTO

- Rechnungen werden von OTTO erstellt (`nIstExterneRechnung`), aber normal im VK-Stapel gebucht:
  20450 an 4400 (Soll), Gutschriften 20450 an 4400 (Haben).
- Zahlungsseite im OTTO-Stapel: Geldkonto 1865 an 20450; Gebühren 1865/5905 mit BU 401;
  1865/7110; Auszahlungen 1865/1461; 1865/3630.

## Format der Datenzeilen

- Zahlfelder ohne Anführungszeichen, Textfelder (auch leere) in Anführungszeichen; 125 Felder je Zeile.
- Immer befüllt: Umsatz, S/H, Konto, Gegenkonto, Belegdatum, Belegfeld 1, Buchungstext, Festschreibung,
  Veranlagungsjahr; fast immer Leistungsdatum und Zusatzinformationen 1–8.

## Offen

- Der VK-Export 11/2026 enthält nur Belege bis 20.11. (Teilexport?). Für den Vergleich vollständigen Monat nehmen.
- Inhalte der Zusatzinformationen 1–8 (Art) klären: welche Infos JTL2Datev dort ablegt.
- Konten 4002/4006 welchem Land, und Drittland (AE, RS) welches Konto.
