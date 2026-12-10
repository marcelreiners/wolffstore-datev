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
