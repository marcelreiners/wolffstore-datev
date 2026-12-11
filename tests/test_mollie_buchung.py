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
