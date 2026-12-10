SELECT CAST(a.SettlementID AS varchar(20)) settlement_id, a.kUser kuser,
       CONVERT(varchar(19), a.DepositDate, 120) deposit_date, CONVERT(varchar(40), a.TotalAmount) total_amount,
       a.Currency currency
FROM dbo.pf_amazon_settlement a JOIN x ON x.SettlementID = a.SettlementID
ORDER BY a.DepositDate
