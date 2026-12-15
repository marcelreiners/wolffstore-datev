import gzip
import json
from datetime import datetime, timezone

from wsdatev.abruf import amazon, paypal
from wsdatev.abruf.basis import Ablage, monat_grenzen, zeitfenster


class Antwort:
    def __init__(self, j=None, content=b"", status=200):
        self._j, self.content, self.status_code, self.text = j, content, status, ""

    def json(self):
        return self._j


class Attrappe:
    """Spielt vorbereitete Antworten nach URL-Muster ab und merkt sich die Aufrufe."""

    def __init__(self, regeln):
        self.regeln, self.aufrufe = regeln, []

    def _antwort(self, methode, url, kw):
        self.aufrufe.append((methode, url, kw))
        for muster, f in self.regeln:
            if muster in url:
                return f(kw)
        raise AssertionError(f"unerwartet: {url}")

    def get(self, url, **kw):
        return self._antwort("GET", url, kw)

    def post(self, url, **kw):
        return self._antwort("POST", url, kw)


def test_monat_und_fenster():
    a, b = monat_grenzen("2026-12")
    assert a == datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert b == datetime(2027, 1, 1, tzinfo=timezone.utc)
    f = zeitfenster(*monat_grenzen("2026-01"), 31)
    assert len(f) == 1
    assert len(zeitfenster(a, datetime(2027, 3, 1, tzinfo=timezone.utc), 31)) == 3


def test_paypal_seiten_und_nur_transaction_info(tmp_path):
    def tx(kw):
        seite = kw["params"]["page"]
        assert kw["params"]["fields"] == "transaction_info"
        return Antwort({"total_pages": 2, "transaction_details": [{"transaction_info": {"n": seite}}]})

    s = Attrappe([("oauth2/token", lambda kw: Antwort({"access_token": "t"})),
                  ("reporting/transactions", tx)])
    abl = Ablage(tmp_path, "paypal", "haupt", "2026-11")
    # 45 Tage Vorlauf + November + 1 Tag Nachlauf = 76 Tage = 3 Fenster zu je 2 Seiten
    assert paypal.abrufen(s, "id", "geheim", "2026-11", abl) == 6
    m = json.loads((abl.ordner / "manifest.json").read_text(encoding="utf-8"))
    assert m["dateien"][0]["datensaetze"] == 6
    assert "geheim" not in (abl.ordner / "manifest.json").read_text(encoding="utf-8")


def test_amazon_settlement_gzip(tmp_path):
    tsv = b"settlement-id\ttotal-amount\n1\t10.00\n1\t-2.00\n"
    s = Attrappe([
        ("auth/o2/token", lambda kw: Antwort({"access_token": "t"})),
        ("/reports/2021-06-30/reports", lambda kw: Antwort({"reports": [
            {"reportId": "R1", "reportDocumentId": "D1", "processingStatus": "DONE"},
            {"reportId": "R2", "reportDocumentId": "D2", "processingStatus": "IN_QUEUE"}]})),
        ("/documents/D1", lambda kw: Antwort({"url": "https://download/x", "compressionAlgorithm": "GZIP"})),
        ("https://download/x", lambda kw: Antwort(content=gzip.compress(tsv))),
    ])
    abl = Ablage(tmp_path, "amazon", "konto1", "2026-11")
    assert amazon.abrufen(s, "id", "sec", "ref", "2026-11", abl) == 1
    assert (abl.ordner / "settlement_R1.tsv").read_bytes() == tsv
    liste = [c for c in s.aufrufe if "/reports/2021-06-30/reports" in c[1]][0]
    assert liste[2]["params"]["reportTypes"] == amazon.BERICHT


def test_mollie_zahlungen_abrechnungen_ohne_kundendaten(tmp_path):
    from wsdatev.abruf import mollie

    class S:
        def get(self, url, **kw):
            assert kw["headers"]["Authorization"] == "Bearer live_x"
            if "/payments" in url:
                return Antwort({"_embedded": {"payments": [
                    {"id": "tr_1", "createdAt": "2026-10-27T10:00:00+00:00", "paidAt": "2026-10-28T10:00:00+00:00",
                     "amount": {"value": "5.00"}, "details": {"cardHolder": "X"}, "description": "geheim"},
                    {"id": "tr_0", "createdAt": "2026-08-01T10:00:00+00:00", "paidAt": "2026-08-01T10:00:00+00:00"}]}})
            if "/refunds" in url:
                return Antwort({"_embedded": {"refunds": [
                    {"id": "re_1", "createdAt": "2026-10-04T11:36:00+00:00", "paymentId": "tr_9",
                     "amount": {"value": "7.00"}, "description": "geheim"}]}})
            if "/settlements" in url:
                return Antwort({"_embedded": {"settlements": [
                    {"id": "stl_1", "reference": "1.2610.01", "settledAt": "2026-10-14T05:00:00+00:00", "periods": {}},
                    {"id": "stl_0", "reference": "1.2609.01", "settledAt": "2026-09-01T05:00:00+00:00"}]}})
            return Antwort({"_embedded": {"balance_transactions": [{"id": "b", "createdAt": "2026-09-01T00:00:00+00:00"}]}})

    abl = Ablage(tmp_path, "mollie", "haupt", "2026-10")
    assert mollie.abrufen(S(), "live_x", "2026-10", abl) == 1
    z = (abl.ordner / "zahlungen.json").read_text(encoding="utf-8")
    assert "cardHolder" not in z and "geheim" not in z and "tr_1" in z
    assert "stl_1" in (abl.ordner / "abrechnungen.json").read_text(encoding="utf-8")
    e = (abl.ordner / "erstattungen.json").read_text(encoding="utf-8")
    assert "re_1" in e and "geheim" not in e


