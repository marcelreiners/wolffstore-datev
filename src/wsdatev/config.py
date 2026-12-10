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
    return Credential(cred.username, cred.password)
