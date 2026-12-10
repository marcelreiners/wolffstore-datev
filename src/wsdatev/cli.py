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

    a = sub.add_parser("abruf", help="Rohdaten eines Anbieters für einen Monat lokal abholen")
    a.add_argument("anbieter", choices=["paypal", "amazon"])
    a.add_argument("--monat", required=True, help="JJJJ-MM")
    a.add_argument("--konto", default="1", help="Amazon: Kontokennung (1-4)")
    a.add_argument("--ziel", type=Path, default=Path("exports"))

    args = p.parse_args(argv)
    if args.befehl == "abruf":
        return _abruf(args)
    if args.befehl == "compare":
        diffs = vergleiche(args.alt, args.neu)
        schreibe_bericht(diffs, args.bericht)
        print(f"{len(diffs)} Abweichungen. Bericht: {args.bericht}")
        return 1 if diffs else 0
    if args.befehl == "export-vk":
        print("export-vk ist noch nicht umgesetzt (Phase 1).")
        return 2
    return 0


def _abruf(args: argparse.Namespace) -> int:
    import requests

    from wsdatev.abruf.basis import Ablage
    from wsdatev.config import get_credential

    s = requests.Session()
    if args.anbieter == "paypal":
        from wsdatev.abruf import paypal

        c = get_credential("wsdatev-paypal")
        abl = Ablage(args.ziel, "paypal", "haupt", args.monat)
        n = paypal.abrufen(s, c.user, c.password, args.monat, abl)
        print(f"PayPal {args.monat}: {n} Transaktionen -> {abl.ordner}")
        return 0
    from wsdatev.abruf import amazon

    app = get_credential("wsdatev-amazon-app")
    konto = get_credential(f"wsdatev-amazon-{args.konto}")
    abl = Ablage(args.ziel, "amazon", f"konto{args.konto}", args.monat)
    n = amazon.abrufen(s, app.user, app.password, konto.password, args.monat, abl)
    print(f"Amazon Konto {args.konto} {args.monat}: {n} Abrechnungsberichte -> {abl.ordner}")
    return 0
