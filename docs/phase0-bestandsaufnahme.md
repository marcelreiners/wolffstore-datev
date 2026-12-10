# Phase 0: Bestandsaufnahme (10.12.2026)

Nur Metadaten und Zählungen, keine Kundendatensätze. Vollständige Spaltenlisten liegen lokal
auf dem Wolffstore-Rechner (`C:\Sammelordner_Team\JTL2Datev\wsdatev_phase0_schema.txt`).

## Systeme

- JTL-Wawi 1.11.10.0, SQL Server 2017 (14.0.3570.2), Datenbank `eazybusiness`, WS-Instanz.
- Zugriff nur lesend über den Login für Claude (DPAPI-geschützte Zugangsdatei auf dem Rechner).
- JTL2Datev 1.41.24, Export „JERA2FIBU“, Herkunft-Kz „JE“.

## Bisherige DATEV-Exporte

- EXTF 700, Buchungsstapel Kategorie 21 Formatversion 12, 124 Spalten + abschließendes `;`.
- Debitoren/Kreditoren Kategorie 16 Formatversion 5, 254 Spalten.
- Je Modul und Monat ein ZIP; Verkauf enthält Buchungsstapel + DebKred-Stammdaten.
- Kein Belegtransfer (keine document.xml, DATEVPDF leer).
- Vorlagen der Kopfzeilen: `config/extf_buchungsstapel_kopf.csv`, `config/extf_debkred_kopf.csv`.

## Rechnungen November 2026 (Rechnung.tRechnung, dErstellt)

| Kanal (kPlattform / Shop) | Rechnungen |
| --- | --- |
| 8 Weitere Verkaufskanäle / Shop 71 OTTO | 1184 |
| 51 Amazon.de | 693 |
| 2 Onlineshop / Shop 85 | 628 |
| 162 DE Channel | 131 |
| 1 JTL-Wawi (manuell) | 130 |
| 31 ebay.de | 86 |
| 2 Onlineshop / Shop 78 | 38 |
| 2 Onlineshop / Shop 25 | 8 |
| 8 Weitere Verkaufskanäle / Shop 79 TikTok Shop | 6 |
| 9 RestAPI | 2 |
| 32 ebay.com | 1 |
| **Summe** | **2907** |

- Storniert 8, externe Rechnungen (`nIstExterneRechnung <> 0`) 1184 = genau die OTTO-Rechnungen.
- Alle bei kFirma 1 (Wolffstore GmbH); 91 Firmen in `dbo.tfirma`, im November nur kFirma 1 aktiv.
- Lieferland laut `cVersandlandISO`: 100 % DE. Währung: 100 % EUR.
- Gutschriften (`dbo.tgutschrift`): 154. `Rechnung.tRechnungKorrektur`: 0 im November.
- Externe Belege (`Rechnung.tExternerBeleg`): 1 (Amazon.de).

## Relevante Tabellen

- Kopf: `Rechnung.tRechnung` (47 Spalten), `Rechnung.tRechnungEckdaten`, `Rechnung.tRechnungAdresse`
- Positionen: `Rechnung.tRechnungPosition` (fVkNetto, fMwSt, fRabatt, nType, kSteuerschluessel, fWertNetto/BruttoGesamtFixiert)
- Gutschriften: `dbo.tgutschrift`, `dbo.tGutschriftPos`, `dbo.tGutschriftStorno`
- Storno: `Rechnung.tRechnungStorno`
- Steuer: `dbo.tSteuerschluessel`, `dbo.tSteuersatz`, `dbo.tSteuerzone`, `dbo.tSteuerzoneLand`, `dbo.tSteuerklasse`
- Zahlungen: `dbo.tZahlung`, `dbo.tZahlungsart`, `dbo.tZahlungsabgleichUmsatz`
- Amazon: `Amazon.tVcs`, `Amazon.tVcsLite`, `Amazon.tVcsSelfInvoice`, `Amazon.lvAmazonAbrechnungsdaten(Pos)`
- Stammdaten: `dbo.tPlattform`, `dbo.tShop`, `dbo.tland`, `dbo.tWaehrung`, `dbo.tfirma`

## Offene Punkte

1. Lieferland 100 % DE: stimmt das, oder steht das Zielland in einem anderen Feld (Lieferadresse)?
2. OTTO-Rechnungen sind extern (`nIstExterneRechnung`): wie hat JTL2Datev sie gebucht?
3. Nur kFirma 1 exportieren?
