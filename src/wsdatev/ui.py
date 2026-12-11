"""Lokale Oberfläche für die Einstellungen: ``python -m wsdatev einstellungen``.

Läuft nur auf diesem Rechner (127.0.0.1) im Browser. Änderungen werden in
``config/einstellungen.yaml`` gespeichert und überlagern die aus JTL2Datev übernommene Kontierung.
Seiten: Zahlungsarten → Debitor (mit Positivliste), Erlöskonten (VK), Konten der Anbieter, Export.
"""

from __future__ import annotations

import csv
import html
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from wsdatev.einstellungen import AENDERUNGEN, lade_kontierung, speichere_aenderung

BASIS = Path("config/kontierung_jtl2datev.yaml")
ZA_CACHE = Path("exports/rohdaten/jtl/zahlungsarten.csv")
ANBIETER = ["paypal", "otto", "mollie", "kaufland", "shopify", "stripe", "zalando"]
e = html.escape

CSS = """
body{font:14px/1.45 system-ui,Segoe UI,sans-serif;margin:0;color:#1d2433;background:#f6f7f9}
header{background:#1d2433;color:#fff;padding:10px 24px;display:flex;gap:24px;align-items:center}
header b{font-size:15px} header a{color:#c9d3e6;text-decoration:none} header a.on{color:#fff;border-bottom:2px solid #7aa7ff}
main{padding:20px 24px;max-width:1150px} h1{font-size:19px;margin:0 0 4px} p.hint{color:#5b6478;margin:0 0 14px}
table{border-collapse:collapse;background:#fff;width:100%;box-shadow:0 1px 2px #0001}
th,td{padding:5px 8px;border-bottom:1px solid #e6e8ee;text-align:left;vertical-align:middle}
th{background:#eef1f6;font-weight:600;position:sticky;top:0} td.num{text-align:right;font-variant-numeric:tabular-nums}
input[type=text]{width:90px;padding:3px 5px;border:1px solid #c5cbd6;border-radius:3px}
input.wide{width:420px} tr.warn td{background:#fff4e0} tr.ruhe td{color:#8a92a3}
.badge{font-size:12px;padding:1px 6px;border-radius:9px;background:#e6e8ee} .badge.w{background:#ffd9a0}
button{background:#2f5bd3;color:#fff;border:0;border-radius:4px;padding:7px 14px;cursor:pointer;margin-top:12px}
button.sec{background:#e6e8ee;color:#1d2433} .ok{background:#e3f5e8;padding:8px 12px;border-radius:4px;margin-bottom:12px}
pre{background:#fff;padding:12px;border:1px solid #e6e8ee;white-space:pre-wrap;max-height:520px;overflow:auto}
fieldset{border:1px solid #dde1e8;background:#fff;margin:0 0 14px;padding:10px 14px} legend{font-weight:600}
label.f{display:inline-block;width:240px;color:#5b6478}
"""


def seite(titel: str, aktiv: str, inhalt: str, meldung: str = "") -> bytes:
    nav = "".join(f'<a href="/{k}" class="{"on" if k == aktiv else ""}">{n}</a>' for k, n in
                  [("zahlungsarten", "Zahlungsarten → Debitor"), ("erloese", "Erlöskonten"),
                   ("anbieter", "Konten der Anbieter"), ("zugaenge", "Zugänge"), ("export", "Export")])
    m = f'<div class="ok">{e(meldung)}</div>' if meldung else ""
    return (f"<!doctype html><html lang=de><meta charset=utf-8><title>{e(titel)} – wsdatev</title>"
            f"<style>{CSS}</style><header><b>wsdatev</b>{nav}</header><main>{m}{inhalt}</main></html>").encode()


def lese_zahlungsarten() -> list[dict[str, str]]:
    if not ZA_CACHE.exists():
        return []
    with ZA_CACHE.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def aktualisiere_zahlungsarten(skript: Path | None = None) -> None:
    from wsdatev import jtl

    jtl.abfrage_csv(jtl.sql_vorlage("zahlungsarten.sql", tage=90), ZA_CACHE, skript or jtl.STANDARD_SKRIPT)


