"""Ausführen mit python -B -m unittest -v test_abgleich."""

import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import abgleich


KOPF = "Fall;Bestellt;Geliefert;Berechnet;Preis Bestellung;Preis Rechnung\n"
MUSTER = "A1;20;20;20;12,50;12,50\n"


def aufruf(*argumente):
    ausgabe, fehler = io.StringIO(), io.StringIO()
    with redirect_stdout(ausgabe), redirect_stderr(fehler):
        code = abgleich.main(list(argumente))
    return code, ausgabe.getvalue(), fehler.getvalue()


def dateitest(inhalt):
    # Fehlerfälle beim Lesen lassen sich ohne eigene Eingabedatei prüfen.
    with patch.object(Path, "open", return_value=io.TextIOWrapper(
        io.BytesIO(inhalt), encoding="utf-8-sig", newline=""
    )):
        return aufruf("muster.csv")


class AbgleichTest(unittest.TestCase):
    def test_beispieldatei(self):
        code, ausgabe, fehler = aufruf()
        self.assertEqual((code, fehler), (0, ""))
        self.assertIn("5 von 6 Positionen mit Prüfhinweisen. Keine Zahlungsfreigabe.", ausgabe)
        bloecke = ausgabe.split("\n\n")[1:-1]
        self.assertEqual(len(bloecke), 6)
        self.assertIn("F01  Mengen und Stückpreis stimmen überein", bloecke[0])
        self.assertIn("F02  22 Stück berechnet, 20 geliefert\n     Nettodifferenz +25,00 EUR", bloecke[1])
        self.assertIn("20 Stück berechnet, 18 geliefert", bloecke[2])
        self.assertIn("Preis je Stück +0,50 EUR", bloecke[3])
        self.assertIn("Nettodifferenz +10,00 EUR", bloecke[3])
        self.assertIn("20 Stück bestellt, 12 geliefert", bloecke[4])
        self.assertIn("Nettodifferenz 0,00 EUR", bloecke[4])

    def test_gleiche_summe_verdeckt_zwei_abweichungen(self):
        hinweise, differenz = abgleich.vergleichen("F06;5;5;4;10,00;12,50".split(";"))
        self.assertEqual(differenz, 0)
        self.assertEqual(len(hinweise), 2)

    def test_kein_wareneingang(self):
        hinweise, differenz = abgleich.vergleichen("A;2;0;2;3,50;3,50".split(";"))
        self.assertIn("kein Wareneingang erfasst", hinweise)
        self.assertEqual(differenz, 700)

    def test_kleinere_rechnung_auf_den_cent(self):
        hinweise, differenz = abgleich.vergleichen("A;3;3;3;0,30;0,29".split(";"))
        self.assertIn("-0,01 EUR", hinweise[0])
        self.assertEqual(abgleich.euro(differenz), "-0,03 EUR")

    def test_ueberlieferung_trotz_passender_rechnung(self):
        hinweise, differenz = abgleich.vergleichen("A;3;4;4;1,00;1,00".split(";"))
        self.assertEqual(hinweise, ["3 Stück bestellt, 4 geliefert"])
        self.assertEqual(differenz, 0)

    def test_bom_und_windows_zeilenenden(self):
        daten = (KOPF + MUSTER).replace("\n", "\r\n").encode("utf-8-sig")
        code, ausgabe, fehler = dateitest(daten)
        self.assertEqual((code, fehler), (0, ""))
        self.assertIn("0 von 1 Position mit Prüfhinweisen", ausgabe)

    def test_ungueltige_zeile_verhindert_teilbericht(self):
        for zeile in (
            "a1;1;1;1;1,00;1,00", "B;1;1;1;1,00", "B;1;1;1;1,00;1,00;",
            "B;0;1;1;1,00;1,00", "B;1;-1;1;1,00;1,00", "B;1;1;0;1,00;1,00",
            "B;1;1;1,5;1,00;1,00", "B;1;1;1;0,00;1,00", "B;1;1;1;1.00;1,00",
            "B;1;1;1;1,00;1,001", "B;1;1;1;NaN;1,00", "B;1000000000;1;1;1,00;1,00",
            "=B;1;1;1;1,00;1,00", ";1;1;1;1,00;1,00",
        ):
            with self.subTest(zeile=zeile):
                code, ausgabe, fehler = dateitest((KOPF + MUSTER + zeile).encode())
                self.assertEqual((code, ausgabe), (2, ""))
                self.assertIn("Zeile 3", fehler)

    def test_dateifehler(self):
        for daten in (b"", b"\xff", KOPF.encode(), MUSTER.encode(), (KOPF + '"A;2').encode()):
            with self.subTest(daten=daten):
                code, ausgabe, fehler = dateitest(daten)
                self.assertEqual((code, ausgabe), (2, ""))
                self.assertTrue(fehler)
        with patch.object(Path, "open", side_effect=FileNotFoundError):
            self.assertEqual(aufruf("fehlt.csv")[:2], (2, ""))

    def test_hilfe_und_falsche_argumente(self):
        self.assertIn("UTF-8", aufruf("--hilfe")[1])
        self.assertEqual(aufruf("--unbekannt")[0], 2)
        self.assertEqual(aufruf("a.csv", "b.csv")[0], 2)


