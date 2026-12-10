"""Abgleich zweier EXTF-Buchungsstapel (JTL2Datev alt gegen wsdatev neu).

Verglichen wird je Schlüssel (Belegfeld 1, Konto, Gegenkonto, BU-Schlüssel, Soll/Haben)
die Summe der Umsätze. Buchungstexte und Namen werden bewusst NICHT ausgegeben (DSGVO):
der Bericht enthält nur Belegnummern, Konten und Beträge.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from wsdatev.extf import lese_buchungsstapel

SCHLUESSEL = (
    "Belegfeld 1",
    "Konto",
    "Gegenkonto (ohne BU-Schlüssel)",
    "BU-Schlüssel",
    "Soll/Haben-Kennzeichen",
)
UMSATZ = "Umsatz (ohne Soll/Haben-Kz)"


@dataclass
class Abweichung:
    schluessel: tuple[str, ...]
    alt: Decimal
    neu: Decimal

    @property
    def art(self) -> str:
        if self.alt == 0:
            return "nur_neu"
        if self.neu == 0:
            return "nur_alt"
        return "betrag"


def _summen(pfad: Path) -> dict[tuple[str, ...], Decimal]:
    _, _, zeilen = lese_buchungsstapel(pfad)
    summe: dict[tuple[str, ...], Decimal] = defaultdict(Decimal)
    for z in zeilen:
        key = tuple(z.get(s, "").strip().lstrip("0") if s in ("Konto", "Gegenkonto (ohne BU-Schlüssel)")
                    else z.get(s, "").strip() for s in SCHLUESSEL)
        summe[key] += Decimal(z.get(UMSATZ, "0").replace(".", "").replace(",", ".") or "0")
    return summe


def vergleiche(alt: Path, neu: Path) -> list[Abweichung]:
    a, n = _summen(alt), _summen(neu)
    diffs = [Abweichung(k, a.get(k, Decimal(0)), n.get(k, Decimal(0))) for k in sorted(a.keys() | n.keys())]
    return [d for d in diffs if d.alt != d.neu]


def schreibe_bericht(diffs: list[Abweichung], ziel: Path) -> None:
    with ziel.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["Art", *SCHLUESSEL, "Umsatz alt", "Umsatz neu", "Differenz"])
        for d in diffs:
            w.writerow([d.art, *d.schluessel, d.alt, d.neu, d.neu - d.alt])