def _dez(s: str) -> Decimal:
    try:
        return Decimal((s or "0").replace(".", "").replace(",", ".") if "," in (s or "") else (s or "0"))
    except InvalidOperation:
        return Decimal(0)


def _de(x: Decimal) -> str:
    return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def zahlungsarten_html(k: dict[str, Any]) -> str:
    deb = k.get("debitor_je_zahlungsart") or {}
    frei = {str(x) for x in (k.get("zahlungsarten_freigegeben") or [])}
    zeilen = lese_zahlungsarten()
    bekannt = {z["id"] for z in zeilen}
    for i in deb:   # Einträge aus der Kontierung, die (noch) nicht aus JTL geladen sind
        if i not in bekannt:
            zeilen.append({"id": i, "name": "", "anzahl": "0", "summe": "0", "letzte": ""})
    zeilen.sort(key=lambda z: (-int(z.get("anzahl") or 0), int(z["id"]) if z["id"].isdigit() else 0))
    warn = 0
    rows = []
    for z in zeilen:
        i, n = z["id"], int(z.get("anzahl") or 0)
        offen = n > 0 and not deb.get(i) and i not in frei
        warn += offen
        cls = "warn" if offen else ("ruhe" if n == 0 else "")
        status = ('<span class="badge w">ohne Debitor, nicht freigegeben</span>' if offen else
                  '<span class="badge">Standard-Debitor</span>' if not deb.get(i) and n else "")
        rows.append(
            f'<tr class="{cls}"><td>{e(i)}</td><td>{e(z.get("name", ""))}</td><td class=num>{n}</td>'
            f'<td class=num>{_de(_dez(z.get("summe", "0")))}</td><td>{e(z.get("letzte", ""))}</td>'
            f'<td><input type=text name="deb_{e(i)}" value="{e(str(deb.get(i, "")))}"></td>'
            f'<td><input type=checkbox name="frei_{e(i)}" {"checked" if i in frei else ""}></td><td>{status}</td></tr>')
    leer = "" if zeilen and ZA_CACHE.exists() else "<p class=hint>Noch keine Zahlungsarten aus JTL geladen.</p>"
    return f"""<h1>Zahlungsarten → Debitor</h1>
<p class=hint>Die Rechnung bekommt den Debitor ihrer Zahlungsart (außer der Kunde hat eine eigene Debitorennummer).
Zahlungsarten ohne Debitor landen auf dem Standard-Debitor {e(str((k.get('vk') or {}).get('standard_debitor', 20000)))};
„freigegeben“ heißt: das ist gewollt. Alle anderen meldet der Export als Warnung. {warn} Zahlungsart(en) mit Zahlungen
in den letzten 90 Tagen sind weder zugeordnet noch freigegeben.</p>{leer}
<form method=post action=/zahlungsarten/aktualisieren><button class=sec>Aus JTL aktualisieren</button></form>
<form method=post><table><tr><th>ID</th><th>Name in JTL</th><th>Zahlungen 90 T.</th><th>Summe €</th>
<th>letzte</th><th>Debitor</th><th>freigegeben</th><th></th></tr>{''.join(rows)}</table>
<button>Speichern</button></form>"""


