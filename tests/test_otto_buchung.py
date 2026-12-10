from datetime import date
from pathlib import Path

from wsdatev import otto_buchung as ob

KONTEN = {"debitor": 20450, "geldkonto": 1865, "auszahlung_bank": 1461, "gebuehren": 5905,
          "korrektur_ust": 3630, "zinsen": 7110, "gebuehren_bu": "401"}
KOPF = ("Buchungsdatum;Vorgangstyp;Rechnungsnummer;Rechnungsdatum;Auftragsnummer;Auftragsdatum;"
        "Nennbetrag (Euro);Ratenaufschlag (Euro);Gesamtbetrag (Euro);VorgangsID;Faelligkeitsdatum;Zahlungsart")


def test_kontoauszug(tmp_path: Path):
    p = tmp_path / "k.csv"
    p.write_text("\n".join([
        KOPF,
        ";Anfangssaldo;;;;;;;100,00;;;",
        "2026-10-02;SALE;'R-DE-1';2026-10-01;A1;2026-10-01;1.234,56;3,10;1.237,66;V1;;PAYPAL",
        "2026-10-03;SALE_REFUND;;;A2;;-10,00;0,00;-10,00;V2;;PAYPAL",
        "2026-10-04;COMMISSION;'1234567890123456';;;;-50,00;;-50,00;V3;;",
        "2026-10-05;FINANCING_FEE_INVOICE;'PG-DE-1';;;;0,00;-7,00;-7,00;V4;;",
        "2026-10-06;PARTNER_PAYOUT;;;;;-900,00;;-900,00;V5;;",
        "2026-11-01;SALE;'R-DE-9';;;;5,00;;5,00;V6;;",
        ";Endsaldo;;;;;;;0,00;;;",
    ]), encoding="utf-8")
    b, f = ob.baue_buchungen(ob.lese_kontoauszug(p), KONTEN, date(2026, 10, 1), date(2026, 10, 31))
    z = [(x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel) for x in b]
    assert z == [("20450", "S", "1234.56", "R-DE-1", ""), ("7110", "S", "3.10", "R-DE-1", ""),
                 ("20450", "H", "10.00", "A2", ""), ("5905", "H", "50.00", "1234567890123456", "401"),
                 ("7110", "H", "7.00", "PG-DE-1", ""), ("1461", "H", "900.00", "", "")]
    assert not f



def test_erstattung_mit_interner_gutschrift_vom_buchungstag(tmp_path: Path):
    p = tmp_path / "k.csv"
    p.write_text("\n".join([
        KOPF,
        "2026-10-07;SALE_REFUND;'E-DE-7';2026-10-07;a1;;-25,41;0,00;-25,41;V1;;PAYPAL",
        "2026-10-08;SALE_REFUND;'E-DE-8';2026-10-08;a2;;-5,00;0,00;-5,00;V2;;PAYPAL",
        "2026-10-19;SALE_REFUND;'E-DE-9';2026-10-19;a3;;-9,00;0,00;-9,00;V3;;PAYPAL",
    ]), encoding="utf-8")
    gs = [{"gutschrift": "GS/1", "extern": "0", "storno": "0", "datum": "2026-10-07", "auftrag": "a1"},
          {"gutschrift": "E-DE-8", "extern": "1", "storno": "0", "datum": "2026-10-08", "auftrag": "a2"},
          {"gutschrift": "GS/2", "extern": "0", "storno": "0", "datum": "2026-10-08", "auftrag": "a2"},
          {"gutschrift": "GS/3", "extern": "0", "storno": "0", "datum": "2026-09-25", "auftrag": "a3"}]
    b, _ = ob.baue_buchungen(ob.lese_kontoauszug(p), KONTEN, date(2026, 10, 1), date(2026, 10, 31), gs)
    assert [x.belegfeld1 for x in b] == ["GS/1", "E-DE-8", "E-DE-9"]
