<p align="center">
  <img src="icon.png" width="112" alt="App icon">
</p>

<h1 align="center">krodosch-rename</h1>

<p align="center"><b>Batch file renaming for Windows</b></p>

<p align="center">
  Rename many files in one go: put together jobs, see every new name right away, undo if needed.<br>
  Portable, no installation, no account.
</p>

<p align="center">
  <b><img src="docs/flags/en.png" height="14" alt=""> English</b> ·
  <a href="README.de.md"><img src="docs/flags/de.png" height="14" alt=""> Deutsch</a>
</p>

<p align="center">
  <a href="../../releases/latest"><b>⬇ Download the latest version</b></a> ·
  <a href="#installation">Installation</a> ·
  <a href="#how-to-use">How to use</a> ·
  <a href="#undo">Undo</a>
</p>

![Main window with the jobs on the left and the new names on the right](docs/screenshots/en/main-light.png)

*All screenshots show sample data.*

## Features

- **Seven kinds of jobs:** lower case, upper case, capitalize words, insert, remove, replace, counter. They run from top to bottom and can be combined freely
- **Live preview:** the new name appears next to every file while you are still editing
- **Only what you select:** select files to rename just those, or rename everything in the folder
- **Three modes:** simulate, review first, or rename right away
- **Undo** for each run
- **Presets** for job lists you use often
- **Number duplicate names** automatically: `Holiday.jpg`, `Holiday (2).jpg` … (can be switched off)
- **Subfolders and folder names** can be included
- **Regular expressions** for replacing
- **Drag & drop** from Windows Explorer and an optional “Send to” entry
- **Light and dark theme**, zoom, English and German

### Protection against mistakes

- An existing file is never overwritten.
- Swapping names (`a` → `b` and `b` → `a`) works.
- The app asks before renaming in Windows, program and other sensitive folders.

## Installation

1. Download `krodosch-rename.exe` from the [latest release](../../releases/latest).
2. Put it into a folder of its own and start it.

Tested with Windows 11 (64-bit). The exe is not digitally signed, so Windows may show a warning on the first start. You can compare the SHA-256 checksum in the release or [build the exe yourself](#build-it-yourself).

## How to use

1. Open a folder, or drag files or a folder into the window.
2. Add jobs with the buttons in the toolbar. Drag them with the mouse to change their order.
3. To rename only certain files, select them. Without a selection, all matching files are renamed.
4. Choose what should happen and press the big button at the bottom left:
   - **Simulate** only shows the result.
   - **Review** shows all changes and asks before renaming.
   - **Rename** starts right away.

### Review changes

The old name is on the left, the new one on the right, and the changed parts are highlighted. Untick single changes you do not want.

![Review window with old and new names](docs/screenshots/en/review.png)

### Adjust the view

| Collapsed toolbar (Ctrl+F1) | Dark theme |
|---|---|
| ![Collapsed toolbar](docs/screenshots/en/toolbar-collapsed.png) | ![Dark theme](docs/screenshots/en/main-dark.png) |

## Undo

Each folder in which something was renamed contains a hidden file named `_krodosch_rename_undo.txt`. **Undo** needs this file, so keep it as long as you might want to go back.

## Privacy

The app works offline and uploads nothing. It creates one settings file next to the exe (`krodosch_rename_settings.json`). It contains your settings, jobs, presets and the last folder, so do not share this file.

## Build it yourself

Requires [Python 3.12](https://www.python.org/downloads/) for Windows.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# run directly
.\.venv\Scripts\python.exe krodosch_rename.py

# run the tests
.\.venv\Scripts\python.exe -m unittest test_engine

# build the portable exe (ends up in dist\)
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

| File | Content |
|---|---|
| `krodosch_rename.py` | main window and dialogs |
| `engine.py` | planning, renaming, undo (without user interface) |
| `file_view.py` | file list |
| `result_tree.py` | list for simulation and review |
| `ui_kit.py` | colors and controls |
| `texts.py` | all texts in English and German |
| `test_engine.py` | tests |

## Software used

- [Sun Valley ttk theme](https://github.com/rdbende/Sun-Valley-ttk-theme) (MIT) for the look
- [tkinterdnd2](https://github.com/Eliav2/tkinterdnd2) for drag & drop
- [Pillow](https://python-pillow.org/) (MIT-CMU) for images and icons

## License

[GPL-3.0](LICENSE). You may use, modify and share the app freely. If you share it, the source code must remain available under the same license. The app comes without any warranty.

This is an independent private project. The range of functions was inspired by WildRename 2.15 by CyLog Software. It contains no code, graphics or texts from it and is not affiliated with CyLog Software or Microsoft. Windows is a trademark of Microsoft.
