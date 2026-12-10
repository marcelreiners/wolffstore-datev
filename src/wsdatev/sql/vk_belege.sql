-- Kundenname: das Lese-Login darf die Namensspalten nicht lesen, daher leer (Buchungstext leer).
-- Verkaufsbelege der Wolffstore GmbH (kFirma 1) mit Rechnungsdatum von {von} bis {bis} (exklusiv):
-- Rechnungen je Steuersatz (Summe der Positionen brutto) und Gutschriften/Storno-Gutschriften.
-- Nur Lesen. Name und Zahlungsart werden nur für Buchungstext/Zusatzinformation gebraucht
-- und bleiben in der lokalen Ausgabe.
WITH re AS (
  SELECT r.kRechnung, r.cRechnungsnr, r.dErstellt, r.dLeistungsdatum, r.kPlattform, r.nStorno,
         r.nIstExterneRechnung, r.cExterneAuftragsnummer, r.kKunde, r.cKundennr, r.kKundengruppe,
         COALESCE(r.kZahlungsart,
         (SELECT TOP 1 zz.kZahlungsart FROM dbo.tZahlung zz WHERE zz.kRechnung = r.kRechnung AND zz.kZahlungsart IS NOT NULL ORDER BY zz.kZahlung),
         (SELECT TOP 1 aa.kZahlungsart FROM Verkauf.tAuftragRechnung arr JOIN Verkauf.tAuftrag aa ON aa.kAuftrag = arr.kAuftrag
          WHERE arr.kRechnung = r.kRechnung AND aa.kZahlungsart IS NOT NULL)) AS kZahlungsart, r.cZahlungsart, r.nSteuereinstellung,
         CASE WHEN ISNULL(r.cKundeUstId, '') <> '' THEN 1 ELSE 0 END AS hat_ustid,
         ISNULL(r.cKundeUstId, '') AS ustid
  FROM Rechnung.tRechnung r
  JOIN dbo.tFirmaHistory fh ON fh.kFirmaHistory = r.kFirmaHistory AND fh.kFirma = 1
  WHERE r.dErstellt >= '{von}' AND r.dErstellt < '{bis}' AND r.nIstEntwurf = 0 AND r.nIstProforma = 0
),
pos AS (
  SELECT p.kRechnung, p.fMwSt, SUM(pe.fVKBruttoGesamt) AS brutto,
         COUNT(*) OVER (PARTITION BY p.kRechnung) AS saetze
  FROM Rechnung.tRechnungPosition p
  JOIN Rechnung.tRechnungPositionEckdaten pe ON pe.kRechnungPosition = p.kRechnungPosition
  JOIN re ON re.kRechnung = p.kRechnung
  GROUP BY p.kRechnung, p.fMwSt
)
SELECT 'RE' AS art, re.cRechnungsnr AS belegnr, ISNULL(re.cExterneAuftragsnummer, '') AS ext_auftrag,
       CONVERT(varchar(10), re.dErstellt, 120) AS belegdatum,
       ISNULL(CONVERT(varchar(10), re.dLeistungsdatum, 120), '') AS leistungsdatum,
       CONVERT(varchar(12), ISNULL(re.kPlattform, 0)) AS plattform, CONVERT(varchar(3), re.nIstExterneRechnung) AS extern,
       ISNULL(re.cKundennr, '') AS kundennr, CONVERT(varchar(12), ISNULL(re.kKundengruppe, 0)) AS kundengruppe,
       CONVERT(varchar(12), ISNULL(re.kZahlungsart, 0)) AS zahlungsart, ISNULL(NULLIF(re.cZahlungsart, ''), ISNULL(za.cName, '')) AS zahlungsart_name,
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)) AS kunden_debitor,
       ISNULL((SELECT TOP 1 la.cISO FROM Rechnung.tRechnungAdresse la WHERE la.kRechnung = re.kRechnung
               ORDER BY CASE WHEN la.nTyp = 0 THEN 0 ELSE 1 END), '') AS lieferland,
       re.ustid, CONVERT(varchar(12), ISNULL(re.nSteuereinstellung, 0)) AS steuereinstellung,
       CONVERT(varchar(12), CAST(pos.fMwSt AS decimal(5, 2))) AS steuersatz, CONVERT(varchar(40), CASE WHEN pos.saetze = 1 AND e.fVkBruttoGesamt IS NOT NULL
                               THEN e.fVkBruttoGesamt ELSE pos.brutto END) AS brutto,
       '' AS bezug_re, '' AS re_steuersatz,
       ISNULL((SELECT TOP 1 a.cAuftragsNr FROM Verkauf.tAuftragRechnung ar JOIN Verkauf.tAuftrag a ON a.kAuftrag = ar.kAuftrag
               WHERE ar.kRechnung = re.kRechnung), '') AS auftragsnr,
       '' AS kundenname
