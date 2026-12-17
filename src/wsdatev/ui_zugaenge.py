"""Seite „Zugänge“ der Oberfläche: Tresor-Einträge anlegen und Plattformen verbinden, ohne PowerShell.

Werte werden nie angezeigt, nur „vorhanden“/„fehlt“. Gespeichert wird über ``speichere_credential``
(Windows-Anmeldeinformationsverwaltung). eBay- und Shopify-Anmeldung laufen über Knopf + eingefügte Adresse.
"""

from __future__ import annotations

import html
import json
import secrets
from pathlib import Path
from typing import Any, Callable

e = html.escape

# name, Titel, Feld 1 (Benutzer), Feld 2 (Geheimnis), Hinweis (HTML)
EINTRAEGE: list[tuple[str, str, str, str, str]] = [
    ("wsdatev-paypal", "PayPal", "Client-ID", "Secret",
     'PayPal-App unter <a href="https://developer.paypal.com/dashboard/applications/live" target=_blank>developer.paypal.com</a>'),
    ("wsdatev-mollie", "Mollie", "Benutzer (beliebig, z. B. mollie)", "Live-API-Key (live_…)",
     '<a href="https://my.mollie.com/dashboard/developers/api-keys" target=_blank>Mollie → Entwickler → API-Schlüssel</a>'),
    ("wsdatev-ebay-app", "eBay App", "App ID (Client ID)", "Cert ID (Client Secret)",
     '<a href="https://developer.ebay.com/my/keys" target=_blank>eBay Developer → Application Keys (Production)</a>'),
    ("wsdatev-shopify-lesen", "Shopify Lese-App", "Client ID", "Secret",
     '<a href="https://dev.shopify.com/dashboard/152477117/apps/458972364801/settings" target=_blank>'
     'Dev Dashboard → wsdatev-buchhaltung → Settings</a> (nicht die Connector-App!)'),
    ("wsdatev-billbee-key", "Billbee API-Key", "(leer lassen)", "API-Key von Billbee", "kommt per E-Mail von support@billbee.io"),
    ("wsdatev-billbee", "Billbee Benutzer", "Billbee-Benutzername", "API-Passwort",
     '<a href="https://app.billbee.io" target=_blank>Billbee → Einstellungen → API</a>'),
    ("wsdatev-kaufland", "Kaufland (gesperrt, vorbereitet)", "Client Key", "Secret Key", "nur bei Bedarf"),
]
VERBINDUNGEN = [("wsdatev-ebay", "eBay-Verkäuferkonto (wolffstore_gmbh)"),
                ("wsdatev-ebay-signatur", "eBay-Signaturschlüssel"),
                ("wsdatev-shopify-token", "Shopify-Installation im Smartwash-Shop")]

_status_cache: dict[str, bool] = {}
_anmeldung: dict[str, str] = {}
# Shopify-state zusätzlich auf Platte, damit ein Link einen Neustart der Oberfläche übersteht
# (Thomas installiert oft erst Stunden später). Gleiche Datei wie ``wsdatev shopify-anmelden``.
SHOPIFY_STATE_DATEI = Path("exports") / "rohdaten" / "shopify" / "anmelde_state.txt"


def vorhanden(name: str, holen: Callable[[str], Any]) -> bool:
    try:
        holen(name)
        return True
    except LookupError:
        return False
    except Exception:  # noqa: BLE001 – kein Tresor (z. B. Test) -> fehlt
        return False


def html_seite(holen: Callable[[str], Any], meldung_link: str = "", shop: str = "") -> str:
    zeilen = []
    for name, titel, f1, f2, hinweis in EINTRAEGE:
        ok = vorhanden(name, holen)
        zeilen.append(
            f"<tr><td><b>{e(titel)}</b><br><small>{e(name)}</small></td>"
            f"<td>{'<span class=badge>vorhanden</span>' if ok else '<span class=\"badge w\">fehlt</span>'}</td>"
            f"<td><form method=post action=/zugaenge/speichern><input type=hidden name=name value=\"{e(name)}\">"
            f"<input type=text name=benutzer placeholder=\"{e(f1)}\" style=width:180px> "
            f"<input type=password name=geheim placeholder=\"{e(f2)}\" style=width:220px autocomplete=off> "
            f"<button style=margin:0>Speichern</button></form><small>{hinweis}</small></td></tr>")
    verb = "".join(f"<tr><td>{e(t)}</td><td>{'<span class=badge>verbunden</span>' if vorhanden(n, holen) else '<span class=\"badge w\">fehlt</span>'}</td></tr>"
                   for n, t in VERBINDUNGEN)
    link = (f"<div class=ok>Link (für Thomas bzw. zum Öffnen): <br><input class=wide readonly value=\"{e(meldung_link)}\" "
            f"onclick=this.select()></div>") if meldung_link else ""
    return f"""<h1>Zugänge</h1><p class=hint>Zugangsdaten liegen nur im Windows-Tresor dieses PCs. Hier werden sie nie angezeigt.
Zum Ändern einfach neu speichern.</p>
<table><tr><th>Zugang</th><th>Status</th><th>Eintragen</th></tr>{''.join(zeilen)}</table>
<h1 style="margin-top:22px">Plattformen verbinden</h1>{link}
<table><tr><th>Verbindung</th><th>Status</th></tr>{verb}</table>
<fieldset><legend>eBay verbinden</legend>
<form method=post action=/zugaenge/ebay-link><label class=f>RuName (eBay → User Tokens)</label>
<input type=text name=runame class=wide><button>1. Anmeldelink erzeugen</button></form>
<form method=post action=/zugaenge/ebay-code><label class=f>2. Adresse nach der Anmeldung</label>
<input type=text name=url class=wide><button>Verbinden</button></form>
<form method=post action=/zugaenge/ebay-signatur><button class=sec>Signaturschlüssel erzeugen (einmalig)</button></form>
</fieldset>
<fieldset><legend>Shopify Smartwash ({e(shop)})</legend>
<form method=post action=/zugaenge/shopify-link><button>1. Installationslink für Thomas erzeugen</button></form>
<form method=post action=/zugaenge/shopify-code><label class=f>2. Adresse, die Thomas zurückschickt</label>
<input type=text name=url class=wide><button>Verbinden</button></form></fieldset>"""


