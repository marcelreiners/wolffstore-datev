from datetime import date

from wsdatev import mollie_buchung as mb

KONTEN = {"geldkonto": 1868, "gebuehren": 5912, "bank": 1465, "debitor": 20500, "gebuehren_bu": "94"}


def test_oktober_wie_alt():
    zahlungen = [{"id": "tr_a", "amount": {"value": "894.40", "currency": "EUR"}, "paidAt": "2026-10-01T08:00:00+00:00"},
                 {"id": "tr_b", "amount": {"value": "549.33", "currency": "EUR"}, "paidAt": "2026-10-28T08:00:00+00:00"},
                 {"id": "tr_c", "amount": {"value": "10.00", "currency": "EUR"}, "paidAt": "2026-11-02T08:00:00+00:00"}]
    abr = [{"reference": "10181577.2610.01", "settledAt": "2026-10-14T05:00:00+00:00",
            "amount": {"value": "868.23", "currency": "EUR"},
            "periods": {"2026": {"09": {"revenue": [{"description": "Credit card", "amountGross": {"value": "894.40"}}],
                                        "costs": [{"description": "Credit card", "amountGross": {"value": "26.1876"}},
                                                  {"description": "Invoice compensation", "amountGross": {"value": "-0.02"}}]}}}}]
    belege = [{"transaktion_id": "tr_a", "belegnr": "RE/1317723", "zahlungsart": "66", "kunden_debitor": "0"},
              {"transaktion_id": "tr_b", "belegnr": "RE/1318872", "zahlungsart": "66", "kunden_debitor": "0"}]
    b, f = mb.baue_buchungen(zahlungen, abr, belege, KONTEN, {"66": "20001"}, "20000",
                             date(2026, 10, 1), date(2026, 10, 31))
    z = sorted((x.belegdatum.isoformat(), x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1, x.bu_schluessel) for x in b)
    assert z == [("2026-10-01", "20001", "S", "894.40", "RE/1317723", ""),
                 ("2026-10-14", "1465", "H", "868.23", "10181577-2610-01", ""),
                 ("2026-10-14", "5912", "H", "26.19", "", "94"),
                 ("2026-10-14", "5912", "S", "0.02", "", "94"),
                 ("2026-10-28", "20001", "S", "549.33", "RE/1318872", "")]
    assert not f


def test_erstattung_maerz_wie_alt():
    # Refund vom 04.03. über 793,03 -> Gutschrift gleicher Betrag am selben Tag, Debitor Standard
    er = [{"id": "re_1", "amount": {"value": "793.03", "currency": "EUR"}, "status": "refunded",
           "createdAt": "2026-03-04T11:36:00+00:00", "paymentId": "tr_x"},
          {"id": "re_2", "amount": {"value": "5.00"}, "createdAt": "2026-04-02T08:00:00+00:00", "paymentId": "tr_y"}]
    gs = [{"gutschrift": "SR20260313999", "betrag": "793.03", "datum": "2026-03-03", "transaktion_id": "",
           "zahlungsart": "0", "kunden_debitor": "0"},
          {"gutschrift": "SR20260313568", "betrag": "793.0300", "datum": "2026-03-04", "transaktion_id": "",
           "zahlungsart": "0", "kunden_debitor": "0"}]
    abr = [{"reference": "1.2603.02", "settledAt": "2026-03-25T05:00:00+00:00", "amount": {"value": "-810.52"},
            "periods": {"2026": {"03": {"revenue": [{"description": "Credit card Refund", "amountGross": {"value": "-793.03"}}],
                                        "costs": [{"description": "Refunds", "amountGross": {"value": "0.25"}}]}}}}]
    b, f = mb.baue_buchungen([], abr, [], KONTEN, {"66": "20001"}, "20000", date(2026, 3, 1), date(2026, 3, 31), er, gs)
    z = sorted((x.belegdatum.isoformat(), x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1) for x in b)
    assert z == [("2026-03-04", "20000", "H", "793.03", "SR20260313568"),
                 ("2026-03-25", "1465", "S", "810.52", "1-2603-02"),
                 ("2026-03-25", "5912", "H", "0.25", "")]
    assert not f


def test_erstattung_ueber_tr_id_und_ohne_gutschrift():
    er = [{"id": "re_1", "amount": {"value": "10.00"}, "createdAt": "2026-03-05T10:00:00+00:00", "paymentId": "tr_a"},
          {"id": "re_2", "amount": {"value": "3.00"}, "createdAt": "2026-03-06T10:00:00+00:00", "paymentId": "tr_b"}]
    gs = [{"gutschrift": "GS1", "betrag": "10.00", "datum": "2026-03-01", "transaktion_id": "tr_a",
           "zahlungsart": "66", "kunden_debitor": "0"}]
    b, f = mb.baue_buchungen([], [], [], KONTEN, {"66": "20001"}, "20000", date(2026, 3, 1), date(2026, 3, 31), er, gs)
    z = sorted((x.gegenkonto, x.soll_haben, str(x.umsatz), x.belegfeld1) for x in b)
    assert z == [("20000", "H", "3.00", "re_2"), ("20001", "H", "10.00", "GS1")]
    assert len(f) == 1 and "re_2" in f[0].text
