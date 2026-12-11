-- JTL-Belege für eBay (nur Lesen): Aufträge von {von} bis {bis} mit externer Auftragsnummer (eBay-Bestellnummer)
-- und ihre Rechnung (art RE) bzw. ohne Rechnung die Auftragsnummer (art AU); dazu Gutschriften dieses Zeitraums
-- zu solchen Rechnungen. Rechnung.tRechnung hat kein kFirma -> über tFirmaHistory. storniert = 1, wenn die Rechnung
-- bis zum Stichtag storniert war; storno_gs = deren Storno-Gutschrift (SR…). {stand} (exklusiv) = Stichtag: nur Rechnungen/Gutschriften, die bis dahin angelegt waren (wie JTL2Datev
-- zum Zeitpunkt der Stapelerstellung); Gutschriften unabhängig vom Monat der Erstattung.
SELECT CASE WHEN r.kRechnung IS NULL THEN 'AU' ELSE 'RE' END AS art,
       COALESCE(r.cRechnungsnr, a.cAuftragsNr) AS belegnr, ISNULL(r.cRechnungsnr, '') AS rechnung,
       a.cExterneAuftragsnummer AS ext_auftrag,
       CONVERT(varchar(40), ISNULL(e.fVkBruttoGesamt, 0)) AS betrag, '' AS datum,
       CASE WHEN rs.kRechnung IS NULL THEN '0' ELSE '1' END AS storniert, ISNULL(sg.cGutschriftNr, '') AS storno_gs
FROM Verkauf.tAuftrag a
LEFT JOIN Verkauf.tAuftragRechnung ar ON ar.kAuftrag = a.kAuftrag
LEFT JOIN Rechnung.tRechnung r ON r.kRechnung = ar.kRechnung AND r.dErstellt < '{stand}'
LEFT JOIN Rechnung.tRechnungStorno rs ON rs.kRechnung = r.kRechnung AND rs.dStorniert < '{stand}'
LEFT JOIN dbo.tgutschrift sg ON sg.kGutschrift = rs.kStornoGutschrift
LEFT JOIN dbo.tFirmaHistory fh ON fh.kFirmaHistory = r.kFirmaHistory
LEFT JOIN Rechnung.tRechnungEckdaten e ON e.kRechnung = r.kRechnung
WHERE a.dErstellt >= '{von}' AND a.dErstellt < '{bis}' AND a.cExterneAuftragsnummer LIKE '[0-9][0-9]-%-%'
  AND (r.kRechnung IS NULL OR fh.kFirma = 1)
UNION ALL
SELECT 'GS', g.cGutschriftNr, r.cRechnungsnr, ISNULL(r.cExterneAuftragsnummer, ''),
       CONVERT(varchar(40), g.fPreis), CONVERT(varchar(10), g.dErstellt, 120), '0', ''
FROM dbo.tgutschrift g
JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
WHERE g.kFirma = 1 AND ISNULL(g.nStorno, 0) = 0 AND g.dErstellt >= '{von}' AND g.dErstellt < '{stand}'
  AND r.cExterneAuftragsnummer LIKE '[0-9][0-9]-%-%'
