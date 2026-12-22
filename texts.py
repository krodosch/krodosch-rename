"""Alle Texte der App, ein Block je Sprache.

Neue Sprache: Block "en" kopieren, uebersetzen, in LANGUAGES eintragen und die Flagge in ui_kit.flag_image() zeichnen.
"python texts.py" meldet fehlende Schluessel. Endungen _1 / _n sind Ein- und Mehrzahl.
"""

LANGUAGES = {"de": "Deutsch", "en": "English"}

TEXTS = {
    "de": {
        "subtitle": "Dateien stapelweise umbenennen",
        "units": "B KB MB GB TB", "decimal": ",", "date": "%d.%m.%Y %H:%M", "ctrl": "Strg", "del": "Entf",
        "kind_folder": "Dateiordner", "kind_ext": "{ext}-Datei", "kind_file": "Datei",
        # Leiste
        "g_add": "Auftrag hinzufügen", "g_list": "Auftragsliste", "g_run": "Verlauf", "g_presets": "Vorlagen",
        "r_lower": "Klein-\nbuchstaben", "r_upper": "GROSS-\nbuchstaben", "r_normal": "Wörter\ngroß", "r_insert": "Ein-\nfügen",
        "r_remove": "Ent-\nfernen", "r_replace": "Er-\nsetzen", "r_counter": "Zähler",
        "r_undo": "Rück-\ngängig", "r_log": "Protokoll",
        "load": "Laden", "save": "Speichern", "clear": "Leeren",
        "go": "Umbenennen", "sim": "Simulieren", "check": "Prüfen", "check_all": "Alle prüfen …", "check_sel": "Auswahl prüfen ({n}) …", "t_mode": "WAS SOLL PASSIEREN?",
        "tip_sim": "Zeigt nur, was passieren würde. Ändert nichts.", "tip_check": "Zeigt erst alle Änderungen und fragt, ob sie passen.", "tip_go": "Benennt sofort um.",
        "go_all": "Alle umbenennen", "sim_all": "Alle simulieren", "go_sel": "Auswahl umbenennen ({n})", "sim_sel": "Auswahl simulieren ({n})", "stop": "Abbrechen", "undo": "Rückgängig",
        "k_lower": "Kleinbuchstaben", "k_upper": "Großbuchstaben", "k_normal": "Wörter groß beginnen", "k_insert": "Zeichen einfügen",
        "k_remove": "Zeichen entfernen", "k_replace": "Text ersetzen", "k_counter": "Zähler einfügen",
        # linke Spalte
        "t_mask": "WELCHE DATEIEN", "t_jobs": "AUFTRÄGE (VON OBEN NACH UNTEN)", "t_opts": "OPTIONEN", "t_test": "BEISPIELNAME TESTEN", "t_folders": "STARTORDNER",
        "jobs_empty": "Noch keine Aufträge.\nOben in der Leiste hinzufügen.",
        "o_recurse": "Unterordner einbeziehen", "o_dirs": "Ordner auch umbenennen", "o_reset": "Zähler je Ordner neu",
        "o_confirm": "Jede Änderung bestätigen", "o_undo": "Rückgängig-Datei anlegen", "o_log": "Protokoll erstellen",
        "o_number": "Doppelte Namen nummerieren: (2), (3) …", "o_sort": "Vorher sortieren:", "name_az": "Name A–Z", "name_za": "Name Z–A", "date_old": "Datum, älteste zuerst", "date_new": "Datum, neueste zuerst",
        "up": "Nach oben", "down": "Nach unten", "edit": "Bearbeiten", "delete": "Löschen",
        # Beschreibung der Auftraege
        "d_lower": "In Kleinbuchstaben umwandeln", "d_upper": "In GROSSBUCHSTABEN umwandeln", "d_normal": "Wörter Groß Beginnen",
        "d_insert": "„{text}“ einfügen {place}", "d_remove_1": "{n} Zeichen entfernen {place}", "d_remove_n": "{n} Zeichen entfernen {place}",
        "d_replace": "„{text}“ ersetzen durch „{repl}“", "d_cut": "„{text}“ entfernen",
        "d_counter_1": "Zähler, {n} Stelle, ab {start}, {place}", "d_counter_n": "Zähler, {n} Stellen, ab {start}, {place}",
        "p_start": "am Anfang", "p_end": "am Ende", "p_after_n": "nach dem {pos}. Zeichen", "p_before_s": "vor „{anchor}“", "p_after_s": "nach „{anchor}“",
        "s_name": "Dateiname", "s_full": "Name mit Endung", "s_ext": "nur Endung",
        # Auftragsdialog
        "f_scope": "Gilt für", "f_text": "Text", "f_place": "Position", "f_search": "Suchen nach", "f_repl": "Ersetzen durch", "f_count": "Anzahl Zeichen",
        "f_digits": "Stellen", "f_start": "Startwert", "f_case": "Groß-/Kleinschreibung beachten", "f_regex": "Regulärer Ausdruck", "f_help": "Hilfe zu regulären Ausdrücken",
        "l_start": "Am Anfang", "l_end": "Am Ende", "l_after_n": "Nach dem Zeichen Nr.", "l_before_s": "Vor dem Text", "l_after_s": "Nach dem Text",
        "f_example": "Beispiel", "ok": "OK", "cancel": "Abbrechen", "close": "Schließen",
        "need_search": "Bitte einen Suchtext eingeben.", "need_text": "Bitte einen Text eingeben.", "need_anchor": "Bitte den Bezugstext für die Position eingeben.",
        "bad_regex": "Regulärer Ausdruck ist ungültig: {detail}", "bad_group": "Den Teilausdruck {detail} gibt es im Suchmuster nicht.",
        "bad_file": "Das ist keine lesbare Auftragsdatei.", "bad_number": "Bitte eine ganze Zahl ab {min} eingeben.",
        # Dateiliste
        "col_name": "Name", "col_new": "Neuer Name", "col_date": "Änderungsdatum", "col_kind": "Typ", "col_size": "Größe",
        "v_large": "Große Symbole", "v_small": "Kleine Symbole", "v_list": "Liste", "v_details": "Details mit neuem Namen",
        "back": "Zurück", "parent": "Übergeordneter Ordner", "reload": "Aktualisieren", "empty": "Dieser Ordner ist leer.",
        "open": "Öffnen", "rename_one": "Umbenennen", "to_trash": "In den Papierkorb", "show_explorer": "Im Explorer anzeigen", "as_sample": "Als Beispielname verwenden",
        "trash_ask_1": "„{name}“ in den Papierkorb verschieben?", "trash_ask_n": "{n} Elemente in den Papierkorb verschieben?",
        "trash_fail": "Nicht alles konnte in den Papierkorb verschoben werden.",
        "folder_fail": "Ordner kann nicht geöffnet werden:\n{path}\n\n{why}",
        "name": "Name", "places": "Schnellzugriff", "pc": "Dieser PC",
        # Lauf
        "st_dir": "{files} Dateien, {dirs} Ordner · {match} passen · {change} werden hier umbenannt", "st_bad": " · {n} mit Problem", "st_sel": "{n} von {all} ausgewählt · {change} davon werden umbenannt",
        "st_scan": "Lese Ordner … {n} Einträge", "st_run": "Benenne um … {n} von {total}", "st_undo": "Mache rückgängig … {n} von {total}",
        "st_cancel": "Abgebrochen.", "st_done": "{files} Dateien und {dirs} Ordner umbenannt", "st_undone": "{files} Dateien und {dirs} Ordner zurückbenannt",
        "st_sim": "Simulation: {files} Dateien und {dirs} Ordner würden umbenannt", "st_err": ", {n} mit Problem", "st_nothing": "Nichts umzubenennen.",
        "no_jobs": "Es ist kein Auftrag aktiv. Füge oben in der Leiste mindestens einen hinzu.", "no_folder": "Bitte zuerst einen Startordner wählen.",
        "risky": "Dieser Ordner gehört zu Windows, zu Programmen oder ist ein ganzes Laufwerk bzw. dein ganzes Benutzerkonto:\n\n{path}\n\nUmbenennungen können hier Programme beschädigen. Trotzdem {n} Einträge umbenennen?",
        "undo_none": "In diesem Ordner und darunter gibt es nichts rückgängig zu machen.",
        "undo_ask": "Umbenennung vom {when} rückgängig machen?\n\n{n} Einträge in {dirs} Ordner(n) unter\n{path}",
        "quit_ask": "Es wird gerade noch umbenannt. Abbrechen und beenden?",
        "c_title": "Änderung bestätigen", "c_of": "{i} von {n}", "c_yes": "Umbenennen", "c_no": "Überspringen", "c_all": "Alle weiteren", "c_cancel": "Alles abbrechen",
        # Ergebnis
        "w_sim": "Ergebnis der Simulation", "w_check": "Änderungen prüfen", "ask_ok": "Passen alle Änderungen so?", "ask_bad": "Einträge mit Problem bleiben unverändert.", "do_n": "Umbenennen ({n})",
        "st_check": "{files} Dateien und {dirs} Ordner werden umbenannt", "w_run": "Ergebnis der Umbenennung", "w_old": "Bisheriger Name", "w_note": "Hinweis",
        "expand": "Alle aufklappen", "collapse": "Alle zuklappen", "lg_folders": "Ordner:", "lg_files": "Dateien:", "lg_same": "unverändert", "lg_ren": "umbenannt", "lg_err": "Problem",
        "e_empty": "Name wäre leer", "e_chars": "unzulässiges Zeichen", "e_tail": "endet mit Punkt oder Leerzeichen", "e_reserved": "von Windows reserviert", "e_long": "Name zu lang",
        "e_exists": "schon vergeben", "e_undo": "Rückgängig-Datei nicht schreibbar", "e_gone": "nicht mehr vorhanden", "e_skip": "übersprungen", "n_number": "nummeriert", "f_all": "Alles", "f_changes": "Änderungen ({n})", "f_problems": "Probleme ({n})", "e_dir": "Ordner nicht lesbar",
        # Protokoll
        "log_title": "Protokoll", "log_clear": "Protokoll leeren", "log_empty": "Noch nichts protokolliert. Dazu „Protokoll erstellen“ einschalten.",
        "log_sim": "Simulation in", "log_run": "Umbenennung in", "log_undo": "Rückgängig in",
        # Menue
        "design": "Darstellung", "as_windows": "Wie Windows", "light": "Hell", "dark": "Dunkel", "bar_hide": "Leiste einklappen", "bar_show": "Leiste ausklappen",
        "sendto_on": "In „Senden an“ aufnehmen", "sendto_off": "Aus „Senden an“ entfernen", "sendto_done": "Rechtsklick auf Datei oder Ordner im Explorer > „Weitere Optionen anzeigen“ > „Senden an“ öffnet jetzt diese App.",
        "sendto_fail": "Der Eintrag konnte nicht angelegt werden.", "help": "Kurzanleitung",
        "help_text": "1. Oben Aufträge hinzufügen. Sie laufen von oben nach unten; das Häkchen schaltet sie an und aus.\n\n"
                     "2. Links festlegen, welche Dateien gemeint sind, z. B. *.jpg oder *.jpg;*.png. Der Platzhalter gilt nur für Dateien, nicht für Ordner.\n\n"
                     "3. Startordner wählen. Die Spalte „Neuer Name“ zeigt sofort, was herauskommt.\n\n"
                     "    Nur bestimmte Dateien: rechts markieren (Strg+Klick für einzelne, Umschalt+Klick für einen Bereich). Der Rest bleibt unberührt. Ist nichts markiert, gilt es für alle. Bei markierten Ordnern zählt der Inhalt mit, wenn „Unterordner einbeziehen“ an ist.\n\n"
                     "4. Links unten den Modus wählen und auf den großen Knopf klicken. „Simulieren“ ändert nichts, „Prüfen“ zeigt erst alle Änderungen und fragt nach (einzelne kannst du dort abwählen), „Umbenennen“ legt sofort los.\n\n"
                     "5. „Rückgängig“ nimmt den letzten Lauf im gewählten Ordner und darunter zurück. Dafür liegt in jedem geänderten Ordner die versteckte Datei _krodosch_rename_undo.txt. Ohne sie geht es nicht.",
        "rx_title": "Reguläre Ausdrücke", "rx_test": "Ausprobieren", "rx_in": "Eingabe", "rx_out": "Ergebnis", "rx_nomatch": "kein Treffer",
        "rx_g1": "Zeichen", "rx_g2": "Position", "rx_g3": "Wiederholung", "rx_g4": "Gruppen",
        "rx_1": ". |beliebiges Zeichen\n\\d  \\D |Ziffer / keine Ziffer\n\\w  \\W |Buchstabe, Ziffer oder _ / nicht\n\\s  \\S |Leerraum / kein Leerraum\n[abc] |eines davon\n[a-z] |Bereich\n[^0-9] |keines davon\n\\. |der Punkt selbst\n\\x{20AC} |Zeichen mit Hexcode",
        "rx_2": "^ |Anfang\n$ |Ende\n\\b |Wortgrenze\n\\B |keine Wortgrenze",
        "rx_3": "* |beliebig oft, auch gar nicht\n+ |mindestens einmal\n? |höchstens einmal\n{3} |genau 3-mal\n{2,} |mindestens 2-mal\n{2,4} |2- bis 4-mal\n*?  +? |so wenig wie möglich",
        "rx_4": "a|b |a oder b\n(…) |Teilausdruck\n$1  $2 |Teilausdruck im Ersatztext\n$0 |ganzer Treffer\n$$ |Dollarzeichen",
        "ps_none": "Noch keine", "ps_save": "Sichern …", "ps_all": "Alle  ▾", "ps_manage": "Verwalten …", "ps_title": "Vorlagen", "ps_name": "Vorlage sichern", "ps_tip": "Aufträge dieser Vorlage laden",
        "ps_empty": "Die Auftragsliste ist leer. Füge zuerst Aufträge hinzu.", "ps_over": "Die Vorlage „{name}“ gibt es schon. Überschreiben?",
        "ps_replace": "Die aktuellen Aufträge sind nicht als Vorlage gesichert. Durch „{name}“ ersetzen?", "ps_del": "Vorlage „{name}“ löschen?", "ps_first": "Die ersten drei stehen direkt in der Leiste.",
        "xml": "Auftragslisten", "all_files": "Alle Dateien",
        "name_bad": "So darf die Datei nicht heißen: {why}.",
    },
    "en": {
        "subtitle": "Batch file renaming",
        "units": "B KB MB GB TB", "decimal": ".", "date": "%Y-%m-%d %H:%M", "ctrl": "Ctrl", "del": "Del",
        "kind_folder": "Folder", "kind_ext": "{ext} file", "kind_file": "File",
        "g_add": "Add job", "g_list": "Job list", "g_run": "History", "g_presets": "Presets",
        "r_lower": "Lower\ncase", "r_upper": "Upper\ncase", "r_normal": "Capitalize\nwords", "r_insert": "Insert",
        "r_remove": "Remove", "r_replace": "Replace", "r_counter": "Counter",
        "r_undo": "Undo", "r_log": "Log",
        "load": "Load", "save": "Save", "clear": "Clear",
        "go": "Rename", "sim": "Simulate", "check": "Review", "check_all": "Review all …", "check_sel": "Review selection ({n}) …", "t_mode": "WHAT SHOULD HAPPEN?",
        "tip_sim": "Only shows what would happen. Changes nothing.", "tip_check": "Shows all changes first and asks whether they are right.", "tip_go": "Renames right away.",
        "go_all": "Rename all", "sim_all": "Simulate all", "go_sel": "Rename selection ({n})", "sim_sel": "Simulate selection ({n})", "stop": "Cancel", "undo": "Undo",
        "k_lower": "Lower case", "k_upper": "Upper case", "k_normal": "Capitalize words", "k_insert": "Insert characters",
        "k_remove": "Remove characters", "k_replace": "Replace text", "k_counter": "Insert counter",
        "t_mask": "WHICH FILES", "t_jobs": "JOBS (TOP TO BOTTOM)", "t_opts": "OPTIONS", "t_test": "TEST A SAMPLE NAME", "t_folders": "STARTING FOLDER",
        "jobs_empty": "No jobs yet.\nAdd one from the toolbar above.",
        "o_recurse": "Include subfolders", "o_dirs": "Rename folders too", "o_reset": "Reset counter per folder",
        "o_confirm": "Confirm every change", "o_undo": "Create undo file", "o_log": "Produce log",
        "o_number": "Number duplicate names: (2), (3) …", "o_sort": "Sort first:", "name_az": "Name A–Z", "name_za": "Name Z–A", "date_old": "Date, oldest first", "date_new": "Date, newest first",
        "up": "Move up", "down": "Move down", "edit": "Edit", "delete": "Delete",
        "d_lower": "Convert to lower case", "d_upper": "Convert to UPPER CASE", "d_normal": "Capitalize Words",
        "d_insert": "Insert “{text}” {place}", "d_remove_1": "Remove {n} character {place}", "d_remove_n": "Remove {n} characters {place}",
        "d_replace": "Replace “{text}” with “{repl}”", "d_cut": "Remove “{text}”",
        "d_counter_1": "Counter, {n} digit, from {start}, {place}", "d_counter_n": "Counter, {n} digits, from {start}, {place}",
        "p_start": "at the beginning", "p_end": "at the end", "p_after_n": "after character {pos}", "p_before_s": "before “{anchor}”", "p_after_s": "after “{anchor}”",
        "s_name": "File name", "s_full": "Name with extension", "s_ext": "Extension only",
        "f_scope": "Applies to", "f_text": "Text", "f_place": "Position", "f_search": "Search for", "f_repl": "Replace with", "f_count": "Characters",
        "f_digits": "Digits", "f_start": "Start value", "f_case": "Case-sensitive", "f_regex": "Regular expression", "f_help": "Regular expression help",
        "l_start": "At the beginning", "l_end": "At the end", "l_after_n": "After character no.", "l_before_s": "Before the text", "l_after_s": "After the text",
        "f_example": "Example", "ok": "OK", "cancel": "Cancel", "close": "Close",
        "need_search": "Please enter a search text.", "need_text": "Please enter a text.", "need_anchor": "Please enter the text that marks the position.",
        "bad_regex": "Invalid regular expression: {detail}", "bad_group": "The search pattern has no sub-expression {detail}.",
        "bad_file": "This is not a readable job file.", "bad_number": "Please enter a whole number from {min}.",
        "col_name": "Name", "col_new": "New name", "col_date": "Date modified", "col_kind": "Type", "col_size": "Size",
        "v_large": "Large icons", "v_small": "Small icons", "v_list": "List", "v_details": "Details with new name",
        "back": "Back", "parent": "Parent folder", "reload": "Refresh", "empty": "This folder is empty.",
        "open": "Open", "rename_one": "Rename", "to_trash": "Move to Recycle Bin", "show_explorer": "Show in Explorer", "as_sample": "Use as sample name",
        "trash_ask_1": "Move “{name}” to the Recycle Bin?", "trash_ask_n": "Move {n} items to the Recycle Bin?",
        "trash_fail": "Not everything could be moved to the Recycle Bin.",
        "folder_fail": "Cannot open folder:\n{path}\n\n{why}",
        "name": "Name", "places": "Quick access", "pc": "This PC",
        "st_dir": "{files} files, {dirs} folders · {match} match · {change} will be renamed here", "st_bad": " · {n} with problems", "st_sel": "{n} of {all} selected · {change} of them will be renamed",
        "st_scan": "Reading folders … {n} entries", "st_run": "Renaming … {n} of {total}", "st_undo": "Undoing … {n} of {total}",
        "st_cancel": "Cancelled.", "st_done": "{files} files and {dirs} folders renamed", "st_undone": "{files} files and {dirs} folders restored",
        "st_sim": "Simulation: {files} files and {dirs} folders would be renamed", "st_err": ", {n} with problems", "st_nothing": "Nothing to rename.",
        "no_jobs": "No job is active. Add at least one from the toolbar above.", "no_folder": "Please choose a starting folder first.",
        "risky": "This folder belongs to Windows or to programs, or it is a whole drive or your whole user account:\n\n{path}\n\nRenaming here can break programs. Rename {n} entries anyway?",
        "undo_none": "There is nothing to undo in this folder or below.",
        "undo_ask": "Undo the renaming of {when}?\n\n{n} entries in {dirs} folder(s) below\n{path}",
        "quit_ask": "Renaming is still in progress. Cancel and quit?",
        "c_title": "Confirm change", "c_of": "{i} of {n}", "c_yes": "Rename", "c_no": "Skip", "c_all": "All remaining", "c_cancel": "Cancel everything",
        "w_sim": "Simulation result", "w_check": "Review changes", "ask_ok": "Are all changes right?", "ask_bad": "Entries with problems stay unchanged.", "do_n": "Rename ({n})",
        "st_check": "{files} files and {dirs} folders will be renamed", "w_run": "Renaming result", "w_old": "Previous name", "w_note": "Note",
        "expand": "Expand all", "collapse": "Collapse all", "lg_folders": "Folders:", "lg_files": "Files:", "lg_same": "unchanged", "lg_ren": "renamed", "lg_err": "problem",
        "e_empty": "name would be empty", "e_chars": "invalid character", "e_tail": "ends with a dot or space", "e_reserved": "reserved by Windows", "e_long": "name too long",
        "e_exists": "already taken", "e_undo": "cannot write undo file", "e_gone": "no longer there", "e_skip": "skipped", "n_number": "numbered", "f_all": "Everything", "f_changes": "Changes ({n})", "f_problems": "Problems ({n})", "e_dir": "folder not readable",
        "log_title": "Log", "log_clear": "Clear log", "log_empty": "Nothing logged yet. Turn on “Produce log” first.",
        "log_sim": "Simulation in", "log_run": "Renaming in", "log_undo": "Undo in",
        "design": "Appearance", "as_windows": "Same as Windows", "light": "Light", "dark": "Dark", "bar_hide": "Collapse toolbar", "bar_show": "Expand toolbar",
        "sendto_on": "Add to “Send to”", "sendto_off": "Remove from “Send to”", "sendto_done": "Right-click a file or folder in Explorer > “Show more options” > “Send to” now opens this app.",
        "sendto_fail": "The entry could not be created.", "help": "Quick guide",
        "help_text": "1. Add jobs from the toolbar. They run from top to bottom; the check mark turns them on and off.\n\n"
                     "2. On the left, choose which files are meant, e.g. *.jpg or *.jpg;*.png. The wildcard applies to files only, not to folders.\n\n"
                     "3. Choose the starting folder. The “New name” column shows the outcome right away.\n\n"
                     "    Only certain files: select them on the right (Ctrl+click for single files, Shift+click for a range). The rest stays untouched. With nothing selected, all files are meant. The contents of selected folders count too if “Include subfolders” is on.\n\n"
                     "4. Choose the mode at the bottom left and click the large button. “Simulate” changes nothing, “Review” shows all changes first and asks (you can deselect single ones there), “Rename” starts right away.\n\n"
                     "5. “Undo” reverts the last run in the chosen folder and below. It relies on the hidden file _krodosch_rename_undo.txt in every changed folder.",
        "rx_title": "Regular expressions", "rx_test": "Try it", "rx_in": "Input", "rx_out": "Result", "rx_nomatch": "no match",
        "rx_g1": "Characters", "rx_g2": "Position", "rx_g3": "Repetition", "rx_g4": "Groups",
        "rx_1": ". |any character\n\\d  \\D |digit / not a digit\n\\w  \\W |letter, digit or _ / none of these\n\\s  \\S |whitespace / not whitespace\n[abc] |one of these\n[a-z] |range\n[^0-9] |none of these\n\\. |the dot itself\n\\x{20AC} |character by hex code",
        "rx_2": "^ |start\n$ |end\n\\b |word boundary\n\\B |not a word boundary",
        "rx_3": "* |any number of times, even none\n+ |at least once\n? |at most once\n{3} |exactly 3 times\n{2,} |at least 2 times\n{2,4} |2 to 4 times\n*?  +? |as few as possible",
        "rx_4": "a|b |a or b\n(…) |sub-expression\n$1  $2 |sub-expression in the replacement\n$0 |whole match\n$$ |dollar sign",
        "ps_none": "None yet", "ps_save": "Save …", "ps_all": "All  ▾", "ps_manage": "Manage …", "ps_title": "Presets", "ps_name": "Save preset", "ps_tip": "Load the jobs of this preset",
        "ps_empty": "The job list is empty. Add jobs first.", "ps_over": "The preset “{name}” already exists. Overwrite it?",
        "ps_replace": "The current jobs are not saved as a preset. Replace them with “{name}”?", "ps_del": "Delete preset “{name}”?", "ps_first": "The first three appear directly in the toolbar.",
        "xml": "Job lists", "all_files": "All files",
        "name_bad": "The file cannot have this name: {why}.",
    },
}

if __name__ == "__main__":
    import re

    base = TEXTS["en"]
    for code, block in TEXTS.items():
        for k in sorted(base.keys() ^ block.keys()):
            print(code, "Schluessel nur in einer Sprache:", k)
        for k in base.keys() & block.keys():
            if set(re.findall(r"\{[a-z]+\}", base[k])) != set(re.findall(r"\{[a-z]+\}", block[k])):
                print(code, "Platzhalter weichen ab:", k)
