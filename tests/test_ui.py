import shutil
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import yaml

from wsdatev import ui
from wsdatev.einstellungen import lade_kontierung

REPO = Path(__file__).resolve().parents[1]


def _server(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    shutil.copy(REPO / "config/kontierung_jtl2datev.yaml", tmp_path / "config/kontierung_jtl2datev.yaml")
    monkeypatch.chdir(tmp_path)
    cache = tmp_path / ui.ZA_CACHE
    cache.parent.mkdir(parents=True)
    cache.write_text('"id";"name";"anzahl";"summe";"letzte"\n"6";"PayPal";"120";"3.456,70";"09.12.2026"\n'
                     '"99";"Alt FF";"3";"20,00";"01.12.2026"\n"7";"Rechnung";"0";"0";""\n', encoding="utf-8-sig")
    ui.Handler.kontierung = Path("config/kontierung_jtl2datev.yaml")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}"


def _post(url, daten):
    from urllib.parse import urlencode
    req = urllib.request.Request(url, data=urlencode(daten).encode(), method="POST")
    return urllib.request.urlopen(req).read().decode()


def test_zahlungsarten_speichern_und_warnung(tmp_path, monkeypatch):
    srv, url = _server(tmp_path, monkeypatch)
    try:
        s = urllib.request.urlopen(url + "/zahlungsarten").read().decode()
        assert "Alt FF" in s and "nicht freigegeben" in s and "1 Zahlungsart(en)" in s
        _post(url + "/zahlungsarten", {"deb_6": "20300", "deb_15": "20600", "frei_99": "on"})
        k = lade_kontierung(Path("config/kontierung_jtl2datev.yaml"))
        assert k["debitor_je_zahlungsart"]["6"] == "20300" and k["debitor_je_zahlungsart"]["15"] == "20600"
        assert "66" not in k["debitor_je_zahlungsart"]          # Feld nicht gesendet = entfernt
        assert k["zahlungsarten_freigegeben"] == [99]
        s = urllib.request.urlopen(url + "/zahlungsarten").read().decode()
        assert "0 Zahlungsart(en)" in s
        # Grundlage unverändert
        assert yaml.safe_load(Path("config/kontierung_jtl2datev.yaml").read_text(encoding="utf-8"))["debitor_je_zahlungsart"][66] == 20001
    finally:
        srv.shutdown()


def test_erloese_und_anbieter(tmp_path, monkeypatch):
    srv, url = _server(tmp_path, monkeypatch)
    try:
        assert "OSS je Lieferland" in urllib.request.urlopen(url + "/erloese").read().decode()
        _post(url + "/erloese", {"standard_debitor": "20000", "drittland": "4120", "igl": "4125", "b2b_konto": "4409",
                                 "b2b_kundengruppen": "3, 15", "amazon_plattformen": "51", "inl_19.00": "4400",
                                 "oss_land_0": "at", "oss_konto_0": "4016", "oss_satz_0": "20",
                                 "oss_land_1": "FR", "oss_konto_1": "4011", "oss_satz_1": "20"})
        vk = lade_kontierung(Path("config/kontierung_jtl2datev.yaml"))["vk"]
        assert vk["oss_konten"] == {"AT": [4016, "20"], "FR": [4011, "20"]} and vk["b2b_kundengruppen"] == [3, 15]
        _post(url + "/anbieter", {"paypal__geldkonto": "1867", "paypal__gebuehren": "5903"})
        assert lade_kontierung(Path("config/kontierung_jtl2datev.yaml"))["paypal"]["gebuehren"] == 5903
        assert "Export starten" in urllib.request.urlopen(url + "/export").read().decode()
    finally:
        srv.shutdown()


def test_zugaenge_speichern_ohne_anzeige(tmp_path, monkeypatch):
    gespeichert = {}

    def holen(n):
        if n not in gespeichert:
            raise LookupError(n)
        return gespeichert[n]

    monkeypatch.setattr(ui.Handler, "holen", staticmethod(holen))
    monkeypatch.setattr(ui.Handler, "speichere", staticmethod(lambda n, u, g: gespeichert.__setitem__(n, (u, g)) or 1))
    srv, basis = _server(tmp_path, monkeypatch)
    try:
        s = urllib.request.urlopen(basis + "/zugaenge").read().decode()
        assert "wsdatev-billbee-key" in s and "fehlt" in s
        s = _post(basis + "/zugaenge/speichern", {"name": "wsdatev-billbee-key", "benutzer": "", "geheim": "GEHEIM123"})
        assert "gespeichert" in s and "GEHEIM123" not in s and gespeichert["wsdatev-billbee-key"][1] == "GEHEIM123"
        s = _post(basis + "/zugaenge/speichern", {"name": "fremd", "geheim": "x"})
        assert "Unbekannter Eintrag" in s
    finally:
        srv.shutdown()


def test_shopify_state_uebersteht_neustart(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from urllib.parse import parse_qs, urlparse

    from wsdatev import ui_zugaenge
    from wsdatev.abruf import shopify

    monkeypatch.chdir(tmp_path)
    app = SimpleNamespace(user="cid", password="geheim")
    link = ui_zugaenge.shopify_link("x.myshopify.com", lambda n: app)
    state = parse_qs(urlparse(link).query)["state"][0]
    ui_zugaenge._anmeldung.clear()  # Oberfläche neu gestartet
    gesehen = {}
    monkeypatch.setattr(shopify, "pruefe_rueckleitung", lambda url, sec, st, shop: gesehen.setdefault("state", st) and "c")
    monkeypatch.setattr(shopify, "code_tauschen", lambda *a: {"access_token": "t", "scope": shopify.SCOPES})
    msg = ui_zugaenge.shopify_verbinden("https://localhost/x", "x.myshopify.com", lambda n: app,
                                        lambda *a: 1, None)
    assert gesehen["state"] == state
    assert msg.startswith("Shopify verbunden")
