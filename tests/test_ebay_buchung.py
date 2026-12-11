from datetime import date

from wsdatev import ebay_buchung as eb

KONTEN = {"nr": 1, "geldkonto": 1869, "gebuehren": 5902, "bank": 1465, "debitor": 20400, "einbehalt": 1371,
          "gebuehren_bu": "9"}


def _t(i, typ, be, betrag, zeit, order=None, fee=None, basis=None, **mehr):
    t = {"transactionId": str(i), "transactionType": typ, "bookingEntry": be,
         "amount": {"value": betrag, "currency": "EUR"}, "transactionDate": zeit, **mehr}
    if order:
        t["orderId"] = order
    if fee:
        t["totalFeeAmount"] = {"value": fee}
    if basis:
        t["totalFeeBasisAmount"] = {"value": basis}
    return t


def test_regeln_wie_jtl2datev_oktober():
    tx = [_t(0, "SALE", "CREDIT", "9.00", "2026-10-01T02:10:00.000Z", "00-0-0", "1.00", "10.00"),  # Pazifik: 30.09.
          _t(1, "SALE", "CREDIT", "45.00", "2026-10-02T10:00:00.000Z", "11-1-1", "5.00", "50.00"),
          _t(2, "SALE", "CREDIT", "18.00", "2026-10-02T11:00:00.000Z", "22-2-2", "2.00", "20.00"),
          _t(3, "REFUND", "DEBIT", "45.50", "2026-10-05T03:34:00.000Z", "11-1-1", "4.50", "50.00"),  # Pazifik 04.10.
          _t(4, "CREDIT", "CREDIT", "45.50", "2026-10-05T10:00:00.000Z", "11-1-1", "4.50", "50.00"),
          _t(5, "NON_SALE_CHARGE", "DEBIT", "1.00", "2026-10-06T18:00:00.000Z", feeType="AD_FEE"),
          _t(6, "NON_SALE_CHARGE", "DEBIT", "0.50", "2026-10-06T19:00:00.000Z", feeType="INSERTION_FEE"),
          _t(7, "ADJUSTMENT", "DEBIT", "236.81", "2026-10-06T19:00:00.000Z", transactionMemo="eBay Debit -- Germany"),
          _t(8, "NON_SALE_CHARGE", "DEBIT", "356.94", "2026-10-01T12:00:00.000Z", feeType="OTHER_FEES",
             transactionMemo="INVOICE-123"),
          _t(9, "SALE", "CREDIT", "27.00", "2026-10-29T12:00:00.000Z", "33-3-3", "3.00", "30.00")]
    po = [{"payoutId": "7000000001", "amount": {"value": "40.00", "currency": "EUR"},
           "payoutDate": "2026-10-07T03:00:00.000Z", "payoutStatus": "SUCCEEDED"}]
    belege = [{"art": "AU", "belegnr": "AU/1", "rechnung": "", "ext_auftrag": "11-1-1"},
              {"art": "RE", "belegnr": "RE/1", "rechnung": "RE/1", "ext_auftrag": "11-1-1"},
              {"art": "GS", "belegnr": "GS/1", "rechnung": "RE/1", "betrag": "50.00"},
              {"art": "AU", "belegnr": "AU/3", "rechnung": "", "ext_auftrag": "33-3-3"}]
    b, f = eb.baue_buchungen(tx, po, belege, KONTEN, date(2026, 10, 1), date(2026, 10, 31))
    z = [(x.belegdatum.day, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel, x.buchungstext)
         for x in b]
    assert z == [(1, "5902", "H", "356.94", "", "9", "INVOICE-123"),
                 (2, "20400", "S", "50.00", "RE/1", "", "11-1-1 eBay"),
                 (2, "5902", "H", "5.00", "RE/1", "9", "11-1-1 eBay Gebühr"),
                 (2, "20400", "S", "20.00", "22-2-2", "", "22-2-2 eBay"),
                 (2, "5902", "H", "2.00", "22-2-2", "9", "22-2-2 eBay Gebühr"),
                 (4, "20400", "H", "50.00", "GS/1", "", "11-1-1 eBay Erstattung"),
                 (4, "5902", "S", "4.50", "GS/1", "9", "11-1-1 eBay Gebührenerstattung"),
                 (5, "20400", "S", "50.00", "RE/1", "", "11-1-1 eBay Gutschrift"),
                 (5, "5902", "S", "4.50", "RE/1", "9", "11-1-1 eBay Gebühr"),
                 (6, "5902", "H", "236.81", "", "", "interner Transfer (Gebühren)"),
                 (29, "20400", "S", "30.00", "AU/3", "", "33-3-3 eBay"),
                 (29, "5902", "H", "3.00", "AU/3", "9", "33-3-3 eBay Gebühr"),
                 (6, "5902", "H", "1.50", "", "9", "Gebuehr kumuliert 06.10.2026"),
                 (7, "1465", "H", "40.00", "7000000001", "", "Auszahlung")]
    assert not f


