from datetime import date
from decimal import Decimal

from wsdatev import paypal_buchung as pb

KONTEN = {"geldkonto": 1867, "bank": 1467, "gebuehren": 5902, "debitor": 20300, "kreditor": 99997,
          "einbehalt": 1590}
ZA = {"6": "20300", "99": "20600"}


def tx(code, betrag, zeit, gebuehr=None, tid="T1", ref="", inv="", cur="EUR", upd=None):
    ti = {"transaction_id": tid, "transaction_event_code": code, "transaction_initiation_date": zeit,
          "transaction_updated_date": upd or zeit,
          "transaction_amount": {"currency_code": cur, "value": betrag}, "invoice_id": inv}
    if gebuehr:
        ti["fee_amount"] = {"currency_code": cur, "value": gebuehr}
    if ref:
        ti["paypal_reference_id"] = ref
    return {"transaction_info": ti}


def beleg(nr, art="RE", betrag="10.00", tid="", ext="", zeit="", za="6", deb="0", rechnung=""):
    return {"belegnr": nr, "art": art, "rechnung": rechnung or nr, "betrag": betrag, "transaktion_id": tid,
            "ext_auftrag": ext, "zeit_utc": zeit, "zahlungsart": za, "kunden_debitor": deb}


def lauf(txs, belege):
    return pb.baue_buchungen(txs, pb.lese_belege(belege), KONTEN, ZA, date(2026, 10, 1), date(2026, 10, 31))


def zeilen(b):
    return [(x.belegdatum.isoformat(), x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1) for x in b]


def test_zahlung_mit_gebuehr_ueber_transaktions_id():
    b, f = lauf([tx("T0006", "10.00", "2026-10-05T10:00:00+0000", "-0.50", tid="A")],
                [beleg("RE/1", tid="A")])
    assert sorted(zeilen(b)) == [("2026-10-05", "20300", "S", "10.00", "RE/1"),
                                 ("2026-10-05", "5902", "H", "0.50", "RE/1")]


def test_betrag_zeit_und_debitor_aus_zahlungsart_und_kunde():
    b, _ = lauf([tx("T0003", "38.99", "2026-10-05T10:00:30+0000", tid="B"),
                 tx("T0000", "500.00", "2026-10-06T08:00:00+0000", tid="C")],
                [beleg("RE/2", betrag="38,99", zeit="2026-10-05 10:00:00", za="99"),
                 beleg("RE/3", betrag="500.00", tid="C", deb="10172")])
    assert ("2026-10-05", "20600", "S", "38.99", "RE/2") in zeilen(b)
    assert ("2026-10-06", "10172", "S", "500.00", "RE/3") in zeilen(b)


def test_deutsches_datum_und_monatsgrenze():
    b, _ = lauf([tx("T0006", "5.00", "2026-09-30T22:30:00+0000", tid="D", inv="X1"),
                 tx("T0006", "6.00", "2026-10-31T23:30:00+0000", tid="E", inv="X2")], [])
    assert zeilen(b) == [("2026-10-01", "20300", "S", "5.00", "X1")]


def test_erstattung_findet_gutschrift_ueber_ursprungszahlung():
    b, _ = lauf([tx("T0006", "20.00", "2026-10-02T09:00:00+0000", tid="P", inv="I9"),
                 tx("T1107", "-20.00", "2026-10-09T09:00:00+0000", "0.40", tid="R", ref="P")],
                [beleg("RE/4", betrag="20.00", zeit="2026-10-02 09:00:20"),
                 beleg("GS/7", art="GS", betrag="20.00", rechnung="RE/4", zeit="2026-10-09 08:00:00")])
    z = zeilen(b)
    assert ("2026-10-09", "20300", "H", "20.00", "GS/7") in z
    assert ("2026-10-09", "5902", "S", "0.40", "GS/7") in z


