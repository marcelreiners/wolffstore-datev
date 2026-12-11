"""eBay: Transaktionen und Auszahlungen über die Sell Finances API.

Zugang (eigene App unter developer.ebay.com, Production-Keyset), Windows-Anmeldeinformationsverwaltung:
- ``wsdatev-ebay-app``: Benutzer = App ID (Client ID), Passwort = Cert ID (Client Secret)
- ``wsdatev-ebay`` (bzw. ``wsdatev-ebay-<konto>``): Passwort = Refresh Token des Verkäuferkontos
  (Scope sell.finances, 18 Monate gültig)

- ``wsdatev-ebay-signatur``: Benutzer = signingKeyId, Passwort = JSON mit ``jwe`` und ``privateKey``
  (Ed25519, über die Key Management API erzeugt; Finances API verlangt für EU-Verkäufer Signaturen
  nach RFC 9421)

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


AUTH_URL = "https://auth.ebay.com/oauth2/authorize"
ANMELDE_SCOPES = "https://api.ebay.com/oauth/api_scope " + SCOPE


def anmelde_url(app_id: str, runame: str) -> str:
    from urllib.parse import urlencode

    return AUTH_URL + "?" + urlencode({"client_id": app_id, "response_type": "code", "redirect_uri": runame,
                                       "scope": ANMELDE_SCOPES, "prompt": "login"})


def code_aus_url(text: str) -> str:
    """Den Autorisierungscode aus der kopierten Adresse (oder den Code selbst) holen."""
    from urllib.parse import parse_qs, unquote, urlparse

    text = text.strip()
    if "code=" in text:
        return parse_qs(urlparse(text).query).get("code", [""])[0]
    return unquote(text)


def refresh_token_holen(session: HttpSession, app_id: str, cert_id: str, runame: str, code: str) -> str:
    r = pruefe(session.post(TOKEN_URL, auth=(app_id, cert_id),
                            data={"grant_type": "authorization_code", "code": code, "redirect_uri": runame},
                            timeout=60), "eBay-Anmeldung")
    return r.json()["refresh_token"]


KEY_MGMT = "https://apiz.ebay.com/developer/key_management/v1/signing_key"
SIGNATUR_FELDER = '("x-ebay-signature-key" "@method" "@path" "@authority")'


def app_token(session: HttpSession, app_id: str, cert_id: str) -> str:
    r = pruefe(session.post(TOKEN_URL, auth=(app_id, cert_id),
                            data={"grant_type": "client_credentials",
                                  "scope": "https://api.ebay.com/oauth/api_scope"}, timeout=60), "eBay-App-Token")
    return r.json()["access_token"]


def signaturschluessel_erzeugen(session: HttpSession, app_id: str, cert_id: str) -> dict[str, str]:
    tok = app_token(session, app_id, cert_id)
    r = pruefe(session.post(KEY_MGMT, headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"},
                            json={"signingKeyCipher": "ED25519"}, timeout=60), "eBay-Signaturschlüssel")
    j = r.json()
    return {"signingKeyId": j["signingKeyId"], "jwe": j["jwe"], "privateKey": j["privateKey"]}


def _privater_schluessel(text: str):
    import base64

    from cryptography.hazmat.primitives import serialization

    text = text.strip()
    if text.startswith("-----"):
        return serialization.load_pem_private_key(text.encode(), password=None)
    return serialization.load_der_private_key(base64.b64decode(text), password=None)


def signatur_kopf(methode: str, url: str, jwe: str, private_key: str, jetzt: int | None = None) -> dict[str, str]:
    """Header für eBay-Digitalsignaturen (RFC 9421, Ed25519) bei Anfragen ohne Body."""
    import base64
    import time
    from urllib.parse import urlparse

    u = urlparse(url)
    created = int(jetzt if jetzt is not None else time.time())
    params = f"{SIGNATUR_FELDER};created={created}"
    basis = (f'"x-ebay-signature-key": {jwe}\n"@method": {methode.upper()}\n"@path": {u.path}\n'
             f'"@authority": {u.netloc}\n"@signature-params": {params}')
    sig = _privater_schluessel(private_key).sign(basis.encode())
    return {"x-ebay-signature-key": jwe, "Signature-Input": f"sig1={params}",
            "Signature": f"sig1=:{base64.b64encode(sig).decode()}:"}


def token(session: HttpSession, app_id: str, cert_id: str, refresh: str) -> str:
    r = pruefe(session.post(TOKEN_URL, auth=(app_id, cert_id),
                            data={"grant_type": "refresh_token", "refresh_token": refresh, "scope": SCOPE},
                            timeout=60), "eBay-Token")
    return r.json()["access_token"]


def _zeit(d) -> str:
    return d.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _liste(session: HttpSession, tok: str, pfad: str, feld: str, filt: str, schluessel: str,
           signatur: dict[str, str] | None = None) -> list[dict[str, Any]]:
    kopf = {"Authorization": f"Bearer {tok}", "X-EBAY-C-MARKETPLACE-ID": MARKTPLATZ}
    if signatur:
        kopf.update(signatur_kopf("GET", f"{API}/{pfad}", signatur["jwe"], signatur["privateKey"]))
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


def abrufen(session: HttpSession, app_id: str, cert_id: str, refresh: str, monat: str, ablage: Ablage,
            signatur: dict[str, str] | None = None) -> int:
    start, ende = monat_grenzen(monat)
    start, ende = start - timedelta(days=VORLAUF_TAGE), ende + timedelta(days=NACHLAUF_TAGE)
    tok = token(session, app_id, cert_id, refresh)
    filt = f"{_zeit(start)}..{_zeit(ende - timedelta(milliseconds=1))}"
    tx = _liste(session, tok, "transaction", "transactionDate", filt, "transactions", signatur)
    po = _liste(session, tok, "payout", "payoutDate", filt, "payouts", signatur)
    ablage.schreibe_json("transaktionen.json", tx, len(tx))
    ablage.schreibe_json("auszahlungen.json", po, len(po))
    ablage.abschliessen(quelle="eBay Sell Finances API (transaction, payout)", marktplatz=MARKTPLATZ,
                        von=_zeit(start), bis=_zeit(ende))
    return len(tx)
