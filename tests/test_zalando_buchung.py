from datetime import date

from wsdatev import zalando_buchung as zb

K = {"geldkonto": 1876, "debitor": 20550, "gebuehren": 5912, "zahlungsgebuehren": 5912, "gebuehren_bu": "401",
     "bank": 1465}


def test_verkauf_erstattung_gebuehren():
    zeilen = [{"bestellnr": "10101010101010", "art": "verkauf", "betrag": "50.00", "provision": "7.50",
               "zahlungsgebuehr": "0.80", "datum": "2025-08-03"},
              {"bestellnr": "10101010101010", "art": "erstattung", "betrag": "50.00", "provision": "-7.50",
               "zahlungsgebuehr": "0", "datum": "2025-08-10"}]
    belege = {"10101010101010": {"re": "RE/1", "gs": "GS/1"}}
    b = zb.baue_buchungen(zeilen, belege, K, date(2025, 8, 1), date(2025, 8, 31))
    assert [(x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel) for x in b] == [
        ("20550", "S", "50.00", "RE/1", ""), ("5912", "H", "7.50", "RE/1", "401"), ("5912", "H", "0.80", "RE/1", "401"),
        ("20550", "H", "50.00", "GS/1", ""), ("5912", "S", "7.50", "GS/1", "401")]
