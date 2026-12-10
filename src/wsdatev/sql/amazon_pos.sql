SELECT CAST(p.SettlementID AS varchar(20)) settlement_id, s.kUser kuser, p.TransactionType transaction_type,
       p.OrderID order_id, p.MarketplaceName marketplace, p.AmountType amount_type,
       p.AmountDescription amount_description, CONVERT(varchar(40), p.Amount) amount,
       CONVERT(varchar(19), p.PostedDateTime, 120) posted_date
FROM dbo.pf_amazon_settlementpos p JOIN s ON s.SettlementID = p.SettlementID JOIN x ON x.SettlementID = p.SettlementID
ORDER BY p.PostedDateTime, p.SettlementID
