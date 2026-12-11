"""Konfiguration und Zugangsdaten laden.

Zugangsdaten liegen nie in der Konfigurationsdatei, sondern in der Windows-
Anmeldeinformationsverwaltung (über ``keyring``) oder ersatzweise in
Umgebungsvariablen. So landen sie weder im Repository noch im Chat.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


def load_config(path: str | Path = "config/config.yaml") -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(
            f"{p} fehlt. Bitte config/config.example.yaml nach {p} kopieren und anpassen."
        )
    with p.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@dataclass(frozen=True)
class Credential:
    user: str
    password: str


def get_credential(service: str) -> Credential:
    """Benutzer/Passwort für ``service`` holen.

    Reihenfolge: Umgebungsvariablen ``<SERVICE>_USER``/``<SERVICE>_PASSWORD``
    (Großbuchstaben, ``-`` -> ``_``), sonst Windows-Anmeldeinformationsverwaltung.
    """
    env = service.upper().replace("-", "_")
    user, pwd = os.environ.get(f"{env}_USER"), os.environ.get(f"{env}_PASSWORD")
    if user and pwd:
        return Credential(user, pwd)

    import keyring  # erst hier, damit Tests ohne keyring-Backend laufen

    cred = keyring.get_credential(service, None)
    if cred is None or not cred.password:
        raise LookupError(
            f"Keine Zugangsdaten für '{service}'. In der Windows-Anmeldeinformationsverwaltung "
            f"unter diesem Namen anlegen (generische Anmeldeinformation)."
        )
    pwd = cred.password
    if pwd.startswith(TEILE_PRAEFIX):
        # lange Geheimnisse (z. B. eBay-Refresh-Token) liegen verteilt auf <service>#2, #3, ...
        n = int(pwd[len(TEILE_PRAEFIX):].split(":", 1)[0])
        teile = [pwd.split(":", 2)[2]]
        for i in range(2, n + 1):
            t = keyring.get_credential(f"{service}#{i}", None)
            if t is None:
                raise LookupError(f"Teil {i} von '{service}' fehlt; bitte neu speichern")
            teile.append(t.password)
        pwd = "".join(teile)
    return Credential(cred.username, pwd)


TEILE_PRAEFIX = "TEILE"
TEIL_LAENGE = 1000  # Windows begrenzt ein Kennwort auf 2560 Byte (UTF-16) -> 1000 Zeichen je Eintrag


def speichere_credential(service: str, user: str, geheimnis: str) -> int:
    """Geheimnis im Tresor ablegen, bei Bedarf auf mehrere Einträge verteilt. Gibt die Anzahl Einträge zurück."""
    import keyring

    for i in range(1, 21):  # alte Einträge und Teile entfernen
        name = service if i == 1 else f"{service}#{i}"
        alt = keyring.get_credential(name, None)
        if alt is None:
            if i > 1:
                break
            continue
        keyring.delete_password(name, alt.username)
    stuecke = [geheimnis[i:i + TEIL_LAENGE] for i in range(0, len(geheimnis), TEIL_LAENGE)] or [""]
    if len(stuecke) == 1:
        keyring.set_password(service, user, geheimnis)
        return 1
    keyring.set_password(service, user, f"{TEILE_PRAEFIX}{len(stuecke)}::{stuecke[0]}")
    for i, teil in enumerate(stuecke[1:], start=2):
        keyring.set_password(f"{service}#{i}", user, teil)
    return len(stuecke)
