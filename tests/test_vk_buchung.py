from datetime import date

import yaml

from wsdatev import vk_buchung as vb

VK = yaml.safe_load(open("config/kontierung_jtl2datev.yaml", encoding="utf-8"))["vk"]
ZA = {"6": "20300", "66": "20001"}


def z(**kw):
    basis = {s: "" for s in vb.SPALTEN}
    basis.update(art="RE", belegnr="RE/1", belegdatum="2026-10-05", leistungsdatum="2026-09-30",
                 lieferland="DE", steuersatz="19.00", brutto="119.00", kundengruppe="1", zahlungsart="6",
                 kunden_debitor="0", steuereinstellung="0")
    basis.update(kw)
    return basis


def lauf(zeilen):
    return vb.baue_buchungen(zeilen, VK, ZA, date(2026, 10, 1), date(2026, 10, 20))


def kurz(b):
    return [(x.konto, x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.belegfeld2) for x in b]


def test_inland_debitor_aus_zahlungsart_und_leistungsdatum():
    b, f = lauf([z()])
    assert kurz(b) == [("20300", "4400", "S", "119.00", "RE/1", "")]
    assert b[0].extra["Leistungsdatum"] == "30092026"
    assert not f


def test_kunden_debitor_vorrang_und_b2b():
    b, _ = lauf([z(kunden_debitor="10172", kundengruppe="15")])
    assert kurz(b)[0][:2] == ("10172", "4409")


def test_gutschrift_haben_mit_bezug_und_storno():
    b, _ = lauf([z(art="GS", belegnr="GS/9", bezug_re="RE/1", brutto="10.00"),
                 z(art="SR", belegnr="SR00000000001", bezug_re="RE/2", brutto="5.00", belegnr_x="")])
    assert ("20300", "4400", "H", "10.00", "GS/9", "RE/1") in kurz(b)
    assert ("20300", "4400", "H", "5.00", "SR00000000001", "RE/2") in kurz(b)


def test_oss_igl_drittland_und_amazon_bestellnummer():
    b, _ = lauf([z(belegnr="RE/2", lieferland="AT", steuersatz="20.00"),
                 z(belegnr="RE/3", lieferland="NL", ustid="NL123", steuersatz="0.00"),
                 z(belegnr="RE/4", lieferland="CH", steuersatz="0.00"),
                 z(belegnr="RE/5", zahlungsart="66", ext_auftrag="028-1_2", plattform="51"),
                 z(belegnr="RE/6", zahlungsart="81", ext_auftrag="AMZ-DE-1", plattform="2"),
                 z(belegnr="RE/7", lieferland="GR", steuersatz="24.00"),
                 z(belegnr="RE/8", steuereinstellung="10", steuersatz="0.00")])
    k = {x.belegfeld1: x for x in b}
    assert k["RE/2"].gegenkonto == "4016" and k["RE/2"].extra["EU-Land und UStID (Bestimmung)"] == "AT"
    assert k["RE/2"].extra["EU-Steuersatz (Bestimmung)"] == "20,00"
    assert k["RE/3"].gegenkonto == "4125" and k["RE/3"].extra["EU-Land und UStID (Bestimmung)"] == "NL123"
    assert k["RE/4"].gegenkonto == "4120"
    assert k["028-1-2"].konto == "20001"
    assert "RE/6" in k
    assert k["RE/7"].extra["EU-Land und UStID (Bestimmung)"] == "EL"
    assert k["RE/8"].gegenkonto == "4100"


def test_gutschrift_mit_null_prozent_nimmt_satz_der_rechnung():
    b, _ = lauf([z(art="GS", belegnr="E-DE-1", bezug_re="R-DE-1", steuersatz="0.00", re_steuersatz="19.00", brutto="5"),
                 z(art="GS", belegnr="GS/2", steuersatz="0.00", brutto="5")])
    k = {x.belegfeld1: x for x in b}
    assert k["E-DE-1"].gegenkonto == "4400" and k["E-DE-1"].extra["Leistungsdatum"] == "30092026"
    assert k["GS/2"].gegenkonto == "4100"


def test_nullbelege_und_zeitraum():
    b, _ = lauf([z(brutto="0"), z(belegnr="RE/9", belegdatum="2026-10-21")])
    assert b == []


def test_unbekanntes_oss_land_ist_fehler():
    _, f = lauf([z(lieferland="FR")])
    assert f and f[0].art == "fehler"


def test_null_prozent_rechnung_vor_kundengruppe_gutschrift_nach_kundengruppe():
    b, _ = lauf([z(belegnr="RE/30", kundengruppe="3", steuersatz="0.00", steuereinstellung="10"),
                 z(art="GS", belegnr="GS/31", kundengruppe="3", steuersatz="0.00", re_steuersatz="19.00", brutto="3"),
                 z(art="GS", belegnr="GS/33", kundengruppe="3", steuersatz="0.00", re_steuersatz="0.00", brutto="3"),
                 z(art="GS", belegnr="028-9", plattform="51", ext_auftrag="028-9", bezug_re="RE/32", brutto="3")])
    k = {x.belegfeld1: x for x in b}
    assert k["RE/30"].gegenkonto == "4100"
    assert k["GS/31"].gegenkonto == "4409" and "Leistungsdatum" not in k["GS/31"].extra
    assert k["GS/33"].gegenkonto == "4100"
    assert k["028-9"].belegfeld2 == "" and k["028-9"].extra["Leistungsdatum"] == "30092026"



def test_warnung_bei_unbekannter_zahlungsart():
    b, f = vb.baue_buchungen([z(zahlungsart="99", zahlungsart_name="Alt-FF"), z(belegnr="RE/2", zahlungsart="7")],
                             VK, ZA, date(2026, 10, 1), date(2026, 10, 20), {"7"})
    assert [x.konto for x in b] == ["20000", "20000"]
    assert len(f) == 1 and "99" in f[0].text and f[0].art == "warnung"
