# Bestellung, Wareneingang und Rechnung abgleichen

**Würde Ihre Rechnungsprüfung diesen Fall erkennen?** Der Einkauf bestellt fünf Stück zu je 10,00 €. Alle fünf treffen ein. Die Rechnung weist vier Stück zu je 12,50 € aus. Beide Summen ergeben 50,00 €. Trotzdem sind zwei Angaben zu klären.

[Eine Position direkt im Browser prüfen](https://ai.duewiger.com/ressourcen/rechnungsabgleich/?utm_source=github&utm_medium=technical_resource&utm_campaign=rechnungsabgleich&utm_content=csv) · [Sechs Musterfälle als CSV](beispiel.csv)

Im Browser zeigt „Gleiche Summe“ das Beispiel. Wer den Abgleich für mehrere Positionen testen möchte, kann das kleine Python-Programm in diesem Verzeichnis verwenden. Es liest eine lokale CSV-Datei. Es gibt keine Netzwerkverbindung und keine Zahlungsfreigabe.

## In einer Minute ausprobieren

Python ab 3.10 genügt. Laden Sie die Dateien über **Code → Download ZIP** herunter, entpacken Sie sie zusammen und starten Sie im entpackten Ordner die beiden Befehle.

```sh
python abgleich.py
python -B -m unittest -v test_abgleich
```

Je nach Installation heißt der Befehl `python3` oder `py`. Bei der Beispieldatei liefern fünf der sechs absichtlich gewählten Fälle Prüfhinweise. Diese Auswahl sagt nichts über die Häufigkeit im Betrieb aus.

| Fall | Sachverhalt | Differenz netto | Was ist zu prüfen? |
| --- | --- | ---: | --- |
| F01 | 20 bestellt, geliefert und berechnet | 0,00 € | Kein Unterschied in diesen Feldern |
| F02 | 20 geliefert, 22 berechnet | +25,00 € | Gibt es einen weiteren Lieferbeleg? |
| F03 | 18 von 20 geliefert, 20 berechnet | +25,00 € | Ist die Restlieferung schon eingetroffen? |
| F04 | 20 Stück zu 13,00 € statt 12,50 € | +10,00 € | Wurde der Stückpreis geändert? |
| F05 | 12 von 20 geliefert und 12 berechnet | 0,00 € | Restmenge offen, Teilrechnung passt zur Lieferung |
| F06 | 5 zu 10,00 € geliefert, 4 zu 12,50 € berechnet | 0,00 € | Menge und Preis getrennt klären |

Die Differenz ergibt sich aus dem berechneten Nettobetrag abzüglich der gelieferten Menge zum vereinbarten Stückpreis. In F06 heben sich −10,00 € aus der Mengenabweichung und +10,00 € aus dem geänderten Stückpreis auf.

## Eine eigene Regel testen

Kopieren Sie `beispiel.csv` als `muster.csv`. Ersetzen Sie F03 durch einen Fall mit 18 gelieferten und nur 18 berechneten Stück. Starten Sie `python abgleich.py muster.csv`. Jetzt sollte die Differenz null sein, der Hinweis auf die ausstehende Lieferung aber bleiben.

Verwenden Sie fiktive Daten mit einer eindeutigen Kennung je Zeile, ganzen Stückzahlen und zwei Nachkommastellen beim Nettostückpreis. Trennzeichen ist das Semikolon, Zeichensatz UTF-8. Fehlende Wareneingänge lassen sich mit null gelieferten Stück erfassen. Das Programm stoppt bei fehlerhaften Eingaben und nennt die erste betroffene Zeile.

**Grenzen.** Ein Datensatz entspricht einer Bestellposition, einem Lieferstand und einer Rechnung. Frühere Teilrechnungen, Steuern, Rabatte, Retouren und Versandkosten bleiben unberücksichtigt. Keine Belege oder personenbezogenen Daten auf GitHub veröffentlichen.

## Vom Beispiel zum eigenen Ablauf

Wo liegen Bestellung und Wareneingang heute? Wie viele Belege fallen im Monat an? Wer entscheidet bei einer Abweichung? Mit diesen drei Angaben lässt sich ein erster Automatisierungsschritt abgrenzen.

[Abgleich für bestehende Systeme bei Duewiger IT anfragen](https://ai.duewiger.com/projekt/?solution=finanzen-verwaltung) · [Impressum](https://duewiger.com/impressum/)
