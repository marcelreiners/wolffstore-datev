from datetime import date

from wsdatev import billbee_buchung as bb

K = {"debitor": 22022, "erloese": 4400, "erloese_drittland": 4120}


def test_wie_alter_billbee_export():
    r = [{"InvoiceNumber": 27361, "InvoiceDate": "2026-08-03T00:00:00", "TotalGross": 77.89, "ShippingCountry": "GB",
          "OrderNumber": "302-1234567-1234567", "OrderDate": "2026-07-30T10:00:00"},
         {"InvoiceNumber": 27362, "InvoiceDate": "2026-08-03T00:00:00", "TotalGross": 39.99, "ShippingCountry": "AT",
          "OrderNumber": "302-1111111-1111111"},
         {"InvoiceNumber": 27363, "InvoiceDate": "2026-08-04T00:00:00", "TotalGross": -39.99, "ShippingCountry": "DE",
          "OrderNumber": "302-2222222-2222222"},
         {"InvoiceNumber": 27364, "InvoiceDate": "2026-08-04T00:00:00", "TotalGross": 12.0, "OrderNumber": "X"}]
    b, h = bb.baue_buchungen(r, K, date(2026, 8, 1), date(2026, 8, 31), {"X"})
    z = [(x.konto, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.extra["Auftragsnummer"],
          x.extra["EU-Land und UStID (Bestimmung)"], x.extra["Leistungsdatum"]) for x in b]
    assert z == [("22022", "4120", "S", "77.89", "27361", "302-1234567-1234567", "GB", "30072026"),
                 ("22022", "4400", "S", "39.99", "27362", "302-1111111-1111111", "AT", "03082026"),
                 ("22022", "4400", "H", "39.99", "27363", "302-2222222-2222222-GS", "DE", "04082026")]
    assert len(h) == 1
