-- Abrechnungen eines Monats: jede Abrechnung der Konten {kusers}, die eine Position im Monat
-- hat oder im Vormonat bis Folgemonat ausgezahlt wurde. Platzhalter füllt wsdatev.jtl.
WITH s AS (SELECT SettlementID, kUser, DepositDate FROM dbo.pf_amazon_settlement WHERE kUser IN ({kusers})),
x AS (SELECT DISTINCT p.SettlementID FROM dbo.pf_amazon_settlementpos p JOIN s ON s.SettlementID = p.SettlementID
      WHERE (p.PostedDateTime >= '{von}' AND p.PostedDateTime < '{bis}')
         OR (s.DepositDate >= '{einz_von}' AND s.DepositDate < '{einz_bis}'))