FROM re JOIN pos ON pos.kRechnung = re.kRechnung
LEFT JOIN Rechnung.tRechnungEckdaten e ON e.kRechnung = re.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = re.kKunde
LEFT JOIN dbo.tZahlungsart za ON za.kZahlungsart = re.kZahlungsart
UNION ALL
SELECT CASE WHEN g.nStornoTyp = 1 THEN 'SR' ELSE 'GS' END, g.cGutschriftNr, ISNULL(r.cExterneAuftragsnummer, ''),
       CONVERT(varchar(10), g.dErstellt, 120), ISNULL(CONVERT(varchar(10), r.dLeistungsdatum, 120), ''),
       CONVERT(varchar(12), ISNULL(g.kPlattform, 0)), CONVERT(varchar(3), ISNULL(g.nIstExtern, 0)),
       COALESCE(r.cKundennr, k.cKundenNr, ''), CONVERT(varchar(12), COALESCE(r.kKundengruppe, k.kKundengruppe, 0)),
       CONVERT(varchar(12), ISNULL(COALESCE(r.kZahlungsart,
         (SELECT TOP 1 zz.kZahlungsart FROM dbo.tZahlung zz WHERE zz.kRechnung = r.kRechnung AND zz.kZahlungsart IS NOT NULL ORDER BY zz.kZahlung),
         (SELECT TOP 1 aa.kZahlungsart FROM Verkauf.tAuftragRechnung arr JOIN Verkauf.tAuftrag aa ON aa.kAuftrag = arr.kAuftrag
          WHERE arr.kRechnung = r.kRechnung AND aa.kZahlungsart IS NOT NULL)), 0)),
       ISNULL(NULLIF(r.cZahlungsart, ''), ISNULL(za.cName, '')),
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)),
       ISNULL((SELECT TOP 1 la.cISO FROM Rechnung.tRechnungAdresse la WHERE la.kRechnung = r.kRechnung
               ORDER BY CASE WHEN la.nTyp = 0 THEN 0 ELSE 1 END), ''),
       ISNULL(g.cKundeUstId, ''), CONVERT(varchar(12), ISNULL(r.nSteuereinstellung, 0)),
       CONVERT(varchar(12), CAST(g.fMwSt AS decimal(5, 2))), CONVERT(varchar(40), g.fPreis),
       ISNULL(r.cRechnungsnr, ''),
       COALESCE((SELECT TOP 1 CONVERT(varchar(12), CAST(p.fMwSt AS decimal(5, 2)))
               FROM Rechnung.tRechnungPosition p JOIN Rechnung.tRechnungPositionEckdaten pe ON pe.kRechnungPosition = p.kRechnungPosition
               WHERE p.kRechnung = r.kRechnung GROUP BY p.fMwSt ORDER BY SUM(pe.fVKBruttoGesamt) DESC),
              (SELECT CONVERT(varchar(12), CAST(MAX(gp.fMwSt) AS decimal(5, 2)))
               FROM dbo.tGutschriftPos gp WHERE gp.tGutschrift_kGutschrift = g.kGutschrift), ''),
       ISNULL((SELECT TOP 1 a.cAuftragsNr FROM Verkauf.tAuftragRechnung ar JOIN Verkauf.tAuftrag a ON a.kAuftrag = ar.kAuftrag
               WHERE ar.kRechnung = r.kRechnung), ''),
       ''
FROM dbo.tgutschrift g
LEFT JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = g.kKunde
LEFT JOIN dbo.tZahlungsart za ON za.kZahlungsart = r.kZahlungsart
WHERE g.kFirma = 1 AND g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
