-- JTL-Belege für Shopify Payments (nur Lesen): Rechnungen mit Zahlung 'shopify:<id>' oder externer
-- Auftragsnummer SW…, Aufträge von {von} bis {bis}; dazu Gutschriften dieses Zeitraums zu solchen Rechnungen.
-- transaktion_id ohne Präfix 'shopify:', ext_auftrag = Shopify-Bestellname ohne '#'.
WITH re AS (
  SELECT r.kRechnung, r.cRechnungsnr, r.kZahlungsart, r.kKunde, ISNULL(r.cExterneAuftragsnummer, '') AS ext
  FROM Rechnung.tRechnung r
  WHERE r.kFirma = 1 AND r.dErstellt >= '{von}' AND r.dErstellt < '{bis}'
    AND (r.cExterneAuftragsnummer LIKE 'SW[0-9]%'
         OR EXISTS (SELECT 1 FROM dbo.tZahlung z WHERE z.kRechnung = r.kRechnung
                    AND z.cExternalTransactionId LIKE 'shopify:%'))
)
SELECT 'RE' AS art, re.cRechnungsnr AS belegnr, re.cRechnungsnr AS rechnung, re.ext AS ext_auftrag,
       ISNULL((SELECT TOP 1 SUBSTRING(z.cExternalTransactionId, 9, 40) FROM dbo.tZahlung z
               WHERE z.kRechnung = re.kRechnung AND z.cExternalTransactionId LIKE 'shopify:%'), '') AS transaktion_id,
       CONVERT(varchar(40), ISNULL(e.fVkBruttoGesamt, 0)) AS betrag,
       CONVERT(varchar(12), ISNULL(re.kZahlungsart, 0)) AS zahlungsart,
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)) AS kunden_debitor, '' AS datum
FROM re
LEFT JOIN Rechnung.tRechnungEckdaten e ON e.kRechnung = re.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = re.kKunde
UNION ALL
SELECT 'GS', g.cGutschriftNr, r.cRechnungsnr, ISNULL(r.cExterneAuftragsnummer, ''), '',
       CONVERT(varchar(40), g.fPreis), CONVERT(varchar(12), ISNULL(r.kZahlungsart, 0)),
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)), CONVERT(varchar(10), g.dErstellt, 120)
FROM dbo.tgutschrift g
JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = r.kKunde
WHERE g.kFirma = 1 AND ISNULL(g.nStorno, 0) = 0 AND g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
  AND (r.cExterneAuftragsnummer LIKE 'SW[0-9]%'
       OR EXISTS (SELECT 1 FROM dbo.tZahlung z WHERE z.kRechnung = r.kRechnung
                  AND z.cExternalTransactionId LIKE 'shopify:%'))
