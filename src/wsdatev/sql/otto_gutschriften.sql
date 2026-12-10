-- Gutschriften von {von} bis {bis} (exklusiv) mit OTTO-Auftragsnummer, für die Belegnummer
-- der OTTO-Erstattungen: externe Gutschriften (E-DE-…) und interne JTL-Gutschriften. Nur Lesen.
SELECT g.cGutschriftNr AS gutschrift, CONVERT(varchar(3), ISNULL(g.nIstExtern, 0)) AS extern,
       CONVERT(varchar(3), ISNULL(g.nStorno, 0)) AS storno,
       CONVERT(varchar(10), g.dErstellt, 120) AS datum,
       ISNULL(r.cExterneAuftragsnummer, '') AS auftrag
FROM dbo.tgutschrift g
LEFT JOIN Rechnung.tRechnung r ON r.kRechnung = g.kRechnung
WHERE g.kFirma = 1 AND g.dErstellt >= '{von}' AND g.dErstellt < '{bis}'
