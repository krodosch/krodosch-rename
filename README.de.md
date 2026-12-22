<p align="center">
  <img src="icon.png" width="112" alt="App-Symbol">
</p>

<h1 align="center">krodosch-rename</h1>

<p align="center"><b>Batch file renaming for Windows</b></p>

<p align="center">
  Viele Dateien auf einmal umbenennen: Aufträge zusammenstellen, neue Namen sofort sehen, bei Bedarf rückgängig machen.<br>
  Ohne Installation, ohne Konto.
</p>

<p align="center">
  <a href="README.md"><img src="docs/flags/en.png" height="14" alt=""> English</a> ·
  <b><img src="docs/flags/de.png" height="14" alt=""> Deutsch</b>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Neueste Version herunterladen</b></a> ·
  <a href="#installation">Installation</a> ·
  <a href="#bedienung">Bedienung</a> ·
  <a href="#rückgängig-machen">Rückgängig machen</a>
</p>

![Hauptfenster mit den Aufträgen links und den neuen Namen rechts](docs/screenshots/de/main-light.png)

*Alle Bilder zeigen Beispieldaten.*

## Funktionen

- **Sieben Arten von Aufträgen:** Kleinbuchstaben, Großbuchstaben, Wörter groß, Einfügen, Entfernen, Ersetzen, Zähler. Sie laufen von oben nach unten und lassen sich frei kombinieren
- **Sofortige Vorschau:** Der neue Name steht schon beim Einstellen neben jeder Datei
- **Nur die Auswahl:** Markiere Dateien, um nur diese umzubenennen, oder benenne alles im Ordner um
- **Drei Modi:** simulieren, erst prüfen oder sofort umbenennen
- **Rückgängig** für jeden Durchlauf
- **Vorlagen** für häufig genutzte Auftragslisten
- **Doppelte Namen nummerieren:** `Urlaub.jpg`, `Urlaub (2).jpg` … (abschaltbar)
- **Unterordner und Ordnernamen** auf Wunsch einbeziehen
- **Reguläre Ausdrücke** beim Ersetzen
- **Drag & Drop** aus dem Windows-Explorer und auf Wunsch ein Eintrag unter „Senden an“
- **Helles und dunkles Design**, Zoom, Deutsch und Englisch

### Schutz vor Fehlern

- Eine vorhandene Datei wird nie überschrieben.
- Namen lassen sich auch tauschen (`a` → `b` und `b` → `a`).
- Vor dem Umbenennen in Windows-, Programm- und anderen heiklen Ordnern fragt die App nach.

## Installation

1. Lade `krodosch-rename.exe` aus der [neuesten Version](../../releases/latest) herunter.
2. Lege sie in einen eigenen Ordner und starte sie.

Getestet mit Windows 11 (64 Bit). Die Exe ist nicht digital signiert, deshalb kann Windows beim ersten Start warnen. Du kannst die SHA-256-Prüfsumme beim Release vergleichen oder [die Exe selbst bauen](#selbst-bauen).

## Bedienung

1. Öffne einen Ordner oder ziehe Dateien oder einen Ordner ins Fenster.
2. Füge über die Leiste Aufträge hinzu. Die Reihenfolge änderst du durch Ziehen mit der Maus.
3. Sollen nur bestimmte Dateien umbenannt werden, markiere sie. Ohne Markierung gilt alles, was passt.
4. Wähle, was passieren soll, und drücke den großen Knopf unten links:
   - **Simulieren** zeigt nur das Ergebnis.
   - **Prüfen** zeigt alle Änderungen und fragt vor dem Umbenennen.
   - **Umbenennen** legt sofort los.

### Änderungen prüfen

Links steht der bisherige Name, rechts der neue, die geänderten Stellen sind hinterlegt. Einzelne Änderungen kannst du abwählen.

![Prüfen-Fenster mit alten und neuen Namen](docs/screenshots/de/review.png)

### Ansicht anpassen

| Eingeklappte Leiste (Strg+F1) | Dunkles Design |
|---|---|
| ![Eingeklappte Leiste](docs/screenshots/de/toolbar-collapsed.png) | ![Dunkles Design](docs/screenshots/de/main-dark.png) |

## Rückgängig machen

In jedem Ordner, in dem etwas umbenannt wurde, liegt die versteckte Datei `_krodosch_rename_undo.txt`. **Rückgängig** braucht diese Datei. Behalte sie, solange du vielleicht zurück möchtest.

## Datenschutz

Die App arbeitet ohne Internet und lädt nichts hoch. Neben der Exe legt sie eine Einstellungsdatei an (`krodosch_rename_settings.json`). Darin stehen deine Einstellungen, Aufträge, Vorlagen und der letzte Ordner, gib sie also nicht weiter.

## Selbst bauen

Benötigt [Python 3.12](https://www.python.org/downloads/) für Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# direkt starten
.\.venv\Scripts\python.exe krodosch_rename.py

# Tests ausführen
.\.venv\Scripts\python.exe -m unittest test_engine

# portable Exe bauen (landet in dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| Datei | Inhalt |
|---|---|
| `krodosch_rename.py` | Hauptfenster und Dialoge |
| `engine.py` | Planung, Umbenennen, Rückgängig (ohne Oberfläche) |
| `file_view.py` | Dateiliste |
| `result_tree.py` | Liste für Simulation und Prüfung |
| `ui_kit.py` | Farben und Bedienelemente |
| `texts.py` | alle Texte auf Deutsch und Englisch |
| `test_engine.py` | Tests |

## Verwendete Software

- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) für das Aussehen
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) für Drag & Drop
- [Pillow](https://python-pillow.org/) (MIT-CMU) für Bilder und Symbole

## Lizenz

[GPL-3.0](LICENSE). Du darfst die App frei nutzen, ändern und weitergeben. Bei der Weitergabe muss der Quellcode unter derselben Lizenz verfügbar bleiben. Die App kommt ohne jede Gewährleistung.

Dies ist ein unabhängiges privates Projekt. Der Funktionsumfang orientiert sich an WildRename 2.15 von CyLog Software. Code, Grafiken oder Texte daraus sind nicht enthalten, und es besteht keine Verbindung zu CyLog Software oder Microsoft. Windows ist eine Marke von Microsoft.
