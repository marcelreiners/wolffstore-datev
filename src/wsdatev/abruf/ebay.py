"""eBay: Transaktionen und Auszahlungen über die Sell Finances API.

Zugang (eigene App unter developer.ebay.com, Production-Keyset), Windows-Anmeldeinformationsverwaltung:
- ``wsdatev-ebay-app``: Benutzer = App ID (Client ID), Passwort = Cert ID (Client Secret)
- ``wsdatev-ebay`` (bzw. ``wsdatev-ebay-<konto>``): Passwort = Refresh Token des Verkäuferkontos
  (Scope sell.finances, 18 Monate gültig)

Je Lauf wird ein Zugriffstoken (2 h) aus dem Refresh Token geholt und nicht gespeichert.
Datensparsamkeit: Angaben zum Käufer (``buyer``) werden vor dem Ablegen entfernt.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from .basis import Ablage, HttpSession, monat_grenzen, pruefe

TOKEN_URL = "https://api.ebay.com/identity/v1/oauth2/token"
API = "https://apiz.ebay.com/sell/finances/v1"
SCOPE = "https://api.ebay.com/oauth/api_scope/sell.finances"
SEITE = 1000
MARKTPLATZ = "EBAY_DE"
VORLAUF_TAGE = 1
NACHLAUF_TAGE = 1


def token(session: HttpSession, app_id: str, cert_id: str, refresh: str) -> str:
    r = pruefe(session.post(TOKEN_URL, auth=(app_id, cert_id),
                            data={"grant_type": "refresh_token", "refresh_token": refresh, "scope": SCOPE},
                            timeout=60), "eBay-Token")
    return r.json()["access_token"]


def _zeit(d) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _liste(session: HttpSession, tok: str, pfad: str, feld: str, filt: str, schluessel: str) -> list[dict[str, Any]]:
    kopf = {"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": MARKTPLATZ}
    alle: list[dict[str, Any]] = []
    offset = 0
    while True:
        j = pruefe(session.get(f"{API}/{pfad}", headers=kopf,
                               params={"filter": f"{feld}:[{filt}]", "limit": SEITE, "offset": offset},
                               timeout=120), f"eBay {pfad}").json()
        seite = j.get(schluessel, []) or []
        for e in seite:
            e.pop("buyer", None)
        alle.extend(seite)
        offset += len(seite)
        if not seite or offset >= int(j.get("total", 0) or 0):
            return alle


def abrufen(session: HttpSession, app_id: str, cert_id: str, refresh: str, monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=VORLAUF_TAGE), ende + timedelta(days=NACHLAUF_TAGE)
    tok = token(session, app_id, cert_id, refresh)
    filt = f"{_zeit(start)}..{_zeit(ende - timedelta(milliseconds=1))}"
    tx = _liste(session, tok, "transaction", "transactionDate", filt, "transactions")
    po = _liste(session, tok, "payout", "payoutDate", filt, "payouts")
    ablage.schreibe_json("transaktionen.json", tx, len(tx))
    ablage.schreibe_json("auszahlungen.json", po, len(po))
    ablage.abschliessen(quelle="eBay Sell Finances API (transaction, payout)", marktplatz=MARKTPLATZ,
                        von=_zeit(start), bis=_zeit(ende))
    return len(tx)
