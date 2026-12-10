-- Alle JTL-Zahlungsarten mit Zahlungen der letzten {tage} Tage (Anzahl, Summe, letzte Zahlung). Nur Lesen.
SELECT CONVERT(varchar(12), za.kZahlungsart) AS id, ISNULL(za.cName, '') AS name,
       CONVERT(varchar(12), COUNT(z.kZahlung)) AS anzahl,
       CONVERT(varchar(40), ISNULL(SUM(z.fBetrag), 0)) AS summe,
       ISNULL(CONVERT(varchar(10), MAX(z.dDatum), 120), '') AS letzte
FROM dbo.tZahlungsart za
LEFT JOIN dbo.tZahlung z ON z.kZahlungsart = za.kZahlungsart AND z.dDatum >= DATEADD(day, -{tage}, GETDATE())
GROUP BY za.kZahlungsart, za.cName