class ArbeitslisteTest(unittest.TestCase):
    def setUp(self):
        ordner = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.ziel = Path(ordner.name) / "Prüfung 1.csv"
        self.quelle = self.ziel.with_name("muster.csv")

    def export(self, *argumente):
        return aufruf("--csv", str(self.ziel), *argumente)

    def lesen(self):
        with self.ziel.open(encoding="utf-8-sig", newline="") as datei:
            return list(csv.DictReader(datei, delimiter=";", strict=True))

    def test_veroeffentlichte_arbeitsliste_entspricht_dem_export(self):
        self.assertEqual(self.export()[0], 0)
        vorlage = Path(__file__).with_name("arbeitsliste.csv")
        self.assertEqual(vorlage.read_text(encoding="utf-8"), self.ziel.read_text(encoding="utf-8"))

    def test_alle_sechs_faelle_mit_pruefschritten(self):
        code, ausgabe, fehler = self.export()
        self.assertEqual((code, fehler), (0, ""))
        self.assertIn("Keine Zahlungsfreigabe", ausgabe)
        self.assertTrue(self.ziel.read_bytes().startswith(b"\xef\xbb\xbf"))
        daten = self.lesen()
        self.assertEqual([x["Fall"] for x in daten], ["F01", "F02", "F03", "F04", "F05", "F06"])
        self.assertEqual([x["Differenz netto EUR"] for x in daten],
                         ["0,00", "25,00", "25,00", "10,00", "0,00", "0,00"])
        self.assertEqual(daten[0]["Prüfhinweis"], "")
        self.assertEqual(daten[0]["Prüfschritte"], "")
        self.assertEqual(sum(bool(x["Prüfschritte"]) for x in daten), 5)
        self.assertIn("Lieferbelege", daten[1]["Prüfschritte"])
        self.assertIn("restlichen 2 Stück", daten[2]["Prüfschritte"])
        self.assertIn("Preisänderung", daten[3]["Prüfschritte"])
        self.assertIn("restlichen 8 Stück", daten[4]["Prüfschritte"])
        fall = daten[5]
        self.assertEqual((fall["Mengeneffekt EUR"], fall["Preiseffekt EUR"]), ("-10,00", "10,00"))
        self.assertIn("Teilrechnung", fall["Prüfschritte"])
        self.assertIn("Preisänderung", fall["Prüfschritte"])

    def test_centgenaue_effekte_bei_eigenen_faellen(self):
        self.quelle.write_text(KOPF + "B1;3;0;3;0,31;0,30\nB2;3;4;4;1,20;1,20\n", encoding="utf-8")
        self.assertEqual(self.export(str(self.quelle))[0], 0)
        a, b = self.lesen()
        self.assertEqual([a[f] for f in ("Mengeneffekt EUR", "Preiseffekt EUR", "Differenz netto EUR")],
                         ["0,93", "-0,03", "0,90"])
        self.assertIn("Wareneingang", a["Prüfschritte"])
        self.assertIn("Mehrlieferung", b["Prüfschritte"])

    def test_rechenregel_auch_fuer_grosse_betraege(self):
        for geliefert in (0, 3, 999999999):
            for berechnet in (1, 4, 999999999):
                p = abgleich.pruefen(["B3", "7", str(geliefert), str(berechnet),
                                     "999999999,99", "123456789,90"])
                self.assertEqual(p.differenz, berechnet * 12345678990 - geliefert * 99999999999)
        self.assertEqual(abgleich.betrag(-1), "-0,01")

    def test_letzte_zeile_ungueltig_kein_export(self):
        for letzte in ("a1;2;2;2;1,00;1,00", "=A2;2;2;2;1,00;1,00", 'B4;"2;1'):
            with self.subTest(letzte=letzte):
                self.quelle.write_text(KOPF + MUSTER + letzte, encoding="utf-8")
                self.assertEqual(self.export(str(self.quelle))[:2], (2, ""))
                self.assertFalse(self.ziel.exists())

    def test_vorhandene_datei_und_quelle_bleiben_unveraendert(self):
        self.ziel.write_text(KOPF + MUSTER, encoding="utf-8")
        original = self.ziel.read_bytes()
        for args in ([], [str(self.ziel)]):
            code, ausgabe, fehler = self.export(*args)
            self.assertEqual((code, ausgabe), (2, ""))
            self.assertIn("existiert bereits", fehler)
            self.assertEqual(self.ziel.read_bytes(), original)

    def test_falsche_aufrufe_lassen_ordner_leer(self):
        for args in ([], [str(self.ziel.with_suffix(".txt"))],
                     [str(self.ziel), "eins.csv", "zwei.csv"], [str(self.ziel), "--csv"]):
            self.assertEqual(aufruf("--csv", *args)[0], 2)
        self.assertEqual(list(self.ziel.parent.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