def erloese_html(k: dict[str, Any]) -> str:
    vk = k.get("vk") or {}
    def feld(name: str, wert: Any, breit: bool = False) -> str:
        return f'<input type=text name="{name}" value="{e(str(wert if wert is not None else ""))}" {"class=wide" if breit else ""}>'
    inland = "".join(f"<tr><td>{e(str(s))} %</td><td>{feld('inl_' + str(s), v)}</td></tr>"
                     for s, v in (vk.get("inland_konten") or {}).items())
    oss = "".join(f"<tr><td>{feld('oss_land_' + str(n), l)}</td><td>{feld('oss_konto_' + str(n), w[0])}</td>"
                  f"<td>{feld('oss_satz_' + str(n), w[1])}</td></tr>"
                  for n, (l, w) in enumerate(sorted((vk.get("oss_konten") or {}).items())))
    n = len(vk.get("oss_konten") or {})
    oss += f"<tr><td>{feld(f'oss_land_{n}', '')}</td><td>{feld(f'oss_konto_{n}', '')}</td><td>{feld(f'oss_satz_{n}', '')}</td></tr>"
    return f"""<h1>Erlöskonten (Verkaufsbelege)</h1>
<p class=hint>Reihenfolge: Drittland → EU mit USt-ID (IGL) → EU ohne USt-ID (OSS je Land) → Inland (0 % immer
nach Satz, sonst B2B-Kundengruppen, sonst nach Steuersatz). Gutschriften wie ihre Rechnung.</p>
<form method=post><fieldset><legend>Allgemein</legend>
<label class=f>Standard-Debitor</label>{feld('standard_debitor', vk.get('standard_debitor'))}<br>
<label class=f>Drittland</label>{feld('drittland', vk.get('drittland'))}<br>
<label class=f>EU mit USt-ID (IGL)</label>{feld('igl', vk.get('igl'))}<br>
<label class=f>B2B-Konto</label>{feld('b2b_konto', vk.get('b2b_konto'))}<br>
<label class=f>B2B-Kundengruppen (Komma)</label>{feld('b2b_kundengruppen', ', '.join(str(x) for x in vk.get('b2b_kundengruppen') or []), True)}<br>
<label class=f>Amazon-Plattformen (Komma)</label>{feld('amazon_plattformen', ', '.join(str(x) for x in vk.get('amazon_plattformen') or []), True)}
</fieldset><fieldset><legend>Inland je Steuersatz</legend><table><tr><th>Satz</th><th>Konto</th></tr>{inland}</table></fieldset>
<fieldset><legend>OSS je Lieferland (leere Zeile = neu; Land leeren = löschen)</legend>
<table><tr><th>Land (ISO)</th><th>Konto</th><th>Steuersatz %</th></tr>{oss}</table></fieldset>
<button>Speichern</button></form>"""


def anbieter_html(k: dict[str, Any]) -> str:
    teile = []
    for a in ANBIETER:
        abschnitt = k.get(a)
        if not isinstance(abschnitt, dict):
            continue
        felder = "".join(f'<label class=f>{e(str(s))}</label><input type=text name="{e(a)}__{e(str(s))}" '
                         f'value="{e(str(v if v is not None else ""))}"><br>'
                         for s, v in abschnitt.items() if not isinstance(v, (dict, list)))
        teile.append(f"<fieldset><legend>{e(a.capitalize())}</legend>{felder}</fieldset>")
    return ("<h1>Konten der Anbieter</h1><p class=hint>Geldkonten, Gebühren- und Transitkonten je Zahlungsanbieter "
            "bzw. Marktplatz (Werte aus JTL2Datev, hier änderbar).</p><form method=post>"
            + "".join(teile) + "<button>Speichern</button></form>")


def export_html(ausgabe: str = "") -> str:
    aus = f"<h1 style='margin-top:20px'>Ergebnis</h1><pre>{e(ausgabe)}</pre>" if ausgabe else ""
    return f"""<h1>Export</h1><p class=hint>Teil 1 nach dem 20.: Verkaufsbelege 01.–20. Teil 2 nach Monatsende:
Verkaufsbelege 21.–Ende, Amazon, PayPal, Mollie, eBay (Daten werden automatisch geholt), OTTO (Kontoauszug angeben).
Die Dateien landen in exports\\JJJJ-MM.</p>
<form method=post><fieldset><label class=f>Monat (JJJJ-MM)</label><input type=text name=monat required pattern="\\d{{4}}-\\d{{2}}"><br>
<label class=f>Teil</label><select name=teil><option value=1>Teil 1 (01.–20.)</option><option value=2>Teil 2 (21.–Ende + Zahlungen)</option><option value=0>ganzer Monat</option></select><br>
<label class=f>OTTO-Kontoauszug (Pfad, optional)</label><input type=text name=otto class=wide></fieldset>
<button>Export starten</button></form>{aus}"""


def _liste(s: str) -> list[int]:
    return [int(x) for x in s.replace(";", ",").split(",") if x.strip().isdigit()]


def _zahl(s: str) -> Any:
    s = s.strip()
    return int(s) if s.isdigit() else s