def test_september_bankeinzug_und_zahlungsstreit():
    fall = [{"referenceId": "5", "referenceType": "CASE_ID"}]
    tx = [_t(1, "TRANSFER", "CREDIT", "326.27", "2026-09-10T12:00:00.000Z", payoutId="7738969476",
             transactionMemo="TRANSFER_FROM"),
          _t(2, "DISPUTE", "DEBIT", "60.00", "2026-09-26T12:00:00.000Z", "44-4-4", references=fall),
          _t(3, "REFUND", "DEBIT", "60.00", "2026-09-26T12:01:00.000Z", "44-4-4", references=fall),
          _t(4, "CREDIT", "CREDIT", "60.00", "2026-09-26T12:02:00.000Z", "44-4-4", references=fall)]
    b, f = eb.baue_buchungen(tx, [], [], KONTEN, date(2026, 9, 1), date(2026, 9, 30))
    z = [(x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel, x.buchungstext) for x in b]
    assert z == [("1465", "S", "326.27", "7738969476", "", "Bankeinzug"),
                 ("1371", "H", "60.00", "44-4-4", "", "Einbehalt"),
                 ("20400", "H", "60.00", "44-4-4", "", "44-4-4 eBay Erstattung"),
                 ("1371", "S", "60.00", "44-4-4", "", "Einbehalt Rückbuchung")]
    assert not f


def test_stornierte_rechnung_und_gebuehren_gruppen():
    tx = [_t(1, "SALE", "CREDIT", "9.00", "2026-06-10T12:00:00.000Z", "55-5-5", "1.00", "10.00"),
          _t(2, "REFUND", "DEBIT", "9.00", "2026-06-12T12:00:00.000Z", "55-5-5", "1.00", "10.00"),
          _t(3, "SALE", "CREDIT", "9.00", "2026-06-10T13:00:00.000Z", "66-6-6", "1.00", "10.00"),
          # 14.06. Pazifik: einmal vor, einmal nach Mitternacht UTC -> zwei Zeilen gleichen Datums
          _t(4, "NON_SALE_CHARGE", "DEBIT", "2.00", "2026-06-14T20:00:00.000Z", feeType="AD_FEE"),
          _t(5, "NON_SALE_CHARGE", "DEBIT", "3.00", "2026-06-15T02:00:00.000Z", feeType="AD_FEE"),
          _t(6, "NON_SALE_CHARGE", "DEBIT", "0.50", "2026-06-15T02:30:00.000Z", feeType="OTHER_FEES")]
    belege = [{"art": "RE", "belegnr": "RE/9", "rechnung": "RE/9", "ext_auftrag": "55-5-5", "storniert": "1",
               "storno_gs": "SR9"},
              {"art": "RE", "belegnr": "RE/7", "rechnung": "RE/7", "ext_auftrag": "66-6-6", "storniert": "1",
               "storno_gs": "SR7"},
              {"art": "RE", "belegnr": "RE/8", "rechnung": "RE/8", "ext_auftrag": "66-6-6", "storniert": "0"}]
    b, f = eb.baue_buchungen(tx, [], belege, KONTEN, date(2026, 6, 1), date(2026, 6, 30))
    z = [(x.belegdatum.day, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1) for x in b]
    assert z == [(10, "20400", "S", "10.00", "RE/9"), (10, "5902", "H", "1.00", "RE/9"),
                 (10, "20400", "S", "10.00", "RE/8"), (10, "5902", "H", "1.00", "RE/8"),
                 (12, "20400", "H", "10.00", "SR9"), (12, "5902", "S", "1.00", "SR9"),
                 (14, "5902", "H", "2.50", ""), (14, "5902", "H", "3.00", "")]


def test_monatsrechnung_mit_zeitraum_als_memo():
    tx = [_t(1, "NON_SALE_CHARGE", "DEBIT", "356.94", "2026-02-01T12:00:00.000Z", feeType="OTHER_FEES",
             transactionMemo="2026-01-31 - 2026-02-27"),
          _t(2, "NON_SALE_CHARGE", "DEBIT", "11.37", "2026-02-01T13:00:00.000Z", feeType="OTHER_FEES",
             transactionMemo="Promoted Offsite fee", references=[{"referenceId": "1", "referenceType": "ITEM_ID"}])]
    b, _ = eb.baue_buchungen(tx, [], [], KONTEN, date(2026, 2, 1), date(2026, 2, 28))
    assert [(str(x.umsatz), x.buchungstext) for x in b] == [("356.94", "2026-01-31 - 2026-02-27"),
                                                            ("11.37", "Gebuehr kumuliert 01.02.2026")]
