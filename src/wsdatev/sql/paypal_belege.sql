-- JTL-Belege, an die PayPal-Zahlungen und -Erstattungen gehen können (nur Lesen).
-- Rechnungen zu Aufträgen von {von} bis {bis} mit Zahlungen (Transaktions-ID, Betrag),
-- dazu Gutschriften desselben Zeitraums mit ihrer Ursprungsrechnung.
-- Zeiten speichert JTL in deutscher Zeit; ausgegeben wird UTC.
-- zahlung_datum = Tag der JTL-Zahlung (tZahlung.dDatum).
-- zahlungsart = kZahlungsart der Rechnung, kunden_debitor = tKunde.nDebitorennr (0 = keine).
WITH a AS (
  SELECT kAuftrag, dErstellt, cExterneAuftragsnummer FROM Verkauf.tAuftrag
  WHERE dErstellt >= '{von}' AND dErstellt < '{bis}'
)
SELECT r.cRechnungsnr AS belegnr, 'RE' AS art, r.cRechnungsnr AS rechnung,
       CONVERT(varchar(40), COALESCE(z.fBetrag, e.fVkBruttoGesamt)) AS betrag,
       COALESCE(NULLIF(z.cExternalTransactionId, ''), u.cTransaktionID, '') AS transaktion_id,
       ISNULL(a.cExterneAuftragsnummer, '') AS ext_auftrag,
       CONVERT(varchar(19), a.dErstellt AT TIME ZONE 'W. Europe Standard Time' AT TIME ZONE 'UTC', 120) AS zeit_utc,
       CONVERT(varchar(12), r.kZahlungsart) AS zahlungsart,
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)) AS kunden_debitor,
       ISNULL(CONVERT(varchar(10), z.dDatum, 120), '') AS zahlung_datum,
       CONVERT(varchar(19), r.dErstellt AT TIME ZONE 'W. Europe Standard Time' AT TIME ZONE 'UTC', 120) AS re_erstellt_utc
FROM a
JOIN Verkauf.tAuftragRechnung ar ON ar.kAuftrag = a.kAuftrag
JOIN Rechnung.tRechnung r ON r.kRechnung = ar.kRechnung
LEFT JOIN Rechnung.tRechnungEckdaten e ON e.kRechnung = r.kRechnung
LEFT JOIN dbo.tZahlung z ON z.kRechnung = r.kRechnung
LEFT JOIN dbo.tZahlungsabgleichUmsatz u ON u.kZahlungsabgleichUmsatz = z.kZahlungsabgleichUmsatz
LEFT JOIN dbo.tKunde k ON k.kKunde = r.kKunde
UNION ALL
SELECT g.cGutschriftNr, 'GS', r.cRechnungsnr,
       CONVERT(varchar(40), g.fPreis), '', '',
       CONVERT(varchar(19), g.dErstellt AT TIME ZONE 'W. Europe Standard Time' AT TIME ZONE 'UTC', 120),
       CONVERT(varchar(12), r.kZahlungsart),
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)), '', ''
FROM dbo.tgutschrift g
JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = r.kKunde
WHERE g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
