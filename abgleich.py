"""Drei-Wege-Abgleich für fiktive Einkaufspositionen. Verarbeitet nur lokale CSV-Daten."""

import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path


SPALTEN = ["Fall", "Bestellt", "Geliefert", "Berechnet", "Preis Bestellung", "Preis Rechnung"]
HILFE = """Bestellung, Wareneingang und Rechnung vergleichen

  python abgleich.py                 Sechs Beispiele aus beispiel.csv
  python abgleich.py muster.csv      Eigene fiktive Fälle aus einer lokalen Datei
  python abgleich.py --csv liste.csv                 Beispiele mit Prüfschritten
  python abgleich.py --csv liste.csv muster.csv      Eigene CSV mit Prüfschritten

Bei --csv steht die neue Ausgabedatei zuerst. Vorhandene Dateien bleiben erhalten.

CSV in UTF-8, getrennt durch Semikolon. Kopfzeile wie in beispiel.csv.
Jede Zeile steht für eine einzelne Bestellposition mit einem Wareneingangsstand
und einer Rechnung. Mengen in ganzen Stück, Nettopreise je Stück in Euro
mit zwei Nachkommastellen, z. B. 12,50. Nur die Liefermenge darf null sein.

Der Vergleich berücksichtigt keine früheren Rechnungen, Steuern, Rabatte,
Retouren oder Nebenkosten. Er erstellt Prüfhinweise und erteilt keine Freigabe.
"""


def menge(text: str, feld: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9}", text):
        raise ValueError(f"{feld} muss eine ganze Stückzahl mit höchstens neun Ziffern sein.")
    if int(text) == 0 and feld != "Geliefert":
        raise ValueError(f"{feld} muss größer als null sein.")
    return int(text)


def cent(text: str, feld: str) -> int:
    if not re.fullmatch(r"[0-9]{1,9},[0-9]{2}", text):
        raise ValueError(f"{feld} braucht 1 bis 9 Eurostellen und zwei Centstellen, z. B. 12,50.")
    wert = int(text.replace(",", ""))
    if wert == 0:
        raise ValueError(f"{feld} muss größer als null sein.")
    return wert


def betrag(wert: int) -> str:
    """Eurobetrag als Dezimalzahl für die Tabellenkalkulation."""
    ganze, rest = divmod(abs(wert), 100)
    return f"{'-' if wert < 0 else ''}{ganze},{rest:02d}"


def euro(wert: int) -> str:
    return f"{'+' if wert > 0 else ''}{betrag(wert)} EUR"


@dataclass
class Pruefung:
    zeile: list[str]
    hinweise: list[str]
    schritte: list[str]
    mengeneffekt: int
    preiseffekt: int

    @property
    def differenz(self) -> int:
        return self.mengeneffekt + self.preiseffekt


def pruefen(zeile: list[str]) -> Pruefung:
    bestellt, geliefert, berechnet = (menge(zeile[i], SPALTEN[i]) for i in (1, 2, 3))
    vereinbart, fakturiert = (cent(zeile[i], SPALTEN[i]) for i in (4, 5))
    hinweise = []
    schritte = []
    if geliefert == 0:
        hinweise.append("kein Wareneingang erfasst")
        schritte.append("Wareneingang mit dem Lager klären.")
    elif geliefert != bestellt:
        hinweise.append(f"{bestellt} Stück bestellt, {geliefert} geliefert")
        if geliefert < bestellt:
            schritte.append(f"Liefertermin für die restlichen {bestellt - geliefert} Stück klären.")
        else:
            schritte.append("Vereinbarung zur Mehrlieferung prüfen.")
    if berechnet != geliefert:
        hinweise.append(f"{berechnet} Stück berechnet, {geliefert} geliefert")
        if berechnet < geliefert:
            schritte.append("Prüfen, ob eine Teilrechnung vorliegt.")
        elif geliefert:
            schritte.append("Weitere Lieferbelege oder eine Rechnungskorrektur anfordern.")
    if fakturiert != vereinbart:
        hinweise.append(f"Preis je Stück {euro(fakturiert - vereinbart)} gegenüber Bestellung")
        schritte.append("Preisänderung mit dem Einkauf abgleichen.")
    return Pruefung(
        zeile, hinweise, schritte,
        mengeneffekt=(berechnet - geliefert) * vereinbart,
        preiseffekt=berechnet * (fakturiert - vereinbart),
    )


def vergleichen(zeile: list[str]) -> tuple[list[str], int]:
    ergebnis = pruefen(zeile)
    return ergebnis.hinweise, ergebnis.differenz


