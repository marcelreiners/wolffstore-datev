from datetime import date

from wsdatev import ebay_buchung as eb

KONTEN = {"nr": 1, "geldkonto": 1869, "gebuehren": 5902, "bank": 1465, "debitor": 20400, "einbehalt": 1371}


def test_verkauf_erstattung_gebuehren_auszahlung():
    tx = [{"transactionId": "1", "transactionType": "SALE", "bookingEntry": "CREDIT", "orderId": "11-1-1",
           "amount": {"value": "45.00", "currency": "EUR"}, "totalFeeBasisAmount": {"value": "50.00"},
           "totalFeeAmount": {"value": "5.00"}, "transactionDate": "2026-10-02T10:00:00.000Z"},
          {"transactionId": "2", "transactionType": "SALE", "bookingEntry": "CREDIT", "orderId": "22-2-2",
           "amount": {"value": "18.00", "currency": "EUR"}, "totalFeeBasisAmount": {"value": "20.00"},
           "totalFeeAmount": {"value": "2.00"}, "transactionDate": "2026-10-02T11:00:00.000Z"},
          {"transactionId": "3", "transactionType": "REFUND", "bookingEntry": "DEBIT", "orderId": "11-1-1",
           "amount": {"value": "50.00", "currency": "EUR"}, "totalFeeAmount": {"value": "4.50"},
           "transactionDate": "2026-10-05T10:00:00.000Z"},
          {"transactionId": "4", "transactionType": "NON_SALE_CHARGE", "bookingEntry": "DEBIT",
           "amount": {"value": "1.00", "currency": "EUR"}, "transactionDate": "2026-10-06T08:00:00.000Z"},
          {"transactionId": "5", "transactionType": "NON_SALE_CHARGE", "bookingEntry": "DEBIT",
           "amount": {"value": "0.50", "currency": "EUR"}, "transactionDate": "2026-10-06T09:00:00.000Z"},
          {"transactionId": "6", "transactionType": "TRANSFER", "bookingEntry": "DEBIT",
           "amount": {"value": "236.81", "currency": "EUR"}, "transactionDate": "2026-10-06T09:00:00.000Z"}]
    po = [{"payoutId": "7000000001", "amount": {"value": "40.00", "currency": "EUR"},
           "payoutDate": "2026-10-07T03:00:00.000Z", "payoutStatus": "SUCCEEDED"}]
    belege = [{"art": "RE", "belegnr": "RE/1", "rechnung": "RE/1", "ext_auftrag": "11-1-1"},
              {"art": "GS", "belegnr": "GS/1", "rechnung": "RE/1", "betrag": "50.00"}]
    b, f = eb.baue_buchungen(tx, po, belege, KONTEN, date(2026, 10, 1), date(2026, 10, 31))
    z = [(x.belegdatum.day, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel) for x in b]
    assert z == [(2, "20400", "S", "50.00", "RE/1", ""), (2, "5902", "H", "5.00", "RE/1", "9"),
                 (2, "20400", "S", "20.00", "22-2-2", ""), (2, "5902", "H", "2.00", "22-2-2", "9"),
                 (5, "20400", "H", "50.00", "GS/1", ""), (5, "5902", "S", "4.50", "GS/1", "9"),
                 (6, "5902", "H", "236.81", "", ""),
                 (6, "5902", "H", "1.50", "", "9"),
                 (7, "1465", "H", "40.00", "7000000001", "")]
    assert not f
