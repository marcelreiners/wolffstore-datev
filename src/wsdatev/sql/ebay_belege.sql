-- JTL-Belege für eBay (nur Lesen): Rechnungen zu Aufträgen von {von} bis {bis} mit externer Auftragsnummer
-- (eBay-Bestellnummer) und Gutschriften dieses Zeitraums zu solchen Rechnungen.
SELECT 'RE' AS art, r.cRechnungsnr AS belegnr, r.cRechnungsnr AS rechnung, a.cExterneAuftragsnummer AS ext_auftrag,
       CONVERT(varchar(40), ISNULL(e.fVkBruttoGesamt, 0)) AS betrag, '' AS datum
FROM Verkauf.tAuftrag a
JOIN Verkauf.tAuftragRechnung ar ON ar.kAuftrag = a.kAuftrag
JOIN Rechnung.tRechnung r ON r.kRechnung = ar.kRechnung
LEFT JOIN Rechnung.tRechnungEckdaten e ON e.kRechnung = r.kRechnung
WHERE r.kFirma = 1 AND a.dErstellt >= '{von}' AND a.dErstellt < '{bis}' AND a.cExterneAuftragsnummer LIKE '%-%-%'
UNION ALL
SELECT 'GS', g.cGutschriftNr, r.cRechnungsnr, ISNULL(r.cExterneAuftragsnummer, ''),
       CONVERT(varchar(40), g.fPreis), CONVERT(varchar(10), g.dErstellt, 120)
FROM dbo.tgutschrift g
JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
WHERE g.kFirma = 1 AND ISNULL(g.nStorno, 0) = 0 AND g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
  AND r.cExterneAuftragsnummer LIKE '%-%-%'