def speichern(f: dict[str, str], speichere: Callable[[str, str, str], int]) -> str:
    name = f.get("name", "")
    if name not in {x[0] for x in EINTRAEGE}:
        return "Unbekannter Eintrag."
    geheim = f.get("geheim", "").strip()
    if not geheim:
        return "Kein Geheimnis eingegeben – nichts gespeichert."
    speichere(name, f.get("benutzer", "").strip() or name, geheim)
    return f"{name} gespeichert."


def ebay_link(runame: str, holen: Callable[[str], Any]) -> str:
    from wsdatev.abruf import ebay

    app = holen("wsdatev-ebay-app")
    _anmeldung["ebay_runame"] = runame.strip()
    return ebay.anmelde_url(app.user, runame.strip())


def ebay_verbinden(url: str, holen: Callable[[str], Any], speichere: Callable[[str, str, str], int], session) -> str:
    from wsdatev.abruf import ebay

    app = holen("wsdatev-ebay-app")
    runame = _anmeldung.get("ebay_runame")
    if not runame:
        return "Bitte zuerst den Anmeldelink erzeugen."
    refresh = ebay.refresh_token_holen(session, app.user, app.password, runame, ebay.code_aus_url(url))
    speichere("wsdatev-ebay", "wolffstore_gmbh", refresh)
    return "eBay verbunden."


def ebay_signatur(holen: Callable[[str], Any], speichere: Callable[[str, str, str], int], session) -> str:
    from wsdatev.abruf import ebay

    if vorhanden("wsdatev-ebay-signatur", holen):
        return "Signaturschlüssel ist schon vorhanden."
    app = holen("wsdatev-ebay-app")
    k = ebay.signaturschluessel_erzeugen(session, app.user, app.password)
    speichere("wsdatev-ebay-signatur", k["signingKeyId"], json.dumps({"jwe": k["jwe"], "privateKey": k["privateKey"]}))
    return "Signaturschlüssel erzeugt und gespeichert."


def shopify_link(shop: str, holen: Callable[[str], Any]) -> str:
    from wsdatev.abruf import shopify

    app = holen("wsdatev-shopify-lesen")
    state = secrets.token_urlsafe(16)
    _anmeldung["shopify_state"] = state
    SHOPIFY_STATE_DATEI.parent.mkdir(parents=True, exist_ok=True)
    SHOPIFY_STATE_DATEI.write_text(state, encoding="utf-8")
    return shopify.anmelde_url(shop, app.user, state)


def shopify_verbinden(url: str, shop: str, holen: Callable[[str], Any], speichere: Callable[[str, str, str], int],
                      session) -> str:
    from wsdatev.abruf import shopify

    app = holen("wsdatev-shopify-lesen")
    state = _anmeldung.get("shopify_state")
    if not state and SHOPIFY_STATE_DATEI.exists():
        state = SHOPIFY_STATE_DATEI.read_text(encoding="utf-8").strip()
    if not state:
        return "Bitte zuerst den Installationslink erzeugen."
    code = shopify.pruefe_rueckleitung(url, app.password, state, shop)
    antwort = shopify.code_tauschen(session, shop, app.user, app.password, code)
    speichere("wsdatev-shopify-token", shop, antwort["access_token"])
    fehlend = set(shopify.SCOPES.split(",")) - set((antwort.get("scope") or "").split(","))
    return "Shopify verbunden." + (f" Achtung, Rechte fehlen: {', '.join(sorted(fehlend))}" if fehlend else "")
