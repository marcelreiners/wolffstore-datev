from datetime import date

from wsdatev import shopify_buchung as sb

KONTEN = {"geldkonto": 1866, "gebuehren": 5910, "gebuehren_bu": "94", "debitor": 20600, "bank": 1465, "korrektur": 1590}


def test_zahlung_erstattung_auszahlung():
    tx = [{"id": 1, "type": "charge", "amount": "40.00", "fee": "1.20", "net": "38.80", "currency": "EUR",
           "source_order_id": 77, "source_order_transaction_id": 9001, "processed_at": "2026-10-05T23:30:00Z"},
          {"id": 2, "type": "charge", "amount": "20.00", "fee": "0.70", "net": "19.30", "currency": "EUR",
           "source_order_id": 78, "source_order_transaction_id": 9002, "processed_at": "2026-10-07T10:00:00Z"},
          {"id": 3, "type": "refund", "amount": "-20.00", "fee": "0.00", "net": "-20.00", "currency": "EUR",
           "source_order_id": 78, "source_order_transaction_id": 9003, "processed_at": "2026-10-09T10:00:00Z"},
          {"id": 4, "type": "payout", "amount": "-38.10", "fee": "0.00", "net": "-38.10", "currency": "EUR",
           "payout_id": 555, "processed_at": "2026-10-10T10:00:00Z"},
          {"id": 5, "type": "adjustment", "amount": "-1.00", "fee": "0", "net": "-1.00", "currency": "EUR",
           "processed_at": "2026-10-11T10:00:00Z"}]
    namen = {"77": "SW1002", "78": "SW1003"}
    belege = [{"art": "RE", "belegnr": "RE/1", "rechnung": "RE/1", "ext_auftrag": "SW1002", "transaktion_id": "9001",
               "zahlungsart": "15", "kunden_debitor": "0"},
              {"art": "RE", "belegnr": "RE/2", "rechnung": "RE/2", "ext_auftrag": "SW1003", "transaktion_id": "",
               "zahlungsart": "15", "kunden_debitor": "0"},
              {"art": "GS", "belegnr": "GS/9", "rechnung": "RE/2", "betrag": "20.00"}]
    b, f = sb.baue_buchungen(tx, namen, belege, KONTEN, {"15": "20600"}, date(2026, 10, 1), date(2026, 10, 31))
    z = [(x.belegdatum.isoformat(), x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel) for x in b]
    assert z == [("2026-10-06", "20600", "S", "40.00", "RE/1", ""),
                 ("2026-10-06", "5910", "H", "1.20", "RE/1", "94"),
                 ("2026-10-07", "20600", "S", "20.00", "RE/2", ""),
                 ("2026-10-07", "5910", "H", "0.70", "RE/2", "94"),
                 ("2026-10-09", "20600", "H", "20.00", "GS/9", ""),
                 ("2026-10-10", "1465", "H", "38.10", "555", ""),
                 ("2026-10-11", "1590", "H", "1.00", "5", "")]
    assert [x.art for x in f] == ["hinweis"]


def test_auszahlungs_csv_aus_admin(tmp_path):
    p = tmp_path / "t.csv"
    p.write_text("Transaction Date,Type,Order,Card Brand,Payout Status,Payout Date,Payout ID,Amount,Fee,Net,Currency\n"
                 "2026-10-05 23:30:00 +0200,charge,#SW1002,visa,paid,2026-10-08,555,40.00,1.20,38.80,EUR\n"
                 "2026-10-08 02:00:00 +0200,payout,,,paid,2026-10-08,555,-38.80,0.00,-38.80,EUR\n", encoding="utf-8")
    tx, namen = sb.lese_auszahlungs_csv(p)
    belege = [{"art": "RE", "belegnr": "RE/1", "rechnung": "RE/1", "ext_auftrag": "SW1002", "transaktion_id": "",
               "zahlungsart": "15", "kunden_debitor": "0"}]
    b, f = sb.baue_buchungen(tx, namen, belege, KONTEN, {"15": "20600"}, date(2026, 10, 1), date(2026, 10, 31))
    z = [(x.belegdatum.isoformat(), x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1) for x in b]
    assert z == [("2026-10-05", "20600", "S", "40.00", "RE/1"), ("2026-10-05", "5910", "H", "1.20", "RE/1"),
                 ("2026-10-08", "1465", "H", "38.80", "555")]
    assert not f