def _holen(name: str) -> Any:
    from wsdatev.config import get_credential

    return get_credential(name)


def _speichere(name: str, user: str, geheim: str) -> int:
    from wsdatev.config import speichere_credential

    return speichere_credential(name, user, geheim)


class Handler(BaseHTTPRequestHandler):
    kontierung = BASIS
    holen = staticmethod(_holen)
    speichere = staticmethod(_speichere)

    def log_message(self, *a: Any) -> None:  # leise
        pass

    def _antwort(self, body: bytes, status: int = 200) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def _weiter(self, ziel: str) -> None:
        self.send_response(303)
        self.send_header("Location", ziel)
        self.end_headers()

    def _k(self) -> dict[str, Any]:
        return lade_kontierung(self.kontierung)

    def do_GET(self) -> None:
        pfad, _, frage = self.path.partition("?")
        m = "Gespeichert." if "ok" in frage else ""
        k = self._k()
        if pfad in ("/", "/zahlungsarten"):
            return self._antwort(seite("Zahlungsarten", "zahlungsarten", zahlungsarten_html(k), m))
        if pfad == "/erloese":
            return self._antwort(seite("Erlöskonten", "erloese", erloese_html(k), m))
        if pfad == "/anbieter":
            return self._antwort(seite("Anbieter", "anbieter", anbieter_html(k), m))
        if pfad == "/export":
            return self._antwort(seite("Export", "export", export_html()))
        if pfad == "/zugaenge":
            return self._antwort(seite("Zugänge", "zugaenge", self._zugaenge_html()))
        self._antwort(b"nicht gefunden", 404)

    def do_POST(self) -> None:
        if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
            return self._antwort(b"abgelehnt", 403)   # nur Formulare dieser Oberfläche
        n = int(self.headers.get("Content-Length") or 0)
        f = {a: b[0] for a, b in parse_qs(self.rfile.read(n).decode("utf-8"), keep_blank_values=True).items()}
        k = self._k()
        ziel = AENDERUNGEN if self.kontierung == BASIS else self.kontierung.parent / AENDERUNGEN.name
        if self.path == "/zahlungsarten/aktualisieren":
            try:
                aktualisiere_zahlungsarten()
            except Exception as ex:  # noqa: BLE001
                return self._antwort(seite("Zahlungsarten", "zahlungsarten", zahlungsarten_html(k),
                                           f"JTL-Abfrage fehlgeschlagen: {ex}"))
            return self._weiter("/zahlungsarten")
        if self.path == "/zahlungsarten":
            deb = {a[4:]: _zahl(b) for a, b in f.items() if a.startswith("deb_") and b.strip()}
            frei = sorted(int(a[5:]) for a in f if a.startswith("frei_") and a[5:].isdigit())
            speichere_aenderung("debitor_je_zahlungsart", {int(a) if a.isdigit() else a: b for a, b in deb.items()}, ziel)
            speichere_aenderung("zahlungsarten_freigegeben", frei, ziel)
            return self._weiter("/zahlungsarten?ok")
        if self.path == "/erloese":
            vk = dict(k.get("vk") or {})
            for s in ("standard_debitor", "drittland", "igl", "b2b_konto"):
                if f.get(s, "").strip():
                    vk[s] = _zahl(f[s])
            vk["b2b_kundengruppen"] = _liste(f.get("b2b_kundengruppen", ""))
            vk["amazon_plattformen"] = _liste(f.get("amazon_plattformen", ""))
            vk["inland_konten"] = {a[4:]: _zahl(b) for a, b in f.items() if a.startswith("inl_") and b.strip()}
            oss = {}
            for a, b in f.items():
                if a.startswith("oss_land_") and b.strip():
                    i = a[9:]
                    oss[b.strip().upper()] = [_zahl(f.get(f"oss_konto_{i}", "")), f.get(f"oss_satz_{i}", "").strip()]
            vk["oss_konten"] = oss
            speichere_aenderung("vk", vk, ziel)
            return self._weiter("/erloese?ok")
        if self.path == "/anbieter":
            for a in ANBIETER:
                if isinstance(k.get(a), dict):
                    neu = dict(k[a])
                    for s in list(neu):
                        if f"{a}__{s}" in f and not isinstance(neu[s], (dict, list)):
                            neu[s] = _zahl(f[f"{a}__{s}"])
                    speichere_aenderung(a, neu, ziel)
            return self._weiter("/anbieter?ok")
        if self.path.startswith("/zugaenge/"):
            return self._zugaenge_post(f, k)
        if self.path == "/export":
            befehl = [sys.executable, "-m", "wsdatev", "monat", "--monat", f.get("monat", ""), "--teil", f.get("teil", "1")]
            if f.get("otto", "").strip():
                befehl += ["--otto-datei", f["otto"].strip()]
            r = subprocess.run(befehl, capture_output=True, text=True, timeout=3600)
            prot = Path("exports") / f.get("monat", "") / "protokoll.txt"
            text = (r.stdout + r.stderr).strip() + ("\n\n" + prot.read_text(encoding="utf-8") if prot.exists() else "")
            return self._antwort(seite("Export", "export", export_html(text)))
        self._antwort(b"nicht gefunden", 404)