def einlesen(datei: Path) -> list[Pruefung]:
    ergebnisse = []
    kennungen = set()
    with datei.open(encoding="utf-8-sig", newline="") as quelle:
        daten = csv.reader(quelle, delimiter=";", strict=True)
        if next(daten, None) != SPALTEN:
            raise ValueError("Erwartete Kopfzeile fehlt oder ist falsch.\n" + ";".join(SPALTEN))
        for zeile in daten:
            if not zeile:
                continue
            try:
                if len(zeile) != len(SPALTEN):
                    raise ValueError("Genau sechs Felder je Position erwartet.")
                fall = zeile[0]
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,23}", fall):
                    raise ValueError("Kurze Fallkennung wie F01 oder B-202 verwenden.")
                if fall.upper() in kennungen:
                    raise ValueError("Fallkennung bereits vergeben.")
                kennungen.add(fall.upper())
                ergebnisse.append(pruefen(zeile))
            except ValueError as fehler:
                raise ValueError(f"Zeile {daten.line_num} – {fehler}") from fehler
    if not ergebnisse:
        raise ValueError("Es fehlen Positionen unter der Kopfzeile.")
    return ergebnisse


def arbeitsliste(ziel: Path, ergebnisse: list[Pruefung]) -> None:
    # Erst nach der Prüfung aller Zeilen anlegen, keine vorhandene Datei ersetzen.
    with ziel.open("x", encoding="utf-8-sig", newline="") as ausgabe:
        tabelle = csv.writer(ausgabe, delimiter=";")
        tabelle.writerow(SPALTEN + [
            "Mengeneffekt EUR", "Preiseffekt EUR", "Differenz netto EUR",
            "Prüfhinweis", "Prüfschritte",
        ])
        for p in ergebnisse:
            tabelle.writerow(p.zeile + [
                betrag(p.mengeneffekt), betrag(p.preiseffekt), betrag(p.differenz),
                " · ".join(p.hinweise), " ".join(p.schritte),
            ])


def bericht(datei: Path, ziel: Path | None = None) -> str:
    ergebnisse = einlesen(datei)
    if ziel:
        arbeitsliste(ziel, ergebnisse)
    auffaellig = sum(bool(p.hinweise) for p in ergebnisse)
    anzahl = len(ergebnisse)
    einheit = "Position" if anzahl == 1 else "Positionen"
    bloecke = []
    for p in ergebnisse:
        text = " · ".join(p.hinweise) or "Mengen und Stückpreis stimmen überein"
        bloecke.append(f"{p.zeile[0]}  {text}\n     Nettodifferenz {euro(p.differenz)}")
    return "\n\n".join([
        "Nettodifferenz = berechneter Betrag minus gelieferte Menge zum Bestellpreis.",
        *bloecke,
        f"{auffaellig} von {anzahl} {einheit} mit Prüfhinweisen. Keine Zahlungsfreigabe.",
    ])


def main(argumente: list[str]) -> int:
    if argumente in (["-h"], ["--hilfe"], ["--help"]):
        print(HILFE)
        return 0
    ziel = None
    if argumente[:1] == ["--csv"]:
        if (len(argumente) < 2 or argumente[1].startswith("-")
                or Path(argumente[1]).suffix.lower() != ".csv"):
            print("Bitte mit --csv eine neue Ausgabedatei wie liste.csv angeben.", file=sys.stderr)
            return 2
        ziel = Path(argumente[1])
        argumente = argumente[2:]
    if len(argumente) > 1 or (argumente and argumente[0].startswith("-")):
        print(HILFE, file=sys.stderr)
        return 2
    datei = Path(argumente[0]) if argumente else Path(__file__).with_name("beispiel.csv")
    try:
        ausgabe = bericht(datei, ziel)
    except UnicodeDecodeError:
        print("Die CSV-Datei muss in UTF-8 gespeichert sein.", file=sys.stderr)
        return 2
    except FileExistsError:
        print("Die Ausgabedatei existiert bereits. Bitte einen anderen Namen wählen.", file=sys.stderr)
        return 2
    except OSError:
        print("Dateizugriff fehlgeschlagen. Bitte Pfad und Zugriffsrechte prüfen.", file=sys.stderr)
        return 2
    except csv.Error:
        print("CSV-Format ungültig. Bitte Feldlängen und Anführungszeichen prüfen.", file=sys.stderr)
        return 2
    except ValueError as fehler:
        print(f"Eingabefehler – {fehler}", file=sys.stderr)
        return 2
    print(ausgabe)
    if ziel:
        print(f"Arbeitsliste gespeichert unter {ziel}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