def test_kaufland_signatur_testvektor_form_und_ablauf(tmp_path):
    from wsdatev.abruf import kaufland

    # Aufbau: METHOD\nURI\nBODY\nTIMESTAMP, HMAC-SHA256 hex
    import hashlib, hmac
    erwartet = hmac.new(b"s", b"GET\nhttps://x/v2/a?b=1\n\n5", hashlib.sha256).hexdigest()
    assert kaufland.signatur("s", "GET", "https://x/v2/a?b=1", "", 5) == erwartet

    class S:
        def __init__(self):
            self.status = iter(["pending", "done"])

        def post(self, url, **kw):
            assert "storefront=" in url and kw["headers"]["Shop-Client-Key"] == "ck"
            assert kw["headers"]["Shop-Signature"] == kaufland.signatur(
                "geheim", "POST", url, kw["data"], int(kw["headers"]["Shop-Timestamp"]))
            return Antwort({"data": {"id_report": 7}})

        def get(self, url, **kw):
            if url.endswith("/reports/7"):
                return Antwort({"data": {"status": next(self.status), "url": "https://dl/x.csv"}})
            a = Antwort({})
            a.content = b"kopf\nzeile\n"
            return a

    abl = Ablage(tmp_path, "kaufland", "haupt", "2026-10")
    n = kaufland.abrufen(S(), "ck", "geheim", "2026-10", abl, storefronts=("de",), warten=lambda s: None)
    assert n == 1 and (abl.ordner / "buchungen_de.csv").read_bytes() == b"kopf\nzeile\n"
    assert "geheim" not in (abl.ordner / "manifest.json").read_text(encoding="utf-8")


def test_shopify_link_header_und_zeitraum(tmp_path):
    from wsdatev.abruf import shopify

    class S:
        def post(self, url, **kw):
            assert url == "https://s.myshopify.com/admin/oauth/access_token"
            assert kw["data"]["grant_type"] == "client_credentials"
            return Antwort({"access_token": "tok"})

        def get(self, url, **kw):
            assert kw["headers"]["X-Shopify-Access-Token"] == "tok"
            if url.endswith("/orders.json"):
                assert kw["params"]["ids"] == "77" and kw["params"]["fields"] == "id,name"
                return Antwort({"orders": [{"id": 77, "name": "#SW1002"}]})
            if "page_info=2" in url:
                a = Antwort({"transactions": [{"id": 3, "processed_at": "2026-10-01T05:00:00Z"},
                                              {"id": 4, "processed_at": "2026-09-01T05:00:00Z"}]})
                a.headers = {}
                return a
            a = Antwort({"transactions": [{"id": 1, "processed_at": "2026-11-20T05:00:00Z"},
                                          {"id": 2, "processed_at": "2026-10-20T05:00:00Z", "source_order_id": 77}]})
            a.headers = {"Link": '<https://s.myshopify.com/x?page_info=2>; rel="next"'}
            return a

    abl = Ablage(tmp_path, "shopify", "haupt", "2026-10")
    assert shopify.abrufen(S(), "s.myshopify.com", "cid", "geheim", "2026-10", abl) == 2
    assert "SW1002" in (abl.ordner / "bestellungen.json").read_text(encoding="utf-8")


def test_ebay_token_paging_und_ohne_kaeufer(tmp_path):
    from wsdatev.abruf import ebay

    class S:
        def post(self, url, **kw):
            assert kw["data"]["grant_type"] == "refresh_token" and kw["auth"] == ("app", "cert")
            return Antwort({"access_token": "t"})

        def get(self, url, **kw):
            assert kw["headers"]["Authorization"] == "Bearer t"
            if url.endswith("/transaction"):
                o = kw["params"]["offset"]
                assert kw["params"]["filter"].startswith("transactionDate:[2026-09-30T00:00:00.000Z..")
                daten = [{"transactionId": str(o), "buyer": {"username": "x"}}]
                return Antwort({"transactions": daten, "total": 2})
            return Antwort({"payouts": [{"payoutId": "p"}], "total": 1})

    abl = Ablage(tmp_path, "ebay", "haupt", "2026-10")
    assert ebay.abrufen(S(), "app", "cert", "refresh", "2026-10", abl) == 2
    inhalt = (abl.ordner / "transaktionen.json").read_text(encoding="utf-8")
    assert "buyer" not in inhalt and "refresh" not in (abl.ordner / "manifest.json").read_text(encoding="utf-8")


