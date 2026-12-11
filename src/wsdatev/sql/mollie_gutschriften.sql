-- Gutschriften von {von} bis {bis} (exklusiv) für Mollie-Erstattungen: Nummer, Betrag, Tag, Rechnung,
-- Mollie-ID der Rechnungszahlung (falls vorhanden), Zahlungsart und Kunden-Debitor der Rechnung. Nur Lesen.
SELECT g.cGutschriftNr AS gutschrift, CONVERT(varchar(40), g.fPreis) AS betrag,
       CONVERT(varchar(10), g.dErstellt, 120) AS datum, ISNULL(r.cRechnungsnr, '') AS rechnung,
       ISNULL((SELECT TOP 1 z.cExternalTransactionId FROM dbo.tZahlung z
               WHERE z.kRechnung = r.kRechnung AND z.cExternalTransactionId LIKE 'tr[_]%'), '') AS transaktion_id,
       CONVERT(varchar(12), ISNULL(r.kZahlungsart, 0)) AS zahlungsart,
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)) AS kunden_debitor
FROM dbo.tgutschrift g
LEFT JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = r.kKunde
WHERE g.kFirma = 1 AND ISNULL(g.nStorno, 0) = 0 AND g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
