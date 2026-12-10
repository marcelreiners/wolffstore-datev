"""Gemeinsame Bausteine für alle Abrufer."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol


class HttpSession(Protocol):
    """Teilmenge von ``requests.Session``; in Tests durch eine Attrappe ersetzt."""

    def get(self, url: str, **kw: Any) -> Any: ...
    def post(self, url: str, **kw: Any) -> Any: ...


class AbrufFehler(RuntimeError):
    pass


def pruefe(resp: Any, was: str) -> Any:
    """HTTP-Antwort prüfen; im Fehlerfall nur Status und gekürzte Meldung zeigen."""
    if resp.status_code >= 400:
        text = (getattr(resp, "text", "") or "")[:300]
        raise AbrufFehler(f"{was}: HTTP {resp.status_code} {text}")
    return resp


def monat_grenzen(monat: str) -> tuple[datetime, datetime]:
    """'2026-11' -> (2026-11-01T00:00Z, 2026-12-01T00:00Z)."""
    j, m = (int(x) for x in monat.split("-"))
    start = datetime(j, m, 1, tzinfo=timezone.utc)
    ende = datetime(j + (m == 12), m % 12 + 1, 1, tzinfo=timezone.utc)
    return start, ende


def zeitfenster(start: datetime, ende: datetime, max_tage: int) -> list[tuple[datetime, datetime]]:
    """Zeitraum in Fenster von höchstens ``max_tage`` zerlegen."""
    out, a = [], start
    while a < ende:
        b = min(a + timedelta(days=max_tage), ende)
        out.append((a, b))
        a = b
    return out


@dataclass
class Ablage:
    """Rohdaten-Ordner eines Abrufs mit Manifest."""

    basis: Path
    anbieter: str
    konto: str
    monat: str
    dateien: list[dict[str, Any]] = field(default_factory=list)

    @property
    def ordner(self) -> Path:
        return self.basis / "rohdaten" / self.anbieter / self.konto / self.monat

    def schreibe(self, name: str, daten: bytes, datensaetze: int | None = None) -> Path:
        self.ordner.mkdir(parents=True, exist_ok=True)
        p = self.ordner / name
        p.write_bytes(daten)
        self.dateien.append(
            {"datei": name, "bytes": len(daten), "sha256": hashlib.sha256(daten).hexdigest(),
             "datensaetze": datensaetze}
        )
        return p

    def schreibe_json(self, name: str, obj: Any, datensaetze: int | None = None) -> Path:
        return self.schreibe(name, json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8"), datensaetze)

    def abschliessen(self, **info: Any) -> Path:
        self.ordner.mkdir(parents=True, exist_ok=True)
        manifest = {
            "anbieter": self.anbieter, "konto": self.konto, "monat": self.monat,
            "abgerufen_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "dateien": self.dateien, **info,
        }
        p = self.ordner / "manifest.json"
        p.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        return p


def iso_z(d: datetime | date) -> str:
    if isinstance(d, datetime):
        return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return d.isoformat()