def test_ebay_anmeldung_url_und_code():
    from wsdatev.abruf import ebay

    u = ebay.anmelde_url("app-1", "Wolff-RU")
    assert "client_id=app-1" in u and "redirect_uri=Wolff-RU" in u and "sell.finances" in u
    assert ebay.code_aus_url("https://signin.ebay.de/ws/eBayISAPI.dll?ThirdPartyAuthSucessFailure&isAuthSuccessful=true"
                             "&code=v%5E1.1%23abc&expires_in=299") == "v^1.1#abc"
    assert ebay.code_aus_url("v%5E1.1%23xyz") == "v^1.1#xyz"


def test_ebay_signatur_kopf_ed25519():
    import base64

    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    from wsdatev.abruf import ebay

    k = Ed25519PrivateKey.generate()
    der = k.private_bytes(serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    kopf = ebay.signatur_kopf("GET", "https://apiz.ebay.com/sell/finances/v1/transaction?limit=1", "JWE",
                              base64.b64encode(der).decode(), jetzt=1700000000)
    assert kopf["Signature-Input"] == ('sig1=("x-ebay-signature-key" "@method" "@path" "@authority");'
                                       'created=1700000000')
    basis = ('"x-ebay-signature-key": JWE\n"@method": GET\n"@path": /sell/finances/v1/transaction\n'
             '"@authority": apiz.ebay.com\n"@signature-params": ("x-ebay-signature-key" "@method" "@path" '
             '"@authority");created=1700000000')
    sig = base64.b64decode(kopf["Signature"][len("sig1=:"):-1])
    k.public_key().verify(sig, basis.encode())  # wirft bei falscher Signatur


def test_billbee_rechnungen_ohne_namen_und_seiten(tmp_path):
    from wsdatev.abruf import billbee

    class S:
        def get(self, url, **kw):
            assert kw["headers"]["X-Billbee-Api-Key"] == "k" and kw["auth"] == ("u", "p")
            s = kw["params"]["page"]
            if url.endswith("/orders"):
                assert kw["params"]["maxOrderDate"] == "2026-09-01"
                return Antwort({"Paging": {"TotalPages": 1}, "Data": [
                    {"BillBeeOrderId": 7, "OrderNumber": "302-1", "ShippedAt": "2026-08-01T09:00:00",
                     "InvoiceAddress": {"LastName": "Muster"}, "Customer": {"Email": "a@b.de"}}]})
            # maxInvoiceDate ist exklusiv -> Erster des Folgemonats
            assert url.endswith("/orders/invoices") and kw["params"]["maxInvoiceDate"] == "2026-09-01"
            return Antwort({"Paging": {"TotalPages": 2}, "Data": [
                {"InvoiceNumber": str(27361 + s), "Type": "invoice", "BillbeeId": 7,
                 "InvoiceDate": "2026-08-01T00:00:00", "TotalGross": 10.0, "LastName": "Muster", "FirstName": "Max",
                 "Email": "a@b.de", "CustomerNumber": 5,
                 "Positions": [{"TotalGrossValue": 10.0, "VatRate": 19, "Title": "x"}]}]})

    abl = Ablage(tmp_path, "billbee", "haupt", "2026-08")
    assert billbee.abrufen(S(), "k", "u", "p", "2026-08", abl, pause=0) == 2
    t = (abl.ordner / "rechnungen.json").read_text(encoding="utf-8")
    assert "Muster" not in t and "a@b.de" not in t and "27363" in t and '"Title"' not in t
    assert "CustomerNumber" not in t and '"TotalGrossValue": 10.0' in t
    a = (abl.ordner / "auftraege.json").read_text(encoding="utf-8")
    assert "Muster" not in a and "a@b.de" not in a and '"ShippedAt": "2026-08-01T09:00:00"' in a


def test_shopify_anmeldung_hmac_und_state():
    import hashlib
    import hmac

    from wsdatev.abruf import shopify

    u = shopify.anmelde_url("s.myshopify.com", "cid", "st")
    assert "redirect_uri=https%3A%2F%2Flocalhost%2Fwsdatev%2Fcallback" in u and "read_shopify_payments_payouts" in u
    teile = {"code": "abc", "shop": "s.myshopify.com", "state": "st", "timestamp": "1"}
    mac = hmac.new(b"geheim", "&".join(f"{k}={v}" for k, v in sorted(teile.items())).encode(),
                   hashlib.sha256).hexdigest()
    url = "https://localhost/wsdatev/callback?" + "&".join(f"{k}={v}" for k, v in teile.items()) + f"&hmac={mac}"
    assert shopify.pruefe_rueckleitung(url, "geheim", "st", "s.myshopify.com") == "abc"
    import pytest
    with pytest.raises(ValueError):
        shopify.pruefe_rueckleitung(url, "falsch", "st", "s.myshopify.com")
