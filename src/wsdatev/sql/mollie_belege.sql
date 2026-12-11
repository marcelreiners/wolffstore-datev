-- JTL-Zahlungen mit Mollie-Transaktions-ID (tr_…) von {von} bis {bis}: Rechnung, Zahlungsart, Debitor. Nur Lesen.
SELECT z.cExternalTransactionId AS transaktion_id, ISNULL(r.cRechnungsnr, '') AS belegnr,
       CONVERT(varchar(12), COALESCE(r.kZahlungsart, z.kZahlungsart, 0)) AS zahlungsart,
       CONVERT(varchar(12), ISNULL(k.nDebitorennr, 0)) AS kunden_debitor
FROM dbo.tZahlung z
LEFT JOIN Rechnung.tRechnung r ON r.kRechnung = z.kRechnung
LEFT JOIN dbo.tKunde k ON k.kKunde = r.kKunde
WHERE z.cExternalTransactionId LIKE 'tr[_]%' AND z.dDatum >= '{von}' AND z.dDatum < '{bis}'
