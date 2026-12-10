"""Amazon: Abrechnungsberichte (Settlement Reports) über die SP-API.

Je Amazon-Konto ein Refresh-Token aus der Selbstautorisierung einer privaten
SP-API-App. Zugang in der Windows-Anmeldeinformationsverwaltung:
- ``wsdatev-amazon-app``: Benutzer = LWA-Client-ID, Passwort = Client-Secret
- ``wsdatev-amazon-<konto>``: Benutzer = Seller-ID, Passwort = Refresh-Token

Wichtig:
- Abrechnungsberichte erstellt Amazon selbst (meist alle 14 Tage); sie können
  nicht angefordert, nur gesucht und geladen werden.
- Amazon hält sie 90 Tage vor. Ältere Zeiträume nur über Seller Central.
- Ein Bericht kann über eine Monatsgrenze laufen; abgelegt wird nach dem
  Erstellungsmonat, die Zuordnung zu Buchungsperioden macht die Buchungslogik.
"""

from __future__ import annotations

import gzip
from typing import Any

from .basis import Ablage, HttpSession, iso_z, monat_grenzen, pruefe

LWA = "https://api.amazon.com/auth/o2/token"
API = "https://sellingpartnerapi-eu.amazon.com"
BERICHT = "GET_V2_SETTLEMENT_REPORT_DATA_FLAT_FILE"


def token(session: HttpSession, client_id: str, secret: str, refresh: str) -> str:
    r = pruefe(session.post(LWA, data={"grant_type": "refresh_token", "refresh_token": refresh,
                                       "client_id": client_id, "client_secret": secret},
                            timeout=60), "Amazon-LWA-Token")
    return r.json()["access_token"]


def berichte(session: HttpSession, tok: str, seit, bis) -> list[dict[str, Any]]:
    h = {"x-amz-access-token": tok}
    params: dict[str, Any] = {"reportTypes": BERICHT, "createdSince": iso_z(seit),
                              "createdUntil": iso_z(bis), "pageSize": 100}
    out: list[dict[str, Any]] = []
    while True:
        j = pruefe(session.get(f"{API}/reports/2021-06-30/reports", headers=h, params=params,
                               timeout=60), "Amazon-Berichtsliste").json()
        out.extend(r for r in j.get("reports", []) if r.get("processingStatus") == "DONE")
        if not j.get("nextToken"):
            return out
        params = {"nextToken": j["nextToken"]}


def lade_dokument(session: HttpSession, tok: str, dokument_id: str) -> bytes:
    j = pruefe(session.get(f"{API}/reports/2021-06-30/documents/{dokument_id}",
                           headers={"x-amz-access-token": tok}, timeout=60), "Amazon-Dokument").json()
    daten = pruefe(session.get(j["url"], timeout=300), "Amazon-Download").content
    if j.get("compressionAlgorithm") == "GZIP":
        daten = gzip.decompress(daten)
    return daten


def abrufen(session: HttpSession, client_id: str, secret: str, refresh: str,
            monat: str, ablage: Ablage) -> int:
    start, ende = monat_grenzen(monat)
    tok = token(session, client_id, secret, refresh)
    liste = berichte(session, tok, start, ende)
    for b in liste:
        daten = lade_dokument(session, tok, b["reportDocumentId"])
        zeilen = max(daten.count(b"\n") - 1, 0)
        ablage.schreibe(f"settlement_{b['reportId']}.tsv", daten, zeilen)
    ablage.abschliessen(quelle="Amazon SP-API Reports 2021-06-30", berichtstyp=BERICHT,
                        berichte=[{k: b.get(k) for k in ("reportId", "createdTime",
                                   "dataStartTime", "dataEndTime")} for b in liste])
    return len(liste)