def test_bank_einbehalt_ausgang_und_fremdwaehrung():
    b, f = lauf([tx("T0700", "100.00", "2026-10-03T09:00:00+0000"),
                 tx("T0403", "-50.00", "2026-10-03T10:00:00+0000"),
                 tx("T1110", "-7.00", "2026-10-03T11:00:00+0000"),
                 tx("T1111", "7.00", "2026-10-03T11:00:00+0000", upd="2026-10-20T11:00:00+0000"),
                 tx("T0006", "-30.00", "2026-10-04T11:00:00+0000", inv="K1"),
                 tx("T0003", "-10.00", "2026-10-04T11:00:00+0000", cur="USD")], [])
    z = zeilen(b)
    assert ("2026-10-03", "1467", "S", "100.00", "") in z
    assert ("2026-10-03", "1467", "H", "50.00", "") in z
    assert ("2026-10-03", "1590", "H", "7.00", "") in z
    assert ("2026-10-20", "1590", "S", "7.00", "") in z
    assert ("2026-10-04", "99997", "H", "30.00", "K1") in z
    assert len(z) == 5
    assert any("USD" in x.text for x in f)


def test_unbekannter_code_ist_fehler():
    _, f = lauf([tx("T9999", "1.00", "2026-10-03T09:00:00+0000")], [])
    assert [x.art for x in f if x.art == "fehler"] == ["fehler"]


def test_einbehalt_traegt_belegnummer_der_zahlung_und_naechste_zeit_gewinnt():
    b, _ = lauf([tx("T0006", "9.00", "2026-10-02T09:00:00+0000", tid="P1"),
                 tx("T0006", "9.00", "2026-10-02T09:00:50+0000", tid="P2"),
                 tx("T1110", "-9.00", "2026-10-03T09:00:00+0000", tid="H", ref="P2")],
                [beleg("RE/10", betrag="9.00", zeit="2026-10-02 09:00:05"),
                 beleg("RE/11", betrag="9.00", zeit="2026-10-02 09:00:45")])
    z = zeilen(b)
    assert ("2026-10-02", "20300", "S", "9.00", "RE/10") in z
    assert ("2026-10-02", "20300", "S", "9.00", "RE/11") in z
    assert ("2026-10-03", "1590", "H", "9.00", "RE/11") in z


def test_betrag_und_zahlungstag_kennung_ohne_unterstrich_und_teilerstattung():
    b, _ = lauf([tx("T0006", "9.00", "2026-10-12T12:52:00+0000", tid="Q"),
                 tx("T0006", "-5.00", "2026-10-12T13:00:00+0000", tid="Y", inv="A_1"),
                 tx("T0006", "40.00", "2026-10-13T09:00:00+0000", tid="Z"),
                 tx("T1107", "-1.00", "2026-10-14T09:00:00+0000", tid="R1", ref="Z")],
                [beleg("RE/20", betrag="9.00", zeit="2026-10-09 08:00:00") | {"zahlung_datum": "2026-10-12"},
                 beleg("RE/21", betrag="40.00", tid="Z"),
                 beleg("GS/5", art="GS", betrag="39.00", rechnung="RE/21")])
    z = zeilen(b)
    assert ("2026-10-12", "20300", "S", "9.00", "RE/20") in z
    assert ("2026-10-12", "99997", "H", "5.00", "A-1") in z
    assert ("2026-10-14", "20300", "H", "1.00", "GS/5") in z   # Teilerstattung zur Gutschrift


def test_reihenfolge_bei_mehrdeutigem_tag_und_rechnung_nach_zahlung():
    b, _ = lauf([tx("T0006", "9.00", "2026-10-12T12:52:25+0000", tid="Q1"),
                 tx("T0006", "9.00", "2026-10-12T12:52:27+0000", tid="Q2"),
                 tx("T0006", "16.19", "2026-10-20T12:01:00+0000", tid="Q3", inv="I3")],
                [beleg("RE/52", betrag="9.00", zeit="2026-10-09 08:00:00") | {"zahlung_datum": "2026-10-12"},
                 beleg("RE/51", betrag="9.00", zeit="2026-10-10 08:00:00") | {"zahlung_datum": "2026-10-12"},
                 beleg("RE/60", betrag="16.19", zeit="2026-10-20 12:01:05") | {"re_erstellt_utc": "2026-10-20 12:07:00"}])
    z = zeilen(b)
    assert ("2026-10-12", "20300", "S", "9.00", "RE/51") in z
    assert ("2026-10-12", "20300", "S", "9.00", "RE/52") in z
    assert ("2026-10-20", "20300", "S", "16.19", "RE/60") in z   # Erstellzeit der Rechnung zählt nicht
