"""PayPal-Transaktionen (Transaction Search API) als Buchungen über das PayPal-Geldkonto.

Nachgebaut nach dem JTL2Datev-Stapel 10/2026 (siehe docs/datenabruf.md):

- eine Zeile je Transaktion, immer Konto = PayPal-Geldkonto (1867); S = Geld kommt auf
  PayPal, H = Geld geht ab. Die Gebühr ist eine eigene Zeile gegen 5902 mit derselben
  Belegnummer wie die Zahlung. Kein BU-Schlüssel.
- Belegdatum = Erstelldatum der Transaktion in deutscher Zeit; Freigaben von Einbehalten
  (T1111) am Datum der letzten Änderung. Der Monat wird nach deutscher Zeit abgegrenzt.
- Zahlungen und Erstattungen: Belegfeld 1 = JTL-Rechnungs- bzw. Gutschriftsnummer, sonst
  die PayPal-invoice_id. Debitor = beim Kunden hinterlegte Debitorennummer, sonst der
  Debitor der Zahlungsart der Rechnung, sonst der PayPal-Debitor.
- Fremdwährung (z. B. USD-Umrechnungspaare) bucht JTL2Datev nicht: wir melden sie nur.

Zuordnung PayPal-Zahlung -> JTL-Beleg in dieser Reihenfolge: Transaktions-ID, invoice_id als
externe Auftragsnummer, eindeutig gleicher Betrag mit Belegzeit höchstens 60 s neben der
Zahlung (viele Smartwash-Aufträge tragen in JTL keine Transaktions-ID).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterable
from zoneinfo import ZoneInfo

from wsdatev.extf import Buchung

BERLIN = ZoneInfo("Europe/Berlin")
ZEIT_TOLERANZ = timedelta(seconds=120)

# Spalten der JTL-Abfrage (sql/paypal_belege.sql)
BELEG_SPALTEN = ["belegnr", "art", "rechnung", "betrag", "transaktion_id", "ext_auftrag", "zeit_utc",
                 "zahlungsart", "kunden_debitor", "zahlung_datum", "re_erstellt_utc"]

# Ereigniscodes -> Art der Buchung
ZAHLUNG = "zahlung"        # Kundenzahlung (Eingang) bzw. eigene Zahlung (Ausgang -> Kreditor)
ERSTATTUNG = "erstattung"
BANK = "bank"
EINBEHALT = "einbehalt"
UMRECHNUNG = "umrechnung"


def art_von(code: str) -> str | None:
    if code in ("T1107", "T1106", "T1108"):
        return ERSTATTUNG
    if code in ("T0300", "T0400", "T0401", "T0403", "T0700"):
        return BANK
    if code in ("T1105", "T1110", "T1111", "T1501", "T1503"):
        return EINBEHALT
    if code == "T0200":
        return UMRECHNUNG
    if code.startswith("T00"):
        return ZAHLUNG
    return None


@dataclass
class Befund:
    art: str            # "fehler" | "warnung"
    text: str
    betrag: Decimal = Decimal(0)


@dataclass
class Beleg:
    belegnr: str
    art: str            # "RE" | "GS"
    betrag: Decimal
    transaktion_id: str
    ext_auftrag: str
    zeit_utc: datetime | None
    zahlungsart: str
    kunden_debitor: str
    rechnung: str = ""   # bei Gutschriften: Ursprungsrechnung
    zahlung_datum: date | None = None   # Tag der JTL-Zahlung (tZahlung.dDatum)
    re_erstellt: datetime | None = None   # Erstellzeit der Rechnung (UTC)


def _dez(s: Any) -> Decimal:
    if s is None or s == "":
        return Decimal(0)
    s = str(s).strip()
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    return Decimal(s)


def _zeit(s: str) -> datetime | None:
    """PayPal '2026-10-01T21:55:03+0000' oder JTL '2026-10-01 21:55:03' (UTC)."""
    if not s:
        return None
    s = s.strip().replace("Z", "+0000")
    for f in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%d.%m.%Y %H:%M:%S"):
        try:
            t = datetime.strptime(s, f)
            return t if t.tzinfo else t.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    raise ValueError(f"Unbekanntes Zeitformat: {s!r}")


def _debitor(s: str) -> str:
    s = (s or "").strip()
    return "" if s in ("", "0") else s


def lese_belege(zeilen: Iterable[dict[str, str]]) -> list[Beleg]:
    return [Beleg(z["belegnr"].strip(), z["art"].strip().upper(), _dez(z["betrag"]),
                  z.get("transaktion_id", "").strip(), z.get("ext_auftrag", "").strip(),
                  _zeit(z.get("zeit_utc", "")), z.get("zahlungsart", "").strip(),
                  _debitor(z.get("kunden_debitor", "")), z.get("rechnung", "").strip(),
                  _tag(z.get("zahlung_datum", "")), _zeit(z.get("re_erstellt_utc", "")))
            for z in zeilen]


def _tag(s: str) -> date | None:
    s = (s or "").strip()[:10]
    if not s:
        return None
    if "." in s:
        d, m, j = s.split(".")
        return date(int(j), int(m), int(d))
    return date.fromisoformat(s)


def belegnummer(s: str) -> str:
    """PayPal-Kennung für Belegfeld 1: DATEV erlaubt keinen Unterstrich (JTL2Datev setzt '-')."""
    return (s or "").strip().replace("_", "-")


class Zuordner:
    """Findet zu einer PayPal-Transaktion den JTL-Beleg (Rechnung oder Gutschrift)."""

    def __init__(self, belege: list[Beleg], paypal_zahlungsarten: set[str] | None = None):
        self.belege = belege
        self.paypal_zahlungsarten = paypal_zahlungsarten or set()
        self.nach_tx: dict[str, list[Beleg]] = defaultdict(list)
        self.nach_ext: dict[str, list[Beleg]] = defaultdict(list)
        for b in belege:
            if b.transaktion_id:
                self.nach_tx[b.transaktion_id].append(b)
            if b.ext_auftrag:
                self.nach_ext[b.ext_auftrag].append(b)
        self.rechnung: dict[str, Beleg] = {b.belegnr: b for b in belege if b.art == "RE"}
        self.gutschriften: dict[str, list[Beleg]] = defaultdict(list)
        for b in belege:
            if b.art == "GS" and b.rechnung:
                self.gutschriften[b.rechnung].append(b)
        self.vergeben: set[str] = set()
        self.zahlung_zu_rechnung: dict[str, Beleg] = {}   # PayPal-Transaktion -> Rechnung (dieser Lauf)

    def merke(self, tx_id: str, b: Beleg) -> None:
        self.zahlung_zu_rechnung[tx_id] = b

    def erstattung(self, ref_id: str, invoice_id: str, betrag: Decimal,
                   zeit: datetime | None) -> tuple[Beleg | None, Beleg | None, str]:
        """(Belegnummer-Träger, Rechnung, Weg): Gutschrift zur Rechnung der Ursprungszahlung,
        sonst die Rechnung selbst."""
        re = self.zahlung_zu_rechnung.get(ref_id)
        weg = "erstattung_lauf"
        if re is None:
            re, weg = self.finde("RE", [ref_id] if ref_id else [], invoice_id, betrag, None)
            weg = "erstattung_" + weg
        if re is None:
            return None, None, weg
        gs = [g for g in self.gutschriften.get(re.belegnr, []) if g.belegnr not in self.vergeben]
        # Gutschrift mit gleichem Betrag; sonst eine Gutschrift, die die Teilerstattung abdeckt
        # (Erstattung in Teilen, z. B. 38,99 + 1,00 zu einer Gutschrift über 39,99)
        gleich = [g for g in gs if abs(g.betrag) == abs(betrag)]
        if gleich:
            self.vergeben.add(gleich[0].belegnr)
            return gleich[0], re, weg + "_gs"
        teil = [g for g in self.gutschriften.get(re.belegnr, []) if abs(g.betrag) > abs(betrag)]
        if len(teil) == 1:
            return teil[0], re, weg + "_gs_teil"
        return re, re, weg + "_re"

    def finde(self, art: str, tx_ids: list[str], invoice_id: str, betrag: Decimal,
              zeit: datetime | None) -> tuple[Beleg | None, str]:
        def passend(kand: list[Beleg]) -> list[Beleg]:
            return [b for b in kand if b.art == art]

        for tid in tx_ids:
            k = passend(self.nach_tx.get(tid, []))
            if k:
                return self._nimm(k, betrag), "transaktion"
        if invoice_id:
            k = passend(self.nach_ext.get(invoice_id, []))
            if k:
                return self._nimm(k, betrag), "invoice_id"
        if zeit is not None:
            k = sorted((abs(b.zeit_utc - zeit), b.belegnr, b) for b in self.belege
                       if b.art == art and b.belegnr not in self.vergeben and b.zeit_utc is not None
                       # wie JTL2Datev: nur Rechnungen, die zur Zahlungszeit schon existierten
                       and (b.re_erstellt is None or b.re_erstellt <= zeit)
                       and abs(b.betrag) == abs(betrag) and abs(b.zeit_utc - zeit) <= ZEIT_TOLERANZ)
            # nächstliegender Beleg; mehrdeutig nur bei gleichem Abstand
            if len(k) == 1 or (k and k[0][0] != k[1][0]):
                self.vergeben.add(k[0][1])
                return k[0][2], "betrag_zeit"
            if k:
                return None, "mehrdeutig"
            # zweite Stufe: gleicher Betrag, JTL-Zahlung ohne Transaktions-ID am selben Tag
            tag = zeit.astimezone(BERLIN).date()
            k = [b for b in self.belege
                 if b.art == art and b.belegnr not in self.vergeben and not b.transaktion_id
                 and b.zahlung_datum == tag and abs(b.betrag) == abs(betrag)
                 and (not self.paypal_zahlungsarten or b.zahlungsart in self.paypal_zahlungsarten)]
            if k:
                # wie JTL2Datev: bei mehreren Kandidaten der Reihe nach (kleinste Rechnungsnummer)
                b = min(k, key=lambda x: x.belegnr)
                self.vergeben.add(b.belegnr)
                return b, "betrag_tag"
        return None, "keiner"

    def _nimm(self, kand: list[Beleg], betrag: Decimal) -> Beleg:
        gleich = [b for b in kand if abs(b.betrag) == abs(betrag)] or kand
        b = gleich[0]
        self.vergeben.add(b.belegnr)
        return b


def baue_buchungen(
    transaktionen: Iterable[dict[str, Any]],
    belege: list[Beleg],
    konten: dict[str, Any],
    debitor_je_zahlungsart: dict[str, str],
    von: date,
    bis: date,
) -> tuple[list[Buchung], list[Befund]]:
    """``konten``: Abschnitt ``paypal`` aus kontierung_jtl2datev.yaml."""
    geld = str(konten["geldkonto"])
    kont = {k: str(v) for k, v in konten.items()}
    zuordner = Zuordner(belege, {z for z, d in debitor_je_zahlungsart.items() if d == kont["debitor"]})
    buchungen: list[Buchung] = []
    befunde: list[Befund] = []
    statistik: dict[str, int] = defaultdict(int)

    def buche(betrag: Decimal, gegen: str, tag: date, beleg: str, text: str) -> None:
        if betrag == 0:
            return
        buchungen.append(Buchung(umsatz=abs(betrag), soll_haben="S" if betrag > 0 else "H",
                                 konto=geld, gegenkonto=gegen, belegdatum=tag,
                                 belegfeld1=beleg[:36], buchungstext=text))

    def _start(t: dict[str, Any]) -> str:
        return _zeit(t.get("transaction_info", t).get("transaction_initiation_date", "")).isoformat()

    for t in sorted(transaktionen, key=_start):
        ti = t.get("transaction_info", t)
        code = ti.get("transaction_event_code", "")
        betrag = _dez((ti.get("transaction_amount") or {}).get("value"))
        gebuehr = _dez((ti.get("fee_amount") or {}).get("value"))
        waehrung = (ti.get("transaction_amount") or {}).get("currency_code", "EUR")
        erstellt = _zeit(ti.get("transaction_initiation_date", ""))
        geaendert = _zeit(ti.get("transaction_updated_date", "")) or erstellt
        zeitpunkt = geaendert if code == "T1111" else erstellt
        tag = zeitpunkt.astimezone(BERLIN).date()
        if not (von <= tag <= bis):
            # Vorlauf: Zahlungen nur zuordnen, damit spätere Erstattungen ihre Rechnung finden
            if tag < von and art_von(code) == ZAHLUNG and _dez((ti.get("transaction_amount") or {}).get("value")) > 0:
                re, _ = zuordner.finde("RE", [ti.get("transaction_id", "")], (ti.get("invoice_id") or "").strip(),
                                       _dez(ti["transaction_amount"]["value"]), erstellt)
                if re is not None:
                    zuordner.merke(ti.get("transaction_id", ""), re)
            continue
        if waehrung != "EUR":
            befunde.append(Befund("warnung", f"{code} in {waehrung} nicht gebucht (wie JTL2Datev)", betrag))
            continue
        invoice_id = (ti.get("invoice_id") or "").strip()
        kennung = belegnummer(invoice_id or ti.get("custom_field") or "")
        tx_ids = [x for x in (ti.get("transaction_id"), ti.get("paypal_reference_id")) if x]
        art = art_von(code)
        if art is None:
            befunde.append(Befund("fehler", f"Unbekannter PayPal-Ereigniscode {code}", betrag))
            continue

        if art == BANK:
            buche(betrag, kont["bank"], tag, "", "PayPal Bank")
            continue
        if art == EINBEHALT:
            # Belegnummer der betroffenen Zahlung (wie JTL2Datev), sonst invoice_id
            re = zuordner.zahlung_zu_rechnung.get(ti.get("paypal_reference_id") or "")
            buche(betrag, kont["einbehalt"], tag, re.belegnr if re else kennung, "PayPal Einbehalt")
            continue
        if art == UMRECHNUNG or (art == ZAHLUNG and betrag < 0):
            buche(betrag, kont["kreditor"], tag, kennung, "PayPal Zahlung")
            buche(gebuehr, kont["gebuehren"], tag, kennung, "PayPal Gebühr")
            continue

        # Kundenzahlung (Eingang) oder Erstattung: JTL-Beleg suchen
        if art == ERSTATTUNG:
            b, re, weg = zuordner.erstattung(ti.get("paypal_reference_id") or "", invoice_id, betrag, erstellt)
        else:
            re, weg = zuordner.finde("RE", tx_ids, invoice_id, betrag, erstellt)
            b = re
            if re is not None:
                zuordner.merke(ti.get("transaction_id", ""), re)
        statistik[weg] += 1
        if b is None or re is None:
            if weg == "mehrdeutig":
                befunde.append(Befund("warnung", f"{code}: mehrere JTL-Belege mit gleichem Betrag/Zeit", betrag))
            debitor, nr = kont["debitor"], kennung
        else:
            nr = b.belegnr
            debitor = re.kunden_debitor or debitor_je_zahlungsart.get(re.zahlungsart, "")
            if not debitor:
                befunde.append(Befund("warnung", f"Zahlungsart {re.zahlungsart!r} ohne Debitor, nehme PayPal",
                                      betrag))
                debitor = kont["debitor"]
        buche(betrag, debitor, tag, nr, "PayPal")
        buche(gebuehr, kont["gebuehren"], tag, nr, "PayPal Gebühr")

    if statistik:
        befunde.append(Befund("info", "Zuordnung: " + ", ".join(f"{k} {v}" for k, v in sorted(statistik.items()))))
    buchungen.sort(key=lambda x: (x.belegdatum, x.belegfeld1))
    return buchungen, befunde
