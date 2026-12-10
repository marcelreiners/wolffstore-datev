"""Kommandozeile: ``python -m wsdatev <befehl>``."""

from __future__ import annotations

import argparse
from pathlib import Path

from wsdatev.compare import schreibe_bericht, vergleiche


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="wsdatev", description="JTL-Wawi -> DATEV EXTF (Wolffstore)")
    sub = p.add_subparsers(dest="befehl", required=True)

    c = sub.add_parser("compare", help="Zwei EXTF-Buchungsstapel vergleichen (alt gegen neu)")
    c.add_argument("alt", type=Path)
    c.add_argument("neu", type=Path)
    c.add_argument("--bericht", type=Path, default=Path("abgleich.csv"))

    e = sub.add_parser("export-vk", help="Verkaufsbelege eines Monats exportieren (in Arbeit)")
    e.add_argument("--monat", required=True, help="JJJJ-MM")

    args = p.parse_args(argv)
    if args.befehl == "compare":
        diffs = vergleiche(args.alt, args.neu)
        schreibe_bericht(diffs, args.bericht)
        print(f"{len(diffs)} Abweichungen. Bericht: {args.bericht}")
        return 1 if diffs else 0
    if args.befehl == "export-vk":
        print("export-vk ist noch nicht umgesetzt (Phase 1).")
        return 2
    return 0
