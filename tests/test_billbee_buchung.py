from datetime import date

from wsdatev import billbee_buchung as bb

K = {"debitor": 22022, "erloese": 4400, "erloese_drittland": 4120}


def test_wie_alter_billbee_export():
    # Felder wie die echte API (orders/invoices): Type, BillbeeId; Gutschrift-Bestellnummer schon mit „-GS“
    r = [{"InvoiceNumber": "27361", "Type": "invoice", "BillbeeId": 1, "InvoiceDate": "2026-08-03T00:00:00",
          "TotalGross": 77.89, "ShippingCountry": "GB", "OrderNumber": "302-1234567-1234567"},
         {"InvoiceNumber": "27362", "Type": "invoice", "BillbeeId": 2, "InvoiceDate": "2026-08-03T00:00:00",
          "TotalGross": 39.99, "ShippingCountry": "AT", "OrderNumber": "302-1111111-1111111"},
         {"InvoiceNumber": "27363", "Type": "creditnote", "BillbeeId": 3, "InvoiceDate": "2026-08-04T00:00:00",
          "TotalGross": -39.99, "ShippingCountry": "DE", "OrderNumber": "302-2222222-2222222-GS"},
         {"InvoiceNumber": "27365", "Type": "invoice", "BillbeeId": 4, "InvoiceDate": "2026-08-05T00:00:00",
          "TotalGross": -5.0, "ShippingCountry": "DE", "OrderNumber": "302-3333333-3333333"},
         {"InvoiceNumber": "27364", "Type": "invoice", "BillbeeId": 5, "InvoiceDate": "2026-08-04T00:00:00",
          "TotalGross": 12.0, "OrderNumber": "X"},
         {"InvoiceNumber": "27366", "Type": "invoice", "BillbeeId": 6, "InvoiceDate": "2026-09-01T00:00:00",
          "TotalGross": 12.0, "OrderNumber": "Y"}]
    auftraege = bb.auftragsdaten([
        # versendet vor der Rechnung -> Versanddatum (ohne Zeitzonenumrechnung, 23:30 bleibt der 30.07.)
        {"BillBeeOrderId": 1, "ShippedAt": "2026-07-30T23:30:00", "InvoiceDate": "2026-08-03T00:00:00"},
        # versendet nach der Rechnung -> Rechnungsdatum
        {"BillBeeOrderId": 2, "ShippedAt": "2026-08-06T10:00:00", "InvoiceDate": "2026-08-03T00:00:00"},
        # Gutschrift: frühere von ursprünglicher Rechnung (15.07.) und Versand (17.07.)
        {"BillBeeOrderId": 3, "ShippedAt": "2026-07-17T10:00:00", "InvoiceDate": "2026-07-15T00:00:00"}])
    b, h = bb.baue_buchungen(r, K, date(2026, 8, 1), date(2026, 8, 31), {"X"}, auftraege=auftraege)
    z = [(x.konto, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.extra["Auftragsnummer"],
          x.extra["EU-Land und UStID (Bestimmung)"], x.extra["Leistungsdatum"]) for x in b]
    assert z == [("22022", "4120", "S", "77.89", "27361", "302-1234567-1234567", "GB", "30072026"),
                 ("22022", "4400", "S", "39.99", "27362", "302-1111111-1111111", "AT", "03082026"),
                 ("22022", "4400", "H", "39.99", "27363", "302-2222222-2222222-GS", "DE", "15072026"),
                 ("22022", "4400", "H", "5.0", "27365", "302-3333333-3333333-GS", "DE", "05082026")]
    assert len(h) == 1


def test_leistungsdatum_ohne_auftrag_ist_rechnungsdatum():
    r = {"BillbeeId": 9, "InvoiceDate": "2026-08-04T00:00:00"}
    assert bb.leistungsdatum(r, date(2026, 8, 4), True, {}) == date(2026, 8, 4)