def _shop(k: dict[str, Any]) -> str:
    return str((k.get("shopify") or {}).get("shop") or "")


def _zugaenge_html(self: Handler, link: str = "") -> str:
    from wsdatev import ui_zugaenge as z

    return z.html_seite(self.holen, link, _shop(self._k()))


def _zugaenge_post(self: Handler, f: dict[str, str], k: dict[str, Any]) -> None:
    import requests

    from wsdatev import ui_zugaenge as z

    link, meldung = "", ""
    try:
        if self.path == "/zugaenge/speichern":
            meldung = z.speichern(f, self.speichere)
        elif self.path == "/zugaenge/ebay-link":
            link, meldung = z.ebay_link(f.get("runame", ""), self.holen), "Link öffnen, als wolffstore_gmbh anmelden, zustimmen, dann die Adresse unten einfügen."
        elif self.path == "/zugaenge/ebay-code":
            meldung = z.ebay_verbinden(f.get("url", ""), self.holen, self.speichere, requests.Session())
        elif self.path == "/zugaenge/ebay-signatur":
            meldung = z.ebay_signatur(self.holen, self.speichere, requests.Session())
        elif self.path == "/zugaenge/shopify-link":
            link, meldung = z.shopify_link(_shop(k), self.holen), "Diesen Link Thomas schicken. Seine zurückgeschickte Adresse unten einfügen (gilt nur kurz)."
        elif self.path == "/zugaenge/shopify-code":
            meldung = z.shopify_verbinden(f.get("url", ""), _shop(k), self.holen, self.speichere, requests.Session())
        else:
            return self._antwort(b"nicht gefunden", 404)
    except LookupError as ex:
        meldung = f"Zugang fehlt: {ex}"
    except Exception as ex:  # noqa: BLE001 – Fehler in der Oberfläche zeigen
        meldung = f"Fehler: {type(ex).__name__}: {str(ex)[:300]}"
    self._antwort(seite("Zugänge", "zugaenge", _zugaenge_html(self, link), meldung))


Handler._zugaenge_html = _zugaenge_html  # type: ignore[attr-defined]
Handler._zugaenge_post = _zugaenge_post  # type: ignore[attr-defined]


def starten(port: int = 8765, kontierung: Path = BASIS, oeffnen: bool = True) -> None:
    Handler.kontierung = kontierung
    import socket

    url = f"http://127.0.0.1:{port}/"

    class Server(ThreadingHTTPServer):
        allow_reuse_address = False  # Windows erlaubt sonst doppeltes Binden

    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            laeuft = True
    except OSError:
        laeuft = False
    try:
        if laeuft:
            raise OSError("läuft schon")
        srv = Server(("127.0.0.1", port), Handler)
    except OSError:  # läuft schon -> nur den Browser öffnen
        if oeffnen:
            import webbrowser

            webbrowser.open(url)
        return
    print(f"Einstellungen: {url}  (beenden mit Strg+C)")
    if oeffnen:
        import webbrowser

        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
