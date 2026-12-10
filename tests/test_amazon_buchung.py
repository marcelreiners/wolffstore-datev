from datetime import date
from decimal import Decimal

from wsdatev.amazon_buchung import baue_buchungen

KONT = [{"TYP": "Amazon.de", "LEDGER": "1871", "DOCASHTRANSIT": 1, "CASHTRANSITLEDGER": "1463",
         "TAX13B": 1, "TAXSTKEY_AEU": "401", "FEE_ORDER_COMMISSION": "5904",
         "FEE_FBA_PERUNIT": "5904", "FEE_REIMBURSAL_LOSTS": "4971"}]


def pos(typ, at, ad, betrag, tag="2026-10-05 10:00:00", order="302-1-1", mp="Amazon.de"):
    return {"settlement_id": "S1", "kuser": "3", "transaction_type": typ, "order_id": order,
            "marketplace": mp, "amount_type": at, "amount_description": ad, "amount": betrag,
            "posted_date": tag}


def test_bestellung_gebuehr_auszahlung():
    p = [pos("Order", "ItemPrice", "Principal", "20.00"), pos("Order", "ItemPrice", "Tax", "3.80"),
         pos("Order", "ItemFees", "Commission", "-3.57"),
         pos("Order", "ItemFees", "FBAPerUnitFulfillmentFee", "-2.70"),
         pos("Order", "ItemPrice", "Principal", "9.99", tag="2026-11-02 08:00:00")]
    k = [{"settlement_id": "S1", "kuser": "3", "deposit_date": "2026-10-20", "total_amount": "17.53",
          "currency": "EUR"}]
    b, f = baue_buchungen(p, k, KONT, date(2026, 10, 1), date(2026, 10, 31), auszahlung_nach="einzahlung")
    assert not f
    z = {(x.gegenkonto, x.soll_haben, x.bu_schluessel): x.umsatz for x in b}
    assert z[("20001", "S", "")] == Decimal("23.80")
    assert z[("5904", "H", "401")] == Decimal("6.27")
    assert z[("1463", "H", "")] == Decimal("17.53")
    assert all(x.konto == "1871" for x in b)


def test_unbekannte_position_ist_fehler():
    b, f = baue_buchungen([pos("other-transaction", "Neu", "Irgendwas", "-1,00")], [], KONT,
                          date(2026, 10, 1), date(2026, 10, 31))
    assert not b and f[0].art == "fehler" and "Unbekannte Position" in f[0].text


def test_erstattung_ohne_bu():
    b, _ = baue_buchungen([pos("FBA Inventory Reimbursement", "FBA Inventory Reimbursement",
                               "WAREHOUSE_DAMAGE", "12.00", order="")], [], KONT,
                          date(2026, 10, 1), date(2026, 10, 31))
    assert b[0].gegenkonto == "4971" and b[0].bu_schluessel == "" and b[0].belegfeld1 == "S1"


def test_erstattung_getrennt_und_neue_typen():
    p = [pos("Order", "ItemPrice", "Principal", "20.00"),
         pos("Refund", "ItemPrice", "Principal", "-20.00"),
         pos("AmazonFees", "Vine Enrollment Fee", "Base fee", "-170.00", order=""),
         pos("Debt Adjustment", "Cross-Account Debt Adjustment against BE", "", "0.84", order="")]
    kont = [dict(KONT[0], FEE_VINE="5904", CORRECTION="1370")]
    b, f = baue_buchungen(p, [], kont, date(2026, 10, 1), date(2026, 10, 31))
    assert not f
    deb = sorted((x.soll_haben, x.umsatz) for x in b if x.gegenkonto == "20001")
    assert deb == [("H", Decimal("20.00")), ("S", Decimal("20.00"))]
    assert any(x.gegenkonto == "5904" and x.bu_schluessel == "401" for x in b)
    assert any(x.gegenkonto == "1370" and x.bu_schluessel == "" for x in b)


def test_auszahlung_am_tag_der_letzten_position():
    p = [pos("Order", "ItemPrice", "Principal", "10.00", tag="2026-09-29 10:00:00")]
    k = [{"settlement_id": "S1", "kuser": "3", "deposit_date": "2026-10-01", "total_amount": "10.00",
          "currency": "EUR"}]
    b, _ = baue_buchungen(p, k, KONT, date(2026, 10, 1), date(2026, 10, 31))
    assert not [x for x in b if x.gegenkonto == "1463"]
    b, _ = baue_buchungen(p, k, KONT, date(2026, 9, 1), date(2026, 9, 30))
    assert [x.belegdatum for x in b if x.gegenkonto == "1463"] == [date(2026, 9, 29)]


def test_marktplatz_ohne_verrechnung_und_epr_ohne_bu():
    kont = KONT + [{"TYP": "Amazon.it", "LEDGER": "1874", "DOCASHTRANSIT": 1, "CASHTRANSITLEDGER": "1464",
                    "TAX13B": 1, "TAXSTKEY_AEU": "401", "FEE_FBA_OTHERS_STORAGE": "5904",
                    "CORRECTION": "1370", "FEE_ECO_CONTRIBUTION": "5904"}]
    kont[0] = dict(kont[0], CORRECTION="1370", FEE_ECO_CONTRIBUTION="5904")
    p = [pos("other-transaction", "other-transaction", "Payable to Amazon", "-0.84", order="", tag="2026-09-07 00:00:00"),
         pos("Debt Adjustment", "Cross-Account Debt Adjustment against DE", "", "0.84", order="", tag="2026-09-07 00:00:00"),
         pos("FBAFees", "FBA Inventory Storage Fee", "Base fee", "-0.71", order="", mp="Amazon.it", tag="2026-10-07 00:00:00"),
         pos("FBAFees", "FBA Inventory Storage Fee", "Tax on fee", "-0.13", order="", mp="Amazon.it", tag="2026-10-07 00:00:00"),
         pos("AmazonFees", "Amazon service fee for EPR Paper", "Base fee", "-25.02", order="", mp="Amazon.it", tag="2026-10-07 00:00:00")]
    k = [{"settlement_id": "S1", "kuser": "3", "deposit_date": "2026-10-21", "total_amount": "-25.86", "currency": "EUR"}]
    b, f = baue_buchungen(p, k, kont, date(2026, 10, 1), date(2026, 10, 31))
    assert not f
    aus = [x for x in b if x.gegenkonto in ("1463", "1464")]
    assert aus[0].konto == "1874" and aus[0].gegenkonto == "1464"
    epr = [x for x in b if x.umsatz == Decimal("25.02")]
    assert epr and epr[0].bu_schluessel == ""
