"""Kaufland: Buchungsreport (CSV) über die Seller API v2.

Zugang: Windows-Anmeldeinformationsverwaltung, Dienst ``wsdatev-kaufland``
(Benutzer = Client Key, Passwort = Secret Key).

Die API hat keine Endpunkte für Transaktionen oder Auszahlungen; die Buchhaltungsdaten kommen
als Buchungsreport: POST /reports/bookings-new (asynchron), dann GET /reports/{id} bis
Status "done", dann die CSV unter "url" laden. Die Datei wird unverändert abgelegt.

Signatur: HMAC-SHA256 (hex) mit dem Secret Key über METHOD\\nURI\\nBODY\\nTIMESTAMP, URI = volle
URL inkl. Query, BODY = exakter JSON-Text (ohne Body ""), Timestamp = Unix-Sekunden.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from datetime import date, timedelta
from typing import Any, Callable

from .basis import Ablage, AbrufFehler, HttpSession, pruefe

API = "https://sellerapi.kaufland.com/v2"


def signatur(secret: str, methode: str, uri: str, body: str, ts: int) -> str:
    text = "\n".join([methode, uri, body, str(ts)])
    return hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()


def _kopf(client_key: str, secret: str, methode: str, uri: str, body: str, jetzt: Callable[[], float]) -> dict:
    ts = int(jetzt())
    k = {"Accept": "application/json", "Shop-Client-Key": client_key, "Shop-Timestamp": str(ts),
         "Shop-Signature": signatur(secret, methode, uri, body, ts), "User-Agent": "Inhouse_development"}
    if body:
        k["Content-Type"] = "application/json"
    return k


def buchungsreport(session: HttpSession, client_key: str, secret: str, storefront: str, von: date, bis: date,
                   warten: Callable[[float], None] = time.sleep, jetzt: Callable[[], float] = time.time,
                   max_versuche: int = 120) -> bytes:
    uri = f"{API}/reports/bookings-new?storefront={storefront}&version=v2"
    body = json.dumps({"date_from": von.isoformat(), "date_to": bis.isoformat()}, separators=(",", ":"))
    r = pruefe(session.post(uri, data=body, headers=_kopf(client_key, secret, "POST", uri, body, jetzt),
                            timeout=60), f"Kaufland-Report anfordern ({storefront})")
    rid = (r.json().get("data") or r.json()).get("id_report")
    if not rid:
        raise AbrufFehler("Kaufland: keine Report-ID erhalten")
    for _ in range(max_versuche):
        u = f"{API}/reports/{rid}"
        d = pruefe(session.get(u, headers=_kopf(client_key, secret, "GET", u, "", jetzt), timeout=60),
                   "Kaufland-Report Status").json()
        d = d.get("data") or d
        if d.get("status") == "done" and d.get("url"):
            return pruefe(session.get(d["url"], timeout=300), "Kaufland-Report laden").content
        if d.get("status") in ("error", "failed"):
            raise AbrufFehler(f"Kaufland-Report {rid}: Status {d.get('status')}")
        warten(10)
    raise AbrufFehler(f"Kaufland-Report {rid} nicht fertig geworden")


def abrufen(session: HttpSession, client_key: str, secret: str, monat: str, ablage: Ablage,
            storefronts: tuple[str, ...] = ("de", "at"), **kw: Any) -> int:
    j, m = (int(x) for x in monat.split("-"))
    von = date(j, m, 1)
    bis = date(j + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    n = 0
    for sf in storefronts:
        daten = buchungsreport(session, client_key, secret, sf, von, bis, **kw)
        ablage.schreibe(f"buchungen_{sf}.csv", daten, daten.count(b"\n"))
        n += 1
    ablage.abschliessen(quelle="Kaufland Seller API v2 /reports/bookings-new", von=von.isoformat(),
                        bis=bis.isoformat(), storefronts=list(storefronts))
    return n
