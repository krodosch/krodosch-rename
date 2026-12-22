"""krodosch-rename - Dateien stapelweise umbenennen. Oberflaeche; die eigentliche Arbeit steckt in engine.py."""
from __future__ import annotations

import contextlib
import copy
import ctypes
import datetime
import gc
import json
import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
import tkinter.font as tkfont
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

try:
    from tkinterdnd2 import COPY, DND_FILES, TkinterDnD

    BaseTk, HAVE_DND = TkinterDnD.Tk, True
except Exception:  # Drag & Drop ist optional
    BaseTk, HAVE_DND = tk.Tk, False

import sv_ttk
from PIL import Image, ImageDraw, ImageFont, ImageTk

import engine
from engine import Job, JobError, Options
from file_view import MODES, FileView, Row
from result_tree import FILTERS, ResultTree
from texts import LANGUAGES, TEXTS
from ui_kit import (DARK, FILE_KINDS, ICON_FONT, ICON_FONT_FILE, KIND_BY_EXT, LIGHT, ZOOMS, BranchTree, Dialog, PopupMenu, Segment, ToolButton, Tooltip,
                    dark_titlebar, flag_image, system_is_dark, work_area)

APP_TITLE = "krodosch-rename"
MODES_RUN = ("sim", "check", "go")  # nur zeigen | zeigen und fragen | sofort umbenennen
MASKS = ["*.*", "*.jpg;*.jpeg", "*.png", "*.mp3", "*.mp4;*.mkv", "*.pdf"]
JOB_ICONS = {"lower": "abc", "upper": "ABC", "normal": "Abc", "insert": "\uE710", "remove": "\uE738", "replace": "\uE8AB", "counter": "123"}
VIEW_ICONS = {"large": "\uECA5", "small": "\uE80A", "list": "\uEA37", "details": "\uE8FD"}


def system_language() -> str:
    with contextlib.suppress(Exception):
        import locale

        code = locale.windows_locale[ctypes.windll.kernel32.GetUserDefaultUILanguage()][:2]
        if code in LANGUAGES:
            return code
    return "en"


LANG = system_language()


def T(key: str, n: int | None = None, /, **kw) -> str:
    """Text in der eingestellten Sprache. Nur eine Zahl an zweiter Stelle waehlt Ein- oder Mehrzahl, n=... wird bloss eingesetzt."""
    if n is not None:
        kw["n"] = n
        key += "_1" if n == 1 else "_n"
    text = TEXTS[LANG].get(key) or TEXTS["en"][key]
    return text.format(**kw) if kw else text


def num(n: int) -> str:
    return f"{n:,}".replace(",", "." if T("decimal") == "," else ",")


def fmt_size(n: float) -> str:
    units = T("units").split()
    for i, unit in enumerate(units):
        if n < 1024 or i == len(units) - 1:
            return f"{n:.0f} {unit}" if i == 0 else f"{n:.1f} {unit}".replace(".", T("decimal"))
        n /= 1024
    return ""


def fmt_date(ts: float) -> str:
    try:
        return datetime.datetime.fromtimestamp(ts).strftime(T("date"))
    except (OSError, ValueError, OverflowError):
        return ""


def fmt_kind(name: str, is_dir: bool) -> str:
    if is_dir:
        return T("kind_folder")
    ext = os.path.splitext(name)[1].lstrip(".").upper()
    return T("kind_ext", ext=ext) if ext else T("kind_file")


def why(error: str) -> str:
    """Fehlerschluessel uebersetzen; Meldungen von Windows bleiben, wie sie sind."""
    return T(error) if error in TEXTS["en"] else error


def describe(j: Job) -> str:
    place = T("p_" + j.place, **({"pos": j.n} if j.place == "after_n" else {"anchor": j.anchor} if j.place.endswith("_s") else {}))
    if j.kind in ("lower", "upper", "normal"):
        s = T("d_" + j.kind)
    elif j.kind == "insert":
        s = T("d_insert", text=j.text, place=place)
    elif j.kind == "remove":
        s = T("d_remove", j.count, place=place)
    elif j.kind == "counter":
        s = T("d_counter", j.count, start=j.start, place=place)
    else:
        s = T("d_replace", text=j.text, repl=j.repl) if j.repl else T("d_cut", text=j.text)
        s += " (RegEx)" if j.regex else ""
    return s if j.scope == "name" else f"{s} · {T('s_' + j.scope)}"


def app_dir() -> str:
    return os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))


def settings_file() -> str:
    return os.path.join(app_dir(), "krodosch_rename_settings.json")


def known_folders() -> list[str]:
    """Desktop, Dokumente, Downloads, Bilder, Musik, Videos - auch wenn sie verschoben wurden."""
    import uuid

    out = []
    for g in ("B4BFCC3A-DB2C-424C-B029-7FE99A87C641", "FDD39AD0-238F-46AF-ADB4-6C85480369C7", "374DE290-123F-4565-9164-39C4925E467B",
              "33E28130-4E1E-4676-835A-98395C3BC3BB", "4BD8D571-6D19-48D3-BE97-422220080E43", "18989B1D-99B5-455B-841C-AB7C74E4DDFC"):
        p = ctypes.c_wchar_p()
        raw = ctypes.create_string_buffer(uuid.UUID(g).bytes_le, 16)
        if ctypes.windll.shell32.SHGetKnownFolderPath(raw, 0, None, ctypes.byref(p)) == 0 and p.value:
            out.append(p.value)
        ctypes.windll.ole32.CoTaskMemFree(p)
    return out


def drives() -> list[str]:
    bits = ctypes.windll.kernel32.GetLogicalDrives()
    return [f"{chr(65 + i)}:\\" for i in range(26) if bits >> i & 1]


def drive_label(root: str) -> str:
    buf = ctypes.create_unicode_buffer(261)
    ctypes.windll.kernel32.GetVolumeInformationW(root, buf, 261, None, None, None, None, 0)
    return f"{buf.value} ({root[:2]})" if buf.value else root[:2]


def is_risky(path: str) -> bool:
    p = os.path.normcase(os.path.abspath(path)).rstrip("\\")
    env = os.environ.get
    roots = [env(k) for k in ("WINDIR", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA", "LOCALAPPDATA")]
    if any(r and (p + "\\").startswith(os.path.normcase(r).rstrip("\\") + "\\") for r in roots):
        return True
    home = os.path.normcase(os.path.expanduser("~"))
    return len(p) <= 2 or p in (home, os.path.dirname(home))


def to_trash(hwnd: int, paths: list[str]) -> bool:
    from ctypes import wintypes

    class Op(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("func", wintypes.UINT), ("src", ctypes.c_void_p), ("dst", ctypes.c_void_p),
                    ("flags", ctypes.c_ushort), ("aborted", wintypes.BOOL), ("maps", ctypes.c_void_p), ("title", wintypes.LPCWSTR)]

    src = ctypes.create_unicode_buffer("\0".join(paths) + "\0")
    # Papierkorb, ohne Rueckfrage - ausser wenn Windows endgueltig loeschen muesste
    op = Op(hwnd, 3, ctypes.cast(src, ctypes.c_void_p), None, 0x40 | 0x10 | 0x4000)
    return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not op.aborted


class ConfirmDialog(Dialog):
    """result: yes | no | all | None"""

    def __init__(self, app, folder, it, i, n):
        super().__init__(app, T("c_title"))
        self.label(self.body, T("c_of", i=num(i), n=num(n)), color="muted").pack(anchor="w")
        self.label(self.body, app.elide(folder, app.px(480)), color="muted").pack(anchor="w", pady=(0, 10))
        for title, name, color in (("w_old", it.old, "fg"), ("col_new", it.new, "accent")):
            card = tk.Frame(self.body, bg=app.pal["hover"], padx=14, pady=8, width=app.px(500))
            card.pack(fill="x", pady=(0, 6))
            self.label(card, T(title), color="muted").pack(anchor="w")
            self.label(card, name, font=app.f_list_semi, color=color, wraplength=app.px(470)).pack(anchor="w")
        row = tk.Frame(self.body, bg=app.pal["bg"])
        row.pack(anchor="e", pady=(10, 0))
        ttk.Button(row, text=T("c_cancel"), command=self.destroy).pack(side="left", padx=(0, 24))
        for key in ("all", "no", "yes"):
            b = ttk.Button(row, text=T("c_" + key), style="Accent.TButton" if key == "yes" else "TButton", command=lambda k=key: self.close(k))
            b.pack(side="left", padx=(8, 0))
        self.first = b
        b.bind("<Return>", lambda _e: self.close("yes"))


class NameDialog(Dialog):
    def __init__(self, app, name, is_dir):
        super().__init__(app, T("rename_one"))
        self.is_dir = is_dir
        self.label(self.body, T("name")).pack(anchor="w")
        self.entry = ttk.Entry(self.body, width=52, font=app.f_list)
        self.entry.insert(0, name)
        self.entry.selection_range(0, len(engine.split_name(name, is_dir)[0]))
        self.entry.pack(fill="x", pady=(6, 4))
        self.hint = self.label(self.body, "", color="bad")
        self.hint.pack(anchor="w")
        app.buttons(self, self.accept)

    def accept(self):
        name = self.entry.get().strip()
        bad = engine.check_name(name, self.is_dir)
        if bad:
            self.hint.configure(text=T("name_bad", why=T(bad)))
        else:
            self.close(name)

    def ask(self):
        return self.run(self.entry)


class PresetNameDialog(Dialog):
    def __init__(self, app, title, initial=""):
        super().__init__(app, title)
        self.label(self.body, T("name")).pack(anchor="w")
        self.entry = ttk.Entry(self.body, width=40, font=app.f_list)
        self.entry.insert(0, initial)
        self.entry.selection_range(0, "end")
        self.entry.pack(fill="x", pady=(6, 0))
        app.buttons(self, self.accept)

    def accept(self):
        name = self.entry.get().strip()
        if name:
            self.close(name)
        else:
            self.bell()

    def ask(self):
        return self.run(self.entry)


class PresetsDialog(Dialog):
    """Vorlagen umbenennen, loeschen und ordnen. Aenderungen gelten sofort."""

    def __init__(self, app):
        super().__init__(app, T("ps_title"))
        self.label(self.body, T("ps_first"), color="muted").pack(anchor="w", pady=(0, 6))
        t = self.tree = ttk.Treeview(self.body, show="tree", selectmode="browse", style="Side.Treeview", height=8)
        t.column("#0", width=app.px(360))
        t.pack(fill="both", expand=True)
        t.bind("<<TreeviewSelect>>", lambda _e: self.update_buttons())
        t.bind("<Double-1>", lambda _e: self.rename())
        t.bind("<Delete>", lambda _e: self.delete())
        row = tk.Frame(self.body, bg=app.pal["bg"])
        row.pack(fill="x", pady=(6, 0))
        self.btn = {}
        for icon, key, cmd in (("\uE74A", "up", lambda: self.move(-1)), ("\uE74B", "down", lambda: self.move(1)), ("\uE8AC", "rename_one", self.rename), ("\uE74D", "delete", self.delete)):
            b = self.btn[key] = ToolButton(row, icon, "", cmd, app)
            b.pack(side="left", padx=1)
            b.paint()
            Tooltip(app, b, T(key))
        ttk.Button(row, text=T("close"), command=self.destroy).pack(side="right")
        self.fill(0)

    @property
    def items(self):
        return self.app.settings["presets"]

    def fill(self, select):
        self.tree.delete(*self.tree.get_children())
        for i, d in enumerate(self.items):
            self.tree.insert("", "end", iid=str(i), text=d["name"])
        if self.items:
            i = str(max(0, min(select, len(self.items) - 1)))
            self.tree.selection_set(i)
            self.tree.see(i)
        self.update_buttons()

    def index(self):
        sel = self.tree.selection()
        return int(sel[0]) if sel else None

    def update_buttons(self):
        i = self.index()
        for key, on in (("up", bool(i)), ("down", i is not None and i < len(self.items) - 1), ("rename_one", i is not None), ("delete", i is not None)):
            self.btn[key].set_enabled(on)

    def changed(self, select):
        self.fill(select)
        self.app.presets_changed()

    def move(self, d):
        i = self.index()
        if i is not None and 0 <= i + d < len(self.items):
            self.items[i], self.items[i + d] = self.items[i + d], self.items[i]
            self.changed(i + d)

    def rename(self):
        i = self.index()
        if i is None:
            return
        name = PresetNameDialog(self.app, T("rename_one"), self.items[i]["name"]).ask()
        self.grab_set()
        if name and all(name.casefold() != d["name"].casefold() for k, d in enumerate(self.items) if k != i):
            self.items[i]["name"] = name
            self.changed(i)
        elif name:
            self.bell()

    def delete(self):
        i = self.index()
        if i is not None and messagebox.askyesno(APP_TITLE, T("ps_del", name=self.items[i]["name"]), parent=self):
            del self.items[i]
            self.changed(i)


class JobDialog(Dialog):
    """Einen Auftrag anlegen oder aendern; result ist der fertige Auftrag."""

    def __init__(self, app, job: Job):
        super().__init__(app, T("k_" + job.kind))
        self.job, self.vars, self.line = job, {}, 0
        g = self.grid_box = tk.Frame(self.body, bg=app.pal["bg"])
        g.pack(fill="x")
        g.columnconfigure(1, weight=1)
        self.focus = None
        k = job.kind
        if k == "insert":
            self.text("text", "f_text")
        elif k == "replace":
            self.text("text", "f_search")
            self.text("repl", "f_repl")
        elif k == "remove":
            self.number("count", "f_count", 1)
        elif k == "counter":
            self.number("count", "f_digits", 1)
            self.number("start", "f_start", 0)
        if k in ("insert", "remove", "counter"):
            self.places()
        if k == "replace" or k in ("insert", "remove", "counter"):
            self.case_box = self.check("case", "f_case")
        if k == "replace":
            self.check("regex", "f_regex")
            link = self.label(g, T("f_help"), color="accent", cursor="hand2")
            link.grid(row=self.line, column=1, sticky="w", pady=(2, 6))
            link.bind("<Button-1>", lambda _e: RegexDialog(app, self, self.vars["text"].get(), self.vars["repl"].get()).run())
            self.line += 1
        self.caption("f_scope")
        v = self.vars["scope"] = tk.StringVar(self, job.scope)
        row = tk.Frame(g, bg=app.pal["bg"])
        row.grid(row=self.line, column=1, sticky="w", pady=4)
        for s in engine.SCOPES:
            ttk.Radiobutton(row, text=T("s_" + s), value=s, variable=v).pack(side="left", padx=(0, 10))
        card = tk.Frame(self.body, bg=app.pal["hover"], padx=14, pady=8)
        card.pack(fill="x", pady=(12, 0))
        self.label(card, T("f_example"), color="muted").pack(anchor="w")
        self.sample = self.label(card, "", font=app.f_list, wraplength=app.px(470))
        self.sample.pack(anchor="w")
        app.buttons(self, self.accept)
        for v in self.vars.values():
            v.trace_add("write", lambda *_a: self.update_sample())
        self.update_sample()

    def caption(self, key):
        self.label(self.grid_box, T(key)).grid(row=self.line, column=0, sticky="w", padx=(0, 16), pady=4)

    def text(self, name, key):
        self.caption(key)
        v = self.vars[name] = tk.StringVar(self, getattr(self.job, name))
        e = ttk.Entry(self.grid_box, textvariable=v, width=44, font=self.app.f_list)
        e.grid(row=self.line, column=1, sticky="ew", pady=4)
        self.focus = self.focus or e
        self.line += 1

    def number(self, name, key, low):
        self.caption(key)
        v = self.vars[name] = tk.StringVar(self, str(getattr(self.job, name)))
        e = ttk.Spinbox(self.grid_box, textvariable=v, from_=low, to=999999999, width=10, font=self.app.f_list)
        e.grid(row=self.line, column=1, sticky="w", pady=4)
        self.focus = self.focus or e
        self.line += 1

    def check(self, name, key):
        v = self.vars[name] = tk.BooleanVar(self, getattr(self.job, name))
        b = ttk.Checkbutton(self.grid_box, text=T(key), variable=v)
        b.grid(row=self.line, column=1, sticky="w", pady=2)
        self.line += 1
        return b

    def places(self):
        self.caption("f_place")
        v = self.vars["place"] = tk.StringVar(self, self.job.place)
        box = tk.Frame(self.grid_box, bg=self.app.pal["bg"])
        box.grid(row=self.line, column=1, sticky="ew", pady=4)
        box.columnconfigure(1, weight=1)
        self.line += 1
        for i, p in enumerate(engine.PLACES):
            ttk.Radiobutton(box, text=T("l_" + p), value=p, variable=v).grid(row=i, column=0, sticky="w", pady=1)
        n = self.vars["n"] = tk.StringVar(self, str(self.job.n))
        a = self.vars["anchor"] = tk.StringVar(self, self.job.anchor)
        self.n_box = ttk.Spinbox(box, textvariable=n, from_=1, to=255, width=6, font=self.app.f_list)
        self.n_box.grid(row=2, column=1, sticky="w", padx=(10, 0))
        self.a_box = ttk.Entry(box, textvariable=a, width=24, font=self.app.f_list)
        self.a_box.grid(row=3, column=1, rowspan=2, sticky="ew", padx=(10, 0))

    def read(self) -> Job:
        j = copy.copy(self.job)
        for name, v in self.vars.items():
            value = v.get()
            if name in ("n", "count", "start"):
                low = 0 if name == "start" else 1
                if name == "n" and self.vars["place"].get() != "after_n":
                    continue
                if not value.strip().isdecimal() or not low <= int(value) <= 999999999 or (name == "count" and int(value) > 255):
                    raise JobError("bad_number", str(low))
                value = int(value)
            setattr(j, name, value)
        j.compile()
        return j

    def update_sample(self):
        if "place" in self.vars:
            p = self.vars["place"].get()
            self.n_box.configure(state="normal" if p == "after_n" else "disabled")
            on = "normal" if p.endswith("_s") else "disabled"
            self.a_box.configure(state=on)
            self.case_box.configure(state=on)
        name = self.app.sample.get() or "Beispiel Datei.txt"
        try:
            text, color = f"{name}  →  {engine.compile_jobs([self.read_on()])(name)}", "fg"
        except JobError as e:
            text, color = self.app.job_error(e), "muted" if e.code.startswith("need") else "bad"
        self.sample.configure(text=text, fg=self.app.pal[color])

    def read_on(self):
        j = self.read()
        j.enabled = True
        return j

    def accept(self):
        try:
            self.close(self.read())
        except JobError:
            self.update_sample()
            self.sample.configure(fg=self.app.pal["bad"])
            self.bell()

    def ask(self):
        if self.focus:
            self.focus.selection_range(0, "end")
            self.focus.icursor("end")
        return self.run(self.focus)


class RegexDialog(Dialog):
    """Kurzuebersicht und Testfeld; auch aus dem Auftragsdialog heraus."""

    def __init__(self, app, parent=None, search="", repl=""):
        super().__init__(app, T("rx_title"))
        self.back = parent
        if parent:
            self.transient(parent)
        g = tk.Frame(self.body, bg=app.pal["bg"])
        g.pack(fill="x")
        for c, parts in enumerate((("1",), ("2", "4"), ("3",))):
            col = tk.Frame(g, bg=app.pal["bg"])
            col.grid(row=0, column=c, sticky="n", padx=(0, 26))
            for part in parts:
                self.label(col, T("rx_g" + part), font=app.f_ui_semi, color="accent").pack(anchor="w", pady=(0, 4))
                t = tk.Frame(col, bg=app.pal["bg"])
                t.pack(anchor="w", pady=(0, 12))
                for i, line in enumerate(T("rx_" + part).split("\n")):
                    sign, text = line.rsplit(" |", 1)
                    self.label(t, sign, font=app.f_mono).grid(row=i, column=0, sticky="w", padx=(0, 12))
                    self.label(t, text).grid(row=i, column=1, sticky="w")
        self.label(self.body, T("rx_test"), font=app.f_ui_semi, color="accent").pack(anchor="w", pady=(4, 4))
        f = tk.Frame(self.body, bg=app.pal["bg"])
        f.pack(fill="x")
        f.columnconfigure(1, weight=1)
        self.v = [tk.StringVar(self, x) for x in (search, repl, app.sample.get())]
        for i, key in enumerate(("f_search", "f_repl", "rx_in")):
            self.label(f, T(key)).grid(row=i, column=0, sticky="w", padx=(0, 16), pady=3)
            e = ttk.Entry(f, textvariable=self.v[i], font=app.f_mono)
            e.grid(row=i, column=1, sticky="ew", pady=3)
            self.v[i].trace_add("write", lambda *_a: self.test())
        self.label(f, T("rx_out")).grid(row=3, column=0, sticky="w", pady=3)
        self.out = self.label(f, "", font=app.f_mono)
        self.out.grid(row=3, column=1, sticky="w", pady=3)
        ttk.Button(self.body, text=T("close"), command=self.destroy).pack(anchor="e", pady=(10, 0))
        self.test()

    def test(self):
        search, repl, text = (v.get() for v in self.v)
        color = "fg"
        try:
            if not search:
                out = text
            else:
                rx, fn = engine.compile_replace(search, repl, False, True)
                out, hits = rx.subn(fn, text)
                if not hits:
                    out, color = f"{text}   ({T('rx_nomatch')})", "muted"
        except JobError as e:
            out, color = self.app.job_error(e), "bad"
        self.out.configure(text=out, fg=self.app.pal[color])

    def run(self, focus=None):
        super().run(focus)
        if self.back and self.back.winfo_exists():
            self.back.grab_set()
            self.back.focus_set()


class ToolWindow(tk.Toplevel):
    """Eigenstaendiges Fenster neben der App."""

    def __init__(self, app, title, w, h):
        super().__init__(app)
        self.withdraw()
        self.app = app
        self.title(title)
        self.configure(bg=app.pal["bg"])
        x, y = app.winfo_rootx() + app.px(60), app.winfo_rooty() + app.px(20)
        self.geometry(f"{app.px(w)}x{app.px(h)}+{x}+{y}")
        self.minsize(app.px(420), app.px(260))
        self.bind("<Escape>", lambda _e: self.destroy())

    def show(self):
        dark_titlebar(self, self.app.pal is DARK)
        self.deiconify()
        self.lift()
        self.focus_set()


class LogWindow(ToolWindow):
    def __init__(self, app):
        super().__init__(app, T("log_title"), 760, 460)
        p = app.pal
        row = tk.Frame(self, bg=p["bg"], padx=12, pady=10)
        row.pack(side="bottom", fill="x")
        ttk.Button(row, text=T("log_clear"), command=self.clear).pack(side="left")
        ttk.Button(row, text=T("close"), command=self.destroy).pack(side="right")
        sb = ttk.Scrollbar(self, orient="vertical")
        sb.pack(side="right", fill="y")
        self.text = tk.Text(self, font=app.f_mono, bg=p["bg"], fg=p["fg"], bd=0, highlightthickness=0, padx=12, pady=8, wrap="none", yscrollcommand=sb.set)
        self.text.pack(fill="both", expand=True)
        sb.configure(command=self.text.yview)
        self.fill()
        self.show()

    def fill(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", "\n".join(self.app.log) or T("log_empty"))
        self.text.configure(state="disabled")
        self.text.see("end")

    def clear(self):
        self.app.log.clear()
        self.fill()


class ResultWindow(ToolWindow):
    """Ordnerbaum mit neuen Namen. Die Liste selbst zeichnet ResultTree.

    ask = Anzahl der Umbenennungen, wenn das Fenster vorher um Zustimmung bitten soll; answer() wartet darauf.
    """

    def __init__(self, app, plans, sim: bool, summary: str, ask: int | None = None):
        super().__init__(app, T("w_check" if ask is not None else "w_sim" if sim else "w_run"), 960, 620)
        self.accepted = False
        p = app.pal
        top = tk.Frame(self, bg=p["bg"], padx=8, pady=6)
        top.pack(fill="x")
        for icon, key, cmd in (("\uE8A4", "expand", lambda: self.tree.expand()), ("\uE8C4", "collapse", lambda: self.tree.collapse())):
            b = ToolButton(top, icon, T(key), cmd, app)
            b.pack(side="left")
            b.configure(bg=p["bg"])
            b.paint()
        if ask is not None:
            self.transient(app)  # vor dem Anzeigen, sonst baut Windows das Fenster noch einmal neu auf
            row = tk.Frame(self, bg=p["bg"], padx=14, pady=12)
            row.pack(side="bottom", fill="x")
            self.all_plans = plans
            self.hint = tk.Label(row, text=self.question(ask), font=app.f_list_semi, bg=p["bg"], fg=p["fg"], justify="left")
            self.hint.pack(side="left")
            self.ok = ttk.Button(row, text=T("do_n", n=num(ask)), style="Go.Accent.TButton", command=self.accept, state="normal" if ask else "disabled")
            self.ok.pack(side="right")
            ttk.Button(row, text=T("cancel"), command=self.destroy).pack(side="right", fill="y", padx=(0, 8))
            tk.Frame(self, height=1, bg=p["line"]).pack(side="bottom", fill="x")
        foot = tk.Frame(self, bg=p["bg"], padx=14, pady=10)
        foot.pack(side="bottom", fill="x")
        self.text = tk.Label(foot, text=summary, font=app.f_list_semi, bg=p["bg"], fg=p["fg"])
        self.text.grid(row=0, column=0, columnspan=9, sticky="w", pady=(0, 6))
        self.img = {(d, s): app.glyph("\uE8D5" if d else "\uE7C3", p[c]) for d in (0, 1) for s, c in (("same", "dim"), ("rename", "ok"), ("error", "bad"))}
        for r, (key, d) in enumerate((("lg_folders", 1), ("lg_files", 0)), 1):
            tk.Label(foot, text=T(key), font=app.f_ui_semi, bg=p["bg"], fg=p["fg"]).grid(row=r, column=0, sticky="w", padx=(0, 10))
            for c, (s, k) in enumerate((("same", "lg_same"), ("rename", "lg_ren"), ("error", "lg_err"))):
                tk.Label(foot, image=self.img[d, s], text="  " + T(k), compound="left", font=app.f_ui, bg=p["bg"], fg=p["fg"]).grid(row=r, column=1 + c, sticky="w", padx=(0, 18))
        self.icons = {k: app.branch_icons("\uE8D5" if k[0] else "\uE7C3", p[c]) for k, c in ((k, {"same": "dim", "rename": "ok", "error": "bad"}[k[1]]) for k in self.img)}
        self.tree = ResultTree(app, self, plans, (T("w_old"), T("col_new"), T("w_note")), self.icons, self.note, self.toggled if ask is not None else None)
        self.tree.pack(fill="both", expand=True, padx=(8, 0))
        self.filter = Segment(app, top, [(k, "") for k in FILTERS], "all", self.tree.set_filter)
        self.filter.pack(side="right", padx=(0, 6))
        self.count()
        if ask is not None:  # zum Pruefen gleich alles aufgeklappt zeigen, aber nur, was sich aendern soll
            self.tree.expand()
            self.filter.choose("changes")
        self.show()

    @staticmethod
    def note(it, plan):
        if it.error:
            return why(it.error)
        return f"{T('e_dir')}: {plan.error}" if plan and plan.error else T("n_number") if it.numbered else ""

    def count(self):
        for key, n in self.tree.counts().items():
            self.filter.set_text(key, T("f_" + key, n=num(n)))

    def toggled(self):
        n = sum(engine.count(self.all_plans, "rename"))
        self.count()
        self.text.configure(text=self.app.summary(self.all_plans, "st_check", "rename"))
        self.ok.configure(text=T("do_n", n=num(n)), state="normal" if n else "disabled")
        self.hint.configure(text=self.question(n))

    def question(self, n):
        return "\n".join(([T("ask_ok")] if n else []) + ([T("ask_bad")] if self.app.problems(self.all_plans) else []))

    def accept(self):
        self.accepted = True
        self.destroy()

    def answer(self) -> bool | None:
        """Wartet auf die Entscheidung; None, wenn die App dabei beendet wurde."""
        self.grab_set()
        self.wait_window()
        return None if self.app.cancel.is_set() else self.accepted


class App(BaseTk):
    OPTS = ("recurse", "dirs", "reset", "confirm", "undo", "log", "number")

    def __init__(self, *start: str):
        super().__init__()
        self.withdraw()
        self.title(APP_TITLE)
        with contextlib.suppress(Exception):
            base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            self.iconphoto(True, tk.PhotoImage(file=os.path.join(base, "icon.png")))
        # Beim ersten Start ist die Simulation an: so kann nichts versehentlich umbenannt werden
        self.settings = {"theme": "auto", "zoom": 100, "ribbon": True, "view": "details", "mask": "*.*", "masks": MASKS, "sort": "name_az", "sort_on": True,
                         "recurse": False, "dirs": False, "reset": True, "confirm": False, "undo": True, "log": False, "number": True, "mode": "sim", "jobs": [], "presets": [], "folder": "", "tree_w": 250}
        with contextlib.suppress(Exception), open(settings_file(), encoding="utf-8") as f:
            saved = json.load(f)
            if saved.get("sim") is False:  # fruehere Fassung: Schalter statt drei Modi
                saved.setdefault("mode", "go")
            self.settings.update({k: v for k, v in saved.items() if k == "lang" or isinstance(v, type(self.settings.get(k)))})
        s = self.settings
        self.zoom = s["zoom"] if s["zoom"] in ZOOMS else 100
        presets, s["presets"] = s["presets"], []
        for d in presets:
            with contextlib.suppress(Exception):
                for j in d["jobs"]:
                    engine.job_from(j).compile()
                s["presets"].append({"name": str(d["name"]), "jobs": d["jobs"]})
        self.jobs: list[Job] = []
        for d in s["jobs"]:
            with contextlib.suppress(Exception):
                j = engine.job_from(d)
                j.compile()
                self.jobs.append(j)
        global LANG
        if s.get("lang") in LANGUAGES:
            LANG = s["lang"]

        self._fonts: list = []

        def font(size, family="Segoe UI", **kw):
            f = tkfont.Font(family=family, size=size, **kw)
            self._fonts.append((f, size))
            return f

        self.f_ui, self.f_crumb, self.f_list = font(9), font(10), font(10)
        self.f_list_semi, self.f_ui_semi = font(10, "Segoe UI Semibold"), font(9, "Segoe UI Semibold")
        self.f_title, self.f_big = font(7, weight="bold"), font(11, weight="bold")
        self.f_icon, self.f_ui_icon, self.f_bigbtn = font(11, ICON_FONT), font(9, ICON_FONT), font(17, ICON_FONT)
        self.f_case, self.f_case_small = font(13, "Segoe UI Semibold"), font(9, "Segoe UI Semibold")
        self.f_mono = font(10, "Consolas")

        self.pal = LIGHT
        self._titlebar_dark: bool | None = None
        self._char_w: dict[str, int] = {}
        self._result = ""  # Ergebnis des letzten Laufs, bleibt bis zur naechsten Aenderung in der Statuszeile
        self.popup: PopupMenu | None = None
        # Eine Spur fuer schnelle Abfragen, eine fuer den Lauf: ein langsames Netzlaufwerk haelt nichts anderes auf
        self.ui: queue.Queue = queue.Queue()
        self.pool = ThreadPoolExecutor(4)
        self.cancel = threading.Event()
        self.running = ""  # "" | scan | run
        self.folder = ""
        self.history: list[str] = []
        self.rows: list[Row] = []
        self.dir_stamp = None
        self._gen = self._pgen = 0
        self._preview_job = None
        self._save_job = None
        self._dnd_ready = False
        self.log: list[str] = []
        self.counts = None

        self._resize_fonts()
        self.vars()
        self.rebuild_images()
        self._build()
        self.apply_theme()
        self._apply_zoom_layout()
        l, t, r, b = work_area(self.winfo_pointerx(), self.winfo_pointery())
        w, h = min(max(self.px(1240), self.minsize()[0]), r - l), min(self.px(790), b - t - self.px(40))
        self.geometry(f"{w}x{h}+{l + (r - l - w) // 2}+{t + max(0, (b - t - h - self.px(36)) // 2)}")
        self.deiconify()
        for seq in ("<Control-plus>", "<Control-equal>", "<Control-KP_Add>"):
            self.bind_all(seq, lambda _e: self.step_zoom(1))
        for seq in ("<Control-minus>", "<Control-KP_Subtract>"):
            self.bind_all(seq, lambda _e: self.step_zoom(-1))
        self.bind_all("<Control-0>", lambda _e: self.step_zoom(0))
        self.bind_all("<Control-MouseWheel>", lambda e: self.step_zoom(1 if e.delta > 0 else -1))
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._pump()
        self._collect()
        self.open_start(*(start or [None]))

    def vars(self):
        """Einstellungen, die an Bedienelementen haengen."""
        s = self.settings
        self.v = {k: tk.BooleanVar(self, s[k]) for k in (*self.OPTS, "sort_on")}
        self.mode = tk.StringVar(self, s["mode"] if s["mode"] in MODES_RUN else "sim")
        self.sort_key = s["sort"] if s["sort"] in engine.SORTS else "name_az"
        self.mask = tk.StringVar(self, s["mask"])
        self.sample = tk.StringVar(self, "Beispiel Datei.TXT" if LANG == "de" else "Sample File.TXT")
        for v in (*self.v.values(), self.mask, self.mode):
            v.trace_add("write", lambda *_a: self.changed())
        self.sample.trace_add("write", lambda *_a: self.update_sample())

    # --- Hintergrund --------------------------------------------------------------
    def _pump(self):
        self.after(25, self._pump)
        for _ in range(200):
            try:
                fn = self.ui.get_nowait()
            except queue.Empty:
                return
            fn()

    def _collect(self):
        """Tk-Objekte duerfen nur im UI-Thread freigegeben werden, deshalb hier statt automatisch aufraeumen."""
        gc.disable()
        gc.collect(1)
        self.after(10000, self._collect)

    def work(self, fn, ok, err=None):
        def task():
            try:
                r = fn()
            except BaseException as e:  # noqa: BLE001
                if err:
                    self.ui.put(lambda e=e: err(e))
            else:
                self.ui.put(lambda: ok(r))
        self.pool.submit(task)

    def save_soon(self):
        if self._save_job:
            self.after_cancel(self._save_job)
        self._save_job = self.after(600, self.save_settings)

    def save_settings(self):
        self._save_job = None
        s = self.settings
        s.update({k: v.get() for k, v in self.v.items()}, mask=self.mask.get(), mode=self.mode.get(), sort=self.sort_key, zoom=self.zoom, folder=self.folder, jobs=[vars(j) for j in self.jobs])
        with contextlib.suppress(OSError):
            tmp = settings_file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(s, f, ensure_ascii=False, indent=1)
            os.replace(tmp, settings_file())

    # --- Groesse und Farben ---------------------------------------------------------
    def px(self, n: int) -> int:
        return round(n * self.zoom / 100 * self.winfo_fpixels("1i") / 96)

    def _resize_fonts(self):
        for f, base in self._fonts:
            f.configure(size=max(6, round(base * self.zoom / 100)))
        self._char_w.clear()

    def _style(self):
        style, p = ttk.Style(), self.pal
        row = self.f_list.metrics("linespace") + 10
        style.configure("Treeview.Heading", font=self.f_ui)
        for name in ("Side", "Folders"):  # ohne den Pfeil des Designs, siehe BranchTree
            style.layout(f"{name}.Treeview.Item", [("Treeitem.padding", {"sticky": "nswe", "children": [
                ("Treeitem.image", {"side": "left", "sticky": ""}), ("Treeitem.text", {"side": "left", "sticky": ""})]})])
        style.configure("Side.Treeview", font=self.f_list, rowheight=row)
        style.configure("Folders.Treeview", font=self.f_list, rowheight=row, indent=self.px(12))
        for name in ("Folders.Treeview", "Side.Treeview"):
            style.map(name, background=[("selected", p["sel"])], foreground=[("selected", p["fg"])])
        for b in ("TButton", "Accent.TButton", "TCheckbutton", "TRadiobutton"):
            style.configure(b, font=self.f_ui)
        style.configure("Go.Accent.TButton", font=self.f_big, padding=self.px(7))
        self.option_add("*TCombobox*Listbox.font", self.f_ui)

    def _apply_zoom_layout(self):
        self._style()
        self.rebuild_images()
        self.fill_jobs()
        self.fill_presets()
        self.fill_places()
        self.jobs_tree.column("#0", width=self.px(330))
        self.tree_frame.configure(width=self.px(self.settings["tree_w"]))
        self.zoom_lbl.configure(text=f"{self.zoom} %")
        self.b_zout.set_enabled(self.zoom > ZOOMS[0])
        self.b_zin.set_enabled(self.zoom < ZOOMS[-1])
        self.show_ribbon()
        self.fit_width()
        self.view.refresh()

    def step_zoom(self, d: int):
        new = 100 if d == 0 else ZOOMS[max(0, min(len(ZOOMS) - 1, ZOOMS.index(self.zoom) + d))]
        if new != self.zoom:
            self.zoom = new
            self._resize_fonts()
            self._apply_zoom_layout()
            self.save_soon()

    def apply_theme(self):
        mode = self.settings["theme"]
        dark = system_is_dark() if mode == "auto" else mode == "dark"
        sv_ttk.set_theme("dark" if dark else "light")
        p = self.pal = DARK if dark else LIGHT
        self._style()
        self.configure(bg=p["bg"])
        for w in self._frames:
            w.configure(bg=p["bg"])
        for w in self._lines:
            w.configure(bg=p["line"])
        for lbl, color in self._labels:
            lbl.configure(bg=p["bg"], fg=p[color])
        for b in (*self._toolbuttons, *self._preset_btns):
            b.paint()
        self.jobs_tree.tag_configure("off", foreground=p["dim"])
        self.folders.tag_configure("title", font=self.f_ui_semi, foreground=p["muted"])
        self.rebuild_images()
        self.fill_jobs()
        self.fill_places()
        self.show_crumbs()
        self.update_sample()
        self.mark_view()
        self.view.refresh()
        if dark != self._titlebar_dark:
            first = self._titlebar_dark is None
            self._titlebar_dark = dark
            dark_titlebar(self, dark)
            if not first:
                self.withdraw()  # Titelleiste neu zeichnen lassen
                self.deiconify()

    def set_theme(self, mode):
        self.settings["theme"] = mode
        self.apply_theme()
        self.save_soon()

    def set_language(self, code):
        global LANG
        if code == LANG:
            return
        LANG = self.settings["lang"] = code
        keep = [r.name for r in self.view.selected()]
        for w in self.winfo_children():
            w.destroy()
        self._build()
        self.apply_theme()
        self._apply_zoom_layout()
        self.view.set_rows(self.rows, keep)
        self.update_state()
        self.preview()
        self.save_soon()

    def glyph(self, char, color, size=None):
        return ImageTk.PhotoImage(self.draw_glyph(char, color, size))

    def branch_icons(self, char, color):
        """Symbol mit Platz fuer den Pfeil davor: (ohne Unterpunkte, zu, offen)."""
        icon, w, out = self.draw_glyph(char, color), self.px(18), []
        for arrow in ("", "\uE76C", "\uE70D"):
            im = Image.new("RGBA", (w + icon.width, icon.height))
            im.paste(icon, (w, 0))
            if arrow:
                a = self.draw_glyph(arrow, self.pal["muted"], self.px(11))
                im.paste(a, (self.px(2), (im.height - a.height) // 2))
            out.append(ImageTk.PhotoImage(im))
        return tuple(out)

    def draw_glyph(self, char, color, size=None) -> Image.Image:
        size = size or max(14, self.f_list.metrics("linespace") - 2)
        im = Image.new("RGBA", (size + 4, size))
        d = ImageDraw.Draw(im)
        try:
            d.text((size / 2, size / 2), char, font=ImageFont.truetype(ICON_FONT_FILE, round(size * 0.9)), fill=color, anchor="mm")
        except OSError:
            d.rounded_rectangle([2, 2, size - 3, size - 3], 3, fill=color)
        return im

    def rebuild_images(self):
        kinds = {**{k: v[:2] for k, v in FILE_KINDS.items()}, "drive": ("\uEDA2", self.pal["accent"])}
        self.kind_img = {k: self.glyph(g, c) for k, (g, c) in kinds.items()}
        self.tree_img = {k: self.branch_icons(*kinds[k]) for k in ("folder", "drive")}
        self.kind_big = {k: self.glyph(g, c, self.px(44)) for k, (g, c) in kinds.items()}
        self.flag_img = {c: ImageTk.PhotoImage(flag_image(c, self.px(17))) for c in LANGUAGES}
        if hasattr(self, "b_lang") and self.b_lang.winfo_exists():
            self.b_lang.icon.configure(image=self.flag_img[LANG])
        s, n = 4, self.px(16)
        self.check_img = {}
        for on in (True, False):
            im = Image.new("RGBA", ((n + self.px(8)) * s, n * s))
            d = ImageDraw.Draw(im)
            d.rounded_rectangle([s, s, (n - 1) * s, (n - 1) * s], 3 * s, fill=self.pal["accent"] if on else None, outline=self.pal["accent" if on else "muted"], width=s)
            if on:
                d.line([(n * s * x, n * s * y) for x, y in ((0.24, 0.52), (0.43, 0.70), (0.77, 0.32))], fill=self.pal["bg"], width=max(5, n * s // 9), joint="curve")
            self.check_img[on] = ImageTk.PhotoImage(im.resize((im.width // s, n), Image.LANCZOS))

    def elide(self, text: str, width: int) -> str:
        """In der Mitte kuerzen, damit Nummer und Endung sichtbar bleiben."""
        cw = self._char_w

        def w(c):
            if c not in cw:
                cw[c] = self.f_list.measure(c)
            return cw[c]

        if sum(map(w, text)) <= width:
            return text
        room, tail, used, head = width - w("…"), len(text), 0, 0
        while tail > 0 and used + w(text[tail - 1]) <= room * 0.4:
            tail -= 1
            used += w(text[tail])
        while head < tail and used + w(text[head]) <= room:
            used += w(text[head])
            head += 1
        return text[:head] + "…" + text[tail:]

    # --- Aufbau ------------------------------------------------------------------------
    def buttons(self, dlg, accept):
        row = tk.Frame(dlg.body, bg=self.pal["bg"])
        row.pack(anchor="e", pady=(14, 0))
        ttk.Button(row, text=T("cancel"), command=dlg.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(row, text=T("ok"), style="Accent.TButton", command=accept).pack(side="left")
        dlg.bind("<Return>", lambda _e: accept())

    def _build(self):
        self._frames, self._lines, self._labels, self._toolbuttons = [], [], [], []
        self.title(f"{APP_TITLE} – {T('subtitle')}")

        def frame(parent, **kw):
            f = tk.Frame(parent, **kw)
            self._frames.append(f)
            return f

        def line(parent, vertical=False):
            f = tk.Frame(parent, width=1 if vertical else 0, height=0 if vertical else 1)
            self._lines.append(f)
            return f

        def label(parent, text="", color="fg", font=None, **kw):
            lbl = tk.Label(parent, text=text, font=font or self.f_ui, **kw)
            self._labels.append((lbl, color))
            return lbl

        def tool(parent, icon, text, cmd, kind="bar", tip="", icon_font=None):
            b = ToolButton(parent, icon, text, cmd, self, kind, icon_font)
            self._toolbuttons.append(b)
            if tip:
                Tooltip(self, b, tip)
            return b

        # Leiste
        bar = self._bar = frame(self, padx=6, pady=4)
        bar.pack(fill="x")
        corner = frame(bar)
        corner.pack(side="right", anchor="n")
        self.b_set = tool(corner, "\uE713", "", self.open_settings)
        self.b_fold = tool(corner, "\uE70E", "", self.toggle_ribbon)
        self.b_lang = tool(corner, "", "", self.open_languages)
        self.b_lang.icon.configure(image=self.flag_img[LANG])
        self.b_set.grid(row=0, column=2, padx=1)
        self.b_fold.grid(row=0, column=1, padx=1)

        slim = self.slim = frame(bar)
        for k in engine.KINDS:
            tool(slim, JOB_ICONS[k], "", lambda k=k: self.add_job(k), tip=T("k_" + k),
                 icon_font=self.f_case_small if JOB_ICONS[k].isascii() else None).pack(side="left", fill="y", padx=1)
        line(slim, True).pack(side="left", fill="y", padx=8, pady=6)
        for icon, key, cmd in (("\uE8E5", "load", self.load_jobs), ("\uE74E", "save", self.save_jobs), ("\uE894", "clear", self.clear_jobs)):
            tool(slim, icon, "", cmd, tip=T(key)).pack(side="left", padx=1)
        line(slim, True).pack(side="left", fill="y", padx=8, pady=6)
        self.s_undo = tool(slim, "\uE7A7", T("undo"), self.undo)
        self.s_undo.pack(side="left", padx=1)
        tool(slim, "\uE9F9", T("r_log"), self.show_log).pack(side="left", padx=1)
        self.s_presets = tool(slim, "\uE734", T("g_presets") + "  ▾", lambda: self.open_presets(self.s_presets))
        self.s_presets.pack(side="left", padx=1)

        rib = self.ribbon = frame(bar)

        def group(title, last=False):
            g = frame(rib)
            g.pack(side="left", fill="y")
            label(g, title, color="muted").pack(side="bottom", pady=(2, 0))
            inner = frame(g)
            inner.pack(side="top", fill="both", expand=True)
            if not last:
                line(rib, True).pack(side="left", fill="y", padx=6, pady=4)
            return inner

        def big(g, icon, text, cmd, icon_font=None):
            b = tool(g, icon, text, cmd, "big", icon_font=icon_font)
            b.pack(side="left", fill="y", padx=1)
            return b

        g = group(T("g_add"))
        for k in engine.KINDS:
            big(g, JOB_ICONS[k], T("r_" + k), lambda k=k: self.add_job(k), self.f_case if JOB_ICONS[k].isascii() else None)
        g = group(T("g_list"))
        for icon, key, cmd in (("\uE8E5", "load", self.load_jobs), ("\uE74E", "save", self.save_jobs), ("\uE894", "clear", self.clear_jobs)):
            tool(g, icon, T(key), cmd, "small").pack(side="top", fill="x")
        g = group(T("g_run"))
        self.r_undo = big(g, "\uE7A7", T("r_undo"), self.undo)
        big(g, "\uE9F9", T("r_log"), self.show_log)
        g = group(T("g_presets"), last=True)
        self.preset_box = frame(g)
        self.preset_box.pack(side="left", fill="y")
        more = frame(g)
        more.pack(side="left", fill="y")
        tool(more, "\uE710", T("ps_save"), self.save_preset, "small").pack(side="top", fill="x")
        self.b_presets = tool(more, "\uE734", T("ps_all"), lambda: self.open_presets(self.b_presets), "small")
        self.b_presets.pack(side="top", fill="x")
        self._preset_btns: list = []
        self.fill_presets()
        line(self).pack(fill="x")

        # Adressleiste
        addr = frame(self, padx=8, pady=4)
        addr.pack(fill="x")
        self.b_back = tool(addr, "\uE72B", "", self.go_back, tip=T("back"))
        self.b_up = tool(addr, "\uE74A", "", self.go_up, tip=T("parent"))
        self.b_re = tool(addr, "\uE72C", "", self.reload, tip=T("reload"))
        for b in (self.b_back, self.b_up, self.b_re):
            b.pack(side="left")
        self.view_btn = {}
        for m in reversed(MODES):
            b = self.view_btn[m] = tool(addr, VIEW_ICONS[m], "", lambda m=m: self.set_view(m), tip=T("v_" + m))
            b.pack(side="right", padx=1)
        self.crumbs = frame(addr)
        self.crumbs.pack(side="left", fill="both", expand=True, padx=(8, 8))
        self.crumbs.bind("<Button-1>", self.edit_path)
        line(self).pack(fill="x")

        # Statusleiste
        st = frame(self, padx=12, pady=4)
        st.pack(side="bottom", fill="x")
        line(self).pack(side="bottom", fill="x")
        self.b_zin = tool(st, "\uE8A3", "", lambda: self.step_zoom(1))
        self.b_zin.pack(side="right")
        self.zoom_lbl = label(st, "100 %", width=6)
        self.zoom_lbl.pack(side="right")
        self.b_zout = tool(st, "\uE71F", "", lambda: self.step_zoom(-1))
        self.b_zout.pack(side="right")
        self.pbar = ttk.Progressbar(st, maximum=1000, length=self.px(180))
        self.status = label(st, anchor="w")
        self.status.pack(side="left")

        main = frame(self)
        main.pack(fill="both", expand=True)

        # Links: Auftraege und Optionen
        side = frame(main, padx=14, pady=8)
        side.pack(side="left", fill="y")

        def title(parent, key, **kw):
            label(parent, T(key), color="muted", font=self.f_title, anchor="w").pack(fill="x", **kw)

        self.go_btn = ttk.Button(side, style="Go.Accent.TButton", command=self.go)
        self.go_btn.pack(side="bottom", fill="x", pady=(9, 2))
        self.mode_box = Segment(self, side, [(m, T(m)) for m in MODES_RUN], self.mode.get(), self.mode.set, stretch=True)
        self.mode_box.pack(side="bottom", fill="x")
        self._toolbuttons.append(self.mode_box)
        for m, b in self.mode_box.parts.items():
            Tooltip(self, b, T("tip_" + m))
        label(side, T("t_mode"), color="muted", font=self.f_title, anchor="w").pack(side="bottom", fill="x", pady=(10, 3))
        test = frame(side)
        test.pack(side="bottom", fill="x")
        title(test, "t_test", pady=(10, 3))
        ttk.Entry(test, textvariable=self.sample, font=self.f_list).pack(fill="x")
        self.sample_out = label(test, font=self.f_list_semi, anchor="w", color="accent")
        self.sample_out.pack(fill="x", pady=(3, 0))
        opts = frame(side)
        opts.pack(side="bottom", fill="x")
        title(opts, "t_opts", pady=(8, 2))
        grid = frame(opts)
        grid.pack(fill="x")
        self.checks = {}
        for i, k in enumerate(("recurse", "confirm", "dirs", "undo", "reset", "log")):
            c = self.checks[k] = ttk.Checkbutton(grid, text=T("o_" + k), variable=self.v[k])
            c.grid(row=i // 2, column=i % 2, sticky="w", padx=(0, 12))
        ttk.Checkbutton(grid, text=T("o_number"), variable=self.v["number"]).grid(row=3, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(grid, text=T("o_sort"), variable=self.v["sort_on"]).grid(row=4, column=0, sticky="w")
        self.sort_box = ttk.Combobox(grid, state="readonly", values=[T(k) for k in engine.SORTS], font=self.f_ui, width=20)
        self.sort_box.current(engine.SORTS.index(self.sort_key))
        self.sort_box.bind("<<ComboboxSelected>>", self.on_sort_order)
        self.sort_box.grid(row=4, column=1, sticky="ew", pady=2)
        title(side, "t_mask", pady=(0, 3))
        self.mask_box = ttk.Combobox(side, textvariable=self.mask, values=self.settings["masks"], font=self.f_list)
        self.mask_box.pack(fill="x")
        title(side, "t_jobs", pady=(10, 3))
        jbar = frame(side)
        jbar.pack(side="bottom", fill="x")
        self.jbtn = {}
        for icon, key, cmd in (("\uE74A", "up", lambda: self.move_job(-1)), ("\uE74B", "down", lambda: self.move_job(1)), ("\uE70F", "edit", self.edit_job), ("\uE74D", "delete", self.delete_job)):
            b = self.jbtn[key] = tool(jbar, icon, "", cmd, tip=T(key))
            b.pack(side="left", padx=1)
        t = self.jobs_tree = ttk.Treeview(side, show="tree", selectmode="browse", style="Side.Treeview", height=3)
        t.pack(fill="both", expand=True)
        self.jobs_hint = label(t, T("jobs_empty"), color="muted")
        t.bind("<Button-1>", self.on_job_click)
        t.bind("<B1-Motion>", self.on_job_drag)
        t.bind("<ButtonRelease-1>", self.on_job_drop)
        t.bind("<Escape>", lambda _e: self.end_job_drag())
        self.drop_line = tk.Frame(t, height=max(2, self.px(2)))
        self._job_drag = None  # [Auftrag, y beim Druecken, Ziel oder None]
        t.bind("<Double-1>", lambda e: "break" if e.x < self.px(28) or not t.identify_row(e.y) else self.edit_job())
        t.bind("<<TreeviewSelect>>", lambda _e: self.job_buttons())
        t.bind("<space>", lambda _e: self.toggle_job())
        t.bind("<Return>", lambda _e: self.edit_job())
        t.bind("<Delete>", lambda _e: self.delete_job())
        t.bind("<Alt-Up>", lambda _e: self.move_job(-1))
        t.bind("<Alt-Down>", lambda _e: self.move_job(1))
        line(main, True).pack(side="left", fill="y")

        # Mitte: Ordnerbaum
        mid = self.tree_frame = frame(main, padx=6, pady=8)
        mid.pack(side="left", fill="y")
        mid.pack_propagate(False)
        mid.configure(width=self.px(self.settings["tree_w"]))
        title(mid, "t_folders", padx=6, pady=(0, 3))
        sb = ttk.Scrollbar(mid, orient="vertical")
        sb.pack(side="right", fill="y")
        t = self.folders = BranchTree(self, mid, show="tree", yscrollcommand=sb.set)
        sb.configure(command=t.yview)
        t.pack(fill="both", expand=True)
        t.bind("<<TreeviewOpen>>", lambda _e, t=t: self.load_node(t.focus()), add="+")
        t.bind("<ButtonRelease-1>", self.on_folder)
        t.bind("<Return>", self.on_folder)
        grip = frame(main, width=self.px(5), cursor="sb_h_double_arrow")
        grip.pack(side="left", fill="y")
        line(grip, True).pack(side="right", fill="y")
        grip.bind("<B1-Motion>", self.on_grip)
        grip.bind("<ButtonRelease-1>", lambda _e: self.save_soon())

        # Rechts: Dateien
        self.view = FileView(self, main, {k: T("col_" + k) for k in FileView.COLS}, self.open_row, self.on_select, self.on_context, self.on_sort)
        self.view.mode = self.settings["view"] if self.settings["view"] in MODES else "details"
        self.view.pack(side="left", fill="both", expand=True)
        b = self.view.body
        b.bind("<F2>", lambda _e: self.rename_one())
        b.bind("<Delete>", lambda _e: self.trash())
        b.bind("<BackSpace>", lambda _e: self.go_up())
        self.bind("<F5>", lambda _e: self.reload())
        self.bind("<Alt-Left>", lambda _e: self.go_back())
        self.bind("<Alt-Up>", lambda e: self.go_up() if e.widget is not self.jobs_tree else None)
        self.bind("<Control-F1>", lambda _e: self.toggle_ribbon())
        self.bind("<Control-l>", self.edit_path)
        self.bind("<FocusIn>", self.on_focus)
        if HAVE_DND:
            for w in (self, b):
                if w is not self or not self._dnd_ready:
                    w.drop_target_register(DND_FILES)
                w.dnd_bind("<<DropEnter>>", lambda _e: COPY)
                w.dnd_bind("<<DropPosition>>", lambda _e: COPY)
                w.dnd_bind("<<Drop>>", self.on_drop)
            self._dnd_ready = True
        self.update_state()

    # --- Leiste und Menues ------------------------------------------------------------
    def show_ribbon(self):
        self.update_idletasks()
        fits = self.ribbon.winfo_reqwidth() <= self.winfo_screenwidth() - self.px(150)
        opened = self.settings["ribbon"] and fits
        (self.slim if opened else self.ribbon).pack_forget()
        (self.ribbon if opened else self.slim).pack(side="left", fill="y")
        self.b_fold.icon.configure(text="\uE70E" if opened else "\uE70D")
        self.b_lang.lbl.pack(side="left", padx=(7, 0))
        self.b_lang.lbl.configure(text=f"{LANGUAGES[LANG]}  ▾" if opened else "▾")
        self.b_lang.grid_forget()
        self.b_lang.grid(**(dict(row=1, column=0, columnspan=3, sticky="e", pady=(6, 0)) if opened else dict(row=0, column=0, padx=1)))

    def toggle_ribbon(self):
        self.settings["ribbon"] = not self.settings["ribbon"]
        self.show_ribbon()
        self.fit_width()
        self.save_soon()

    def fit_width(self):
        self.update_idletasks()
        need = min(max(self._bar.winfo_reqwidth() + 20, self.px(1080)), self.winfo_screenwidth() - 20)
        self.minsize(need, min(self.px(675), self.winfo_screenheight() - 120))
        if 1 < self.winfo_width() < need:
            self.geometry(f"{need}x{self.winfo_height()}")

    def show_menu(self, items, x, y, right_edge=None):
        if self.popup:
            self.popup.close()
        self.popup = PopupMenu(self, items, x, y, right_edge)

    def menu_below(self, items, b):
        self.show_menu(items, b.winfo_rootx(), b.winfo_rooty() + b.winfo_height(), b.winfo_rootx() + b.winfo_width())

    def open_settings(self):
        mode, opened = self.settings["theme"], self.settings["ribbon"]
        items = [T("design")]
        for value, key in (("auto", "as_windows"), ("light", "light"), ("dark", "dark")):
            items.append(dict(text=T(key), icon="\uE73E" if value == mode else "", cmd=lambda v=value: self.set_theme(v)))
        linked = os.path.exists(self.sendto_path())
        items += [None, dict(text=T("bar_hide" if opened else "bar_show"), icon="\uE70E" if opened else "\uE70D", key=T("ctrl") + "+F1", cmd=self.toggle_ribbon),
                  dict(text=T("sendto_off" if linked else "sendto_on"), icon="\uE72D", cmd=self.toggle_sendto), None,
                  dict(text=T("rx_title"), icon="\uE8D3", cmd=lambda: RegexDialog(self).run()),
                  dict(text=T("help"), icon="\uE897", cmd=self.show_help)]
        self.menu_below(items, self.b_set)

    def open_languages(self):
        self.menu_below([dict(text=name, img=self.flag_img[c], key="✓" if c == LANG else "", emph=c == LANG, cmd=lambda c=c: self.set_language(c)) for c, name in LANGUAGES.items()], self.b_lang)

    def show_help(self):
        d = Dialog(self, T("help"))
        d.label(d.body, T("help_text"), font=self.f_list, wraplength=self.px(520)).pack()
        ttk.Button(d.body, text=T("close"), command=d.destroy).pack(anchor="e", pady=(16, 0))
        d.run()

    @staticmethod
    def sendto_path():
        return os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "SendTo", APP_TITLE + ".lnk")

    def toggle_sendto(self):
        link = self.sendto_path()
        try:
            if os.path.exists(link):
                os.remove(link)
                return
            frozen = getattr(sys, "frozen", False)
            exe = sys.executable if frozen else os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
            env = {**os.environ, "KR_LINK": link, "KR_EXE": exe, "KR_ARGS": "" if frozen else f'"{os.path.abspath(__file__)}"', "KR_ICON": exe if frozen else os.path.join(app_dir(), "icon.ico")}
            ps = "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:KR_LINK);$s.TargetPath=$env:KR_EXE;$s.Arguments=$env:KR_ARGS;$s.IconLocation=$env:KR_ICON;$s.Save()"
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env, check=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
            messagebox.showinfo(APP_TITLE, T("sendto_done"), parent=self)
        except (OSError, subprocess.SubprocessError):
            messagebox.showerror(APP_TITLE, T("sendto_fail"), parent=self)

    # --- Auftraege ----------------------------------------------------------------------
    def job_error(self, e: JobError) -> str:
        return T(e.code, **({"min": e.detail} if e.code == "bad_number" else {"detail": e.detail} if e.detail else {}))

    def fill_jobs(self, select=None):
        t = self.jobs_tree
        if select is None:
            select = self.job_index()
        t.delete(*t.get_children())
        for i, j in enumerate(self.jobs):
            t.insert("", "end", iid=str(i), text=describe(j), image=self.check_img[j.enabled], tags=() if j.enabled else ("off",))
        if self.jobs:
            self.jobs_hint.place_forget()
            if select is not None:
                i = str(max(0, min(select, len(self.jobs) - 1)))
                t.selection_set(i)
                t.focus(i)
                t.see(i)
        else:
            self.jobs_hint.place(relx=0.5, rely=0.4, anchor="center")
        self.job_buttons()

    def job_index(self):
        sel = self.jobs_tree.selection()
        return int(sel[0]) if sel else None

    def job_buttons(self):
        i = self.job_index()
        self.jbtn["up"].set_enabled(bool(i))
        self.jbtn["down"].set_enabled(i is not None and i < len(self.jobs) - 1)
        self.jbtn["edit"].set_enabled(i is not None)
        self.jbtn["delete"].set_enabled(i is not None)

    def jobs_changed(self, select=None):
        self.fill_jobs(select)
        self.changed()

    def add_job(self, kind):
        j = JobDialog(self, Job(kind, count=3 if kind == "counter" else 1, start=1 if kind == "counter" else 0)).ask()
        if j:
            i = self.job_index()
            i = len(self.jobs) if i is None else i + 1
            self.jobs.insert(i, j)
            self.jobs_changed(i)

    def edit_job(self):
        i = self.job_index()
        if i is not None:
            j = JobDialog(self, self.jobs[i]).ask()
            if j:
                self.jobs[i] = j
                self.jobs_changed(i)
        return "break"

    def delete_job(self):
        i = self.job_index()
        if i is not None:
            del self.jobs[i]
            self.jobs_changed(i)

    def move_job(self, d):
        i = self.job_index()
        if i is not None and 0 <= i + d < len(self.jobs):
            self.jobs[i], self.jobs[i + d] = self.jobs[i + d], self.jobs[i]
            self.jobs_changed(i + d)
        return "break"

    def toggle_job(self, i=None):
        i = self.job_index() if i is None else i
        if i is not None:
            self.jobs[i].enabled = not self.jobs[i].enabled
            self.jobs_changed(i)
        return "break"

    def on_job_drag(self, e):
        d, t = self._job_drag, self.jobs_tree
        if not d or (d[2] is None and abs(e.y - d[1]) < 5):
            return "break"
        t.configure(cursor="sb_v_double_arrow")
        if not 0 <= e.y < t.winfo_height():
            t.yview_scroll(-1 if e.y < 0 else 1, "units")
        row = t.identify_row(max(1, min(e.y, t.winfo_height() - 2)))
        if row:
            _x, y, _w, h = t.bbox(row)
            below = e.y > y + h / 2
            d[2], y = int(row) + below, y + h * below
        else:  # unter dem letzten Auftrag
            d[2] = len(self.jobs)
            box = t.bbox(str(len(self.jobs) - 1))
            y = box[1] + box[3] if box else t.winfo_height() - 3
        self.drop_line.configure(bg=self.pal["accent"])
        self.drop_line.place(x=2, y=max(0, y - 1), relwidth=1, width=-4)
        return "break"

    def end_job_drag(self):
        self._job_drag = None
        self.drop_line.place_forget()
        self.jobs_tree.configure(cursor="")

    def on_job_drop(self, _e):
        d = self._job_drag
        self.end_job_drag()
        if d and d[2] is not None:
            i, to = d[0], d[2] - (d[2] > d[0])  # beim Herausnehmen ruecken die folgenden auf
            if i != to:
                self.jobs.insert(to, self.jobs.pop(i))
                self.jobs_changed(to)

    def on_job_click(self, e):
        self._job_drag = None
        row = self.jobs_tree.identify_row(e.y)
        if row and e.x < self.px(28):
            self.jobs_tree.focus_set()
            return self.toggle_job(int(row))
        if row:
            self._job_drag = [int(row), e.y, None]
        else:
            self.jobs_tree.selection_set(())
        return None

    def clear_jobs(self):
        self.jobs.clear()
        self.jobs_changed()

    def _types(self):
        return [(T("xml"), "*.xml"), (T("all_files"), "*.*")]

    def load_jobs(self):
        path = filedialog.askopenfilename(parent=self, title=T("load"), filetypes=self._types())
        if path:
            try:
                jobs = engine.load_jobs(path)
                for j in jobs:
                    j.compile()
            except JobError as e:
                messagebox.showerror(APP_TITLE, self.job_error(e), parent=self)
            except OSError as e:
                messagebox.showerror(APP_TITLE, e.strerror, parent=self)
            else:
                self.jobs = jobs
                self.jobs_changed(0)

    def save_jobs(self):
        path = filedialog.asksaveasfilename(parent=self, title=T("save"), filetypes=self._types(), defaultextension=".xml")
        if path:
            try:
                engine.save_jobs(path, self.jobs)
            except OSError as e:
                messagebox.showerror(APP_TITLE, e.strerror, parent=self)

    # --- Vorlagen ------------------------------------------------------------------------
    def fill_presets(self):
        """Die ersten drei Vorlagen stehen direkt in der Leiste."""
        for w in self.preset_box.winfo_children():
            w.destroy()
        self._preset_btns = []
        for d in self.settings["presets"][:3]:
            b = ToolButton(self.preset_box, "\uE735", self.elide(d["name"], self.px(130)), lambda d=d: self.load_preset(d), self, "small")
            b.pack(side="top", fill="x")
            Tooltip(self, b, "\n".join([d["name"], *(describe(engine.job_from(j)) for j in d["jobs"])]))
            b.paint()
            self._preset_btns.append(b)
        if not self.settings["presets"]:
            tk.Label(self.preset_box, text=T("ps_none"), font=self.f_ui, bg=self.pal["bg"], fg=self.pal["dim"], padx=8).pack(expand=True)

    def presets_changed(self):
        self.fill_presets()
        self.fit_width()
        self.save_soon()

    def open_presets(self, button):
        items = [dict(text=self.elide(d["name"], self.px(300)), icon="\uE735", cmd=lambda d=d: self.load_preset(d)) for d in self.settings["presets"]]
        items += [None] if items else []
        items += [dict(text=T("ps_save"), icon="\uE710", cmd=self.save_preset, on=bool(self.jobs)),
                  dict(text=T("ps_manage"), icon="\uE713", cmd=lambda: PresetsDialog(self).run(), on=bool(self.settings["presets"]))]
        self.menu_below(items, button)

    def load_preset(self, d):
        now = [vars(j) for j in self.jobs]
        if now and all(now != [vars(engine.job_from(j)) for j in x["jobs"]] for x in self.settings["presets"]):
            if not messagebox.askyesno(APP_TITLE, T("ps_replace", name=d["name"]), parent=self):
                return
        self.jobs = [engine.job_from(j) for j in d["jobs"]]
        self.jobs_changed(0)

    def save_preset(self):
        if not self.jobs:
            messagebox.showinfo(APP_TITLE, T("ps_empty"), parent=self)
            return
        name = PresetNameDialog(self, T("ps_name")).ask()
        if not name:
            return
        entry = {"name": name, "jobs": [dict(vars(j)) for j in self.jobs]}
        known = [d["name"].casefold() for d in self.settings["presets"]]
        if name.casefold() in known:
            if not messagebox.askyesno(APP_TITLE, T("ps_over", name=name), parent=self):
                return
            self.settings["presets"][known.index(name.casefold())] = entry
        else:
            self.settings["presets"] = [*self.settings["presets"], entry]
        self.presets_changed()

    # --- Optionen und Vorschau --------------------------------------------------------------
    def options(self) -> Options:
        v = self.v
        return Options(self.mask.get(), v["recurse"].get(), v["dirs"].get(), v["reset"].get(), self.sort_key if v["sort_on"].get() else None,
                       frozenset(r.name for r in self.view.selected()) or None, v["number"].get())

    def on_sort_order(self, _e):
        self.sort_key = engine.SORTS[self.sort_box.current()]
        self.sort_box.selection_clear()
        self.changed()

    def changed(self):
        self.update_state()
        self.update_sample()
        self.plan_preview()
        self.save_soon()

    def plan_preview(self):
        if self._preview_job:
            self.after_cancel(self._preview_job)
        self._preview_job = self.after(60, self.preview)

    def update_sample(self):
        name = self.sample.get()
        new = engine.compile_jobs(self.jobs)(name) if name else ""
        bad = engine.check_name(new, False) if name else ""
        self.sample_out.configure(text=self.elide(new, self.px(330)) + (f"  ({T(bad)})" if bad else "") or " ", fg=self.pal["bad" if bad else "accent"])

    def preview(self):
        """Neue Namen fuer den gezeigten Ordner berechnen, mit denselben Regeln wie der echte Lauf."""
        self._preview_job = None
        self._pgen += 1
        gen, opts, rows, folder = self._pgen, self.options(), self.rows, self.folder
        jobs = [copy.copy(j) for j in self.jobs]
        entries = [r.entry for r in self.raw_rows] if rows else []

        def calc():
            plan = engine.plan_dir(folder, entries, opts, engine.compile_jobs(jobs), engine.compile_mask(opts.mask), 0, 0, opts.only)
            return {it.old: it for it in plan.items}

        def show(items):
            if gen != self._pgen:
                return
            change = bad = match = 0
            for r in rows:
                it = items.get(r.name)
                r.match = it is not None
                r.new, r.error = ("", "") if it is None or it.status == "same" else (it.new, it.error)
                match += r.match and not r.entry.is_dir
                change += bool(r.new and not r.error)
                bad += bool(r.error)
            self.counts = (match, change, bad)
            self.view.refresh()
            self.show_counts()

        self.work(calc, show, lambda _e: None)

    def show_counts(self):
        if self.running or not self.folder or not self.counts:
            return
        if self._result:
            self.say(self._result)
            self._result = ""
            return
        match, change, bad = self.counts
        dirs = sum(r.entry.is_dir for r in self.rows)
        if self.view.sel:
            self.say(T("st_sel", n=num(len(self.view.sel)), all=num(len(self.rows)), change=num(change)) + (T("st_bad", n=num(bad)) if bad else ""))
            return
        self.say(T("st_dir", files=num(len(self.rows) - dirs), dirs=num(dirs), match=num(match), change=num(change)) + (T("st_bad", n=num(bad)) if bad else ""))

    def say(self, text):
        self.status.configure(text=text)

    def update_state(self):
        mode = self.mode.get()
        self.checks["confirm"].configure(state="normal" if mode == "go" else "disabled")
        self.checks["undo"].configure(state="disabled" if mode == "sim" else "normal")
        self.sort_box.configure(state="readonly" if self.v["sort_on"].get() else "disabled")
        what = "stop" if self.running else mode
        if self.mode_box.value != mode:
            self.mode_box.value = mode
            self.mode_box.paint()
        n = len(self.view.sel)
        self.go_btn.configure(text=T(what) if self.running else T(what + "_sel", n=num(n)) if n else T(what + "_all"))
        for b in (self.r_undo, self.s_undo):
            b.set_enabled(bool(self.folder) and not self.running)
        self.b_back.set_enabled(bool(self.history) and not self.running)
        self.b_up.set_enabled(bool(self.folder) and os.path.dirname(self.folder) != self.folder and not self.running)
        self.b_re.set_enabled(bool(self.folder) and not self.running)

    # --- Ordner --------------------------------------------------------------------------------
    def open_start(self, start, *more):
        """Uebergebener Ordner (oder Ordner der Datei), sonst der zuletzt benutzte, sonst Dokumente."""
        wanted = [os.path.abspath(start)] if start else [self.settings["folder"], *known_folders()[1:2], os.path.expanduser("~")]
        gen = self._gen

        def find():
            for p in wanted:
                if p and os.path.isfile(p):
                    return os.path.split(p)
                if p and os.path.isdir(p):
                    return p, None
            return None

        names = [os.path.basename(p) for p in more if start and os.path.dirname(os.path.abspath(p)) == os.path.dirname(os.path.abspath(start))]
        self.work(find, lambda r: self.goto(r[0], select=r[1], keep=names if r[1] else ()) if r and gen == self._gen else None)

    def fill_places(self):
        t = self.folders
        t.delete(*t.get_children())
        self.paths: dict[str, str] = {}
        self.unread: set[str] = set()
        t.insert("", "end", text=T("places"), tags=("title",))
        for p in known_folders():
            if os.path.isdir(p):
                self.add_node("", p, os.path.basename(p) or p)
        t.insert("", "end", text=T("pc"), tags=("title",))
        self.drive_nodes = {}
        for d in drives():
            self.drive_nodes[d] = self.add_node("", d, d[:2], "drive")
        nodes = dict(self.drive_nodes)

        def show(d, name):
            if t.winfo_exists() and self.drive_nodes.get(d) == nodes[d] and t.exists(nodes[d]):
                t.item(nodes[d], text=" " + name)

        def ask(d):
            name = drive_label(d)
            self.ui.put(lambda: show(d, name))

        for d in nodes:  # je ein eigener Thread: ein nicht erreichbares Netzlaufwerk antwortet oft erst nach einer Minute
            threading.Thread(target=ask, args=(d,), daemon=True).start()
        if self.folder:
            self.reveal(self.folder)

    def add_node(self, parent, path, text, kind="folder"):
        n = self.folders.add(parent, text, self.tree_img[kind])
        self.paths[n] = path
        self.unread.add(n)
        self.folders.insert(n, "end")
        self.folders.update_icon(n)
        return n

    def load_node(self, node, then=None):
        """Unterordner beim ersten Aufklappen lesen."""
        if node not in self.unread:
            if then:
                then()
            return
        self.unread.discard(node)
        path, tree = self.paths[node], self.folders

        def show(subs):
            if not tree.winfo_exists() or not tree.exists(node):
                return
            tree.delete(*tree.get_children(node))
            for name in subs:
                self.add_node(node, os.path.join(path, name), name)
            tree.update_icon(node)
            if then:
                then()

        self.work(lambda: sorted((e.name for e in engine.list_dir(path) if e.is_dir and not e.system), key=engine.natural_key), show, lambda _e: show([]))

    def reveal(self, path):
        """Gezeigten Ordner im Baum markieren, notfalls Ebene fuer Ebene nachladen."""
        t = self.folders
        sel = t.selection()
        if sel and self.paths.get(sel[0]) == path:
            return
        for n in t.get_children():
            if self.paths.get(n) == path:
                self._mark(n)
                return
        drive = os.path.splitdrive(path)[0].upper() + "\\"
        node = self.drive_nodes.get(drive)
        if node is None:
            t.selection_set(())
            return
        parts = deque(p for p in os.path.splitdrive(path)[1].split("\\") if p)

        def step(node):
            if path != self.folder or not t.winfo_exists() or not t.exists(node):
                return
            if not parts:
                self._mark(node)
                return
            part = parts.popleft().casefold()

            def deeper():
                if not t.exists(node):
                    return
                for k in t.get_children(node):
                    if os.path.basename(self.paths.get(k, "")).casefold() == part:
                        t.set_open(node, True)
                        step(k)
                        return
            self.load_node(node, deeper)

        step(node)

    def on_grip(self, e):
        w = e.x_root - self.tree_frame.winfo_rootx()
        w = max(self.px(150), min(w, self.winfo_width() - self.tree_frame.winfo_x() - self.px(380)))
        self.settings["tree_w"] = round(w / self.px(1000) * 1000)
        self.tree_frame.configure(width=w)

    def _mark(self, node):
        self.folders.selection_set(node)
        self.folders.focus(node)
        self.folders.see(node)

    def on_folder(self, e):
        t = self.folders
        if e.type == tk.EventType.ButtonRelease and (t.on_arrow or not t.identify_row(e.y)):
            return
        sel = t.selection()
        path = self.paths.get(sel[0]) if sel else None
        if path and path != self.folder:
            self.goto(path)

    def goto(self, path, remember=True, select=None, keep=()):
        if self.running:
            return
        self._gen += 1
        gen = self._gen
        path = os.path.abspath(path)

        def read():
            stamp = os.stat(engine.lp(path)).st_mtime_ns
            return stamp, engine.list_dir(path)

        def show(r):
            if gen != self._gen:
                return
            if remember and self.folder and self.folder != path:
                self.history.append(self.folder)
            moved, self.folder = self.folder != path, path
            self.dir_stamp = r[0]
            self.raw_rows = [Row(e, "folder" if e.is_dir else KIND_BY_EXT.get(os.path.splitext(e.name)[1][1:].lower(), "other")) for e in r[1]]
            self.view.note = T("empty")
            self.sort_rows(({select} if select else set()) | set(keep))
            if select:
                self.sample.set(select)
                self.view.see(self.view.cur)
            self.show_crumbs()
            self.update_state()
            self.preview()
            self.reveal(path)
            if moved:
                self.save_soon()

        def fail(e):
            if gen == self._gen:
                messagebox.showerror(APP_TITLE, T("folder_fail", path=path, why=getattr(e, "strerror", None) or str(e)), parent=self)

        self.work(read, show, fail)

    def sort_rows(self, keep=()):
        v = self.view
        key = {"name": lambda r: engine.natural_key(r.name), "date": lambda r: r.entry.mtime, "size": lambda r: r.entry.size,
               "kind": lambda r: os.path.splitext(r.name)[1].lower()}[v.sort]
        rows = [r for r in self.raw_rows if not r.entry.system and r.name != engine.UNDO_FILE]
        if v.sort != "name":
            rows.sort(key=lambda r: engine.natural_key(r.name))
        rows.sort(key=key, reverse=v.desc)
        rows.sort(key=lambda r: not r.entry.is_dir)
        self.rows = rows
        v.set_rows(rows, keep)

    def on_sort(self, key):
        v = self.view
        v.sort, v.desc = key, key == v.sort and not v.desc
        if self.folder:
            self.sort_rows({r.name for r in v.selected()})
            self.preview()

    def reload(self, select=None):
        if self.folder:
            self.goto(self.folder, False, select, () if select else [r.name for r in self.view.selected()])

    def go_back(self):
        if self.history and not self.running:
            self.goto(self.history.pop(), False)

    def go_up(self):
        if self.folder and os.path.dirname(self.folder) != self.folder:
            self.goto(os.path.dirname(self.folder))

    def on_focus(self, e):
        """Beim Zurueckkehren in die App neu lesen, wenn sich der Ordner inzwischen geaendert hat."""
        if e.widget is self and self.folder and not self.running:
            folder, stamp = self.folder, self.dir_stamp
            self.work(lambda: os.stat(engine.lp(folder)).st_mtime_ns, lambda s: self.reload() if folder == self.folder and s != stamp and stamp == self.dir_stamp else None)

    def on_drop(self, e):
        paths = self.tk.splitlist(e.data)
        if paths:
            self.open_start(*paths)
        return COPY

    def show_crumbs(self):
        for w in self.crumbs.winfo_children():
            w.destroy()
        if not self.folder:
            return
        p = self.pal
        parts, path = [], self.folder
        while True:
            head, tail = os.path.split(path)
            parts.append((tail or path.rstrip("\\"), path))
            if head == path or not tail:
                break
            path = head
        parts.reverse()
        room = self.winfo_width() - self.px(330) if self.winfo_width() > 10 else self.px(700)
        while len(parts) > 2 and sum(self.f_crumb.measure(t) + self.px(26) for t, _p in parts) > room:
            parts.pop(1)
        for i, (text, path) in enumerate(parts):
            if i:
                tk.Label(self.crumbs, text="›", font=self.f_crumb, bg=p["bg"], fg=p["muted"]).pack(side="left")
            b = tk.Label(self.crumbs, text=self.elide(text, self.px(260)), font=self.f_crumb, bg=p["bg"], fg=p["fg"], padx=5, pady=4, cursor="hand2")
            b.pack(side="left")
            b.bind("<Enter>", lambda _e, b=b: b.configure(bg=self.pal["hover"]))
            b.bind("<Leave>", lambda _e, b=b: b.configure(bg=self.pal["bg"]))
            b.bind("<Button-1>", lambda _e, x=path: self.goto(x))

    def edit_path(self, _e=None):
        """Klick neben den Pfad: Pfad eintippen, auch Netzwerkpfade."""
        for w in self.crumbs.winfo_children():
            w.destroy()
        e = ttk.Entry(self.crumbs, font=self.f_crumb)
        e.insert(0, self.folder)
        e.selection_range(0, "end")
        e.pack(fill="x", expand=True)
        e.focus_set()

        def done(go):
            path = os.path.expandvars(e.get().strip().strip('"'))
            e.unbind("<FocusOut>")
            self.show_crumbs()
            self.view.body.focus_set()
            if go and path:
                self.goto(path)

        e.bind("<Return>", lambda _e: done(True))
        e.bind("<Escape>", lambda _e: done(False))
        e.bind("<FocusOut>", lambda _e: done(False))
        return "break"

    # --- Dateiliste -------------------------------------------------------------------------------
    def cell(self, r: Row, key):
        e = r.entry
        if key == "name":
            return r.name
        if key == "new":
            return f"⚠ {r.new} – {T(r.error)}" if r.error else r.new
        return fmt_date(e.mtime) if key == "date" else fmt_kind(r.name, e.is_dir) if key == "kind" else "" if e.is_dir else fmt_size(e.size)

    def col_width(self, key):
        m = self.f_list.measure
        sample = {"date": fmt_date(datetime.datetime(2028, 9, 28, 20, 58).timestamp()), "kind": max(T("kind_folder"), T("kind_ext", ext="WEBM"), key=m), "size": fmt_size(1023.9 * 1024**2)}[key]
        return max(m(sample), self.f_ui.measure(T("col_" + key) + "  ▼")) + self.px(18)

    def set_view(self, mode):
        self.settings["view"] = mode
        self.view.set_mode(mode)
        self.mark_view()
        self.save_soon()

    def mark_view(self):
        for m, b in self.view_btn.items():
            b.set_emph(m == self.view.mode)

    def on_select(self):
        if len(self.view.sel) == 1:
            self.sample.set(self.view.rows[self.view.cur].name)
        self.update_state()
        self.plan_preview()

    def path_of(self, r):
        return os.path.join(self.folder, r.name)

    def open_row(self, r):
        if r.entry.is_dir:
            self.goto(self.path_of(r))
        else:
            with contextlib.suppress(OSError):
                os.startfile(self.path_of(r))

    def on_context(self, x, y):
        sel = self.view.selected()
        one = len(sel) == 1
        free = not self.running
        if sel:
            items = [dict(text=T("open"), icon="\uE8E5", key="Enter", on=one, cmd=lambda: self.open_row(sel[0])),
                     dict(text=T("show_explorer"), icon="\uE8B7", on=one, cmd=lambda: self.explorer(self.path_of(sel[0]))), None,
                     dict(text=T("rename_one"), icon="\uE8AC", key="F2", on=one and free, cmd=self.rename_one),
                     dict(text=T("to_trash"), icon="\uE74D", key=T("del"), on=free, cmd=self.trash)]
        else:
            items = [dict(text=T("show_explorer"), icon="\uE8B7", on=bool(self.folder), cmd=lambda: os.startfile(self.folder)),
                     dict(text=T("reload"), icon="\uE72C", key="F5", on=free, cmd=self.reload)]
        self.show_menu(items, x, y)

    @staticmethod
    def explorer(path):
        subprocess.Popen(f'explorer /select,"{path}"')

    def rename_one(self):
        sel = self.view.selected()
        if len(sel) != 1 or self.running:
            return
        r = sel[0]
        new = NameDialog(self, r.name, r.entry.is_dir).ask()
        if new and new != r.name:
            try:
                os.rename(engine.lp(self.path_of(r)), engine.lp(os.path.join(self.folder, new)))
            except OSError as e:
                messagebox.showerror(APP_TITLE, T("e_exists") if isinstance(e, FileExistsError) else e.strerror, parent=self)
            else:
                self.reload(new)

    def trash(self):
        sel = self.view.selected()
        if not sel or self.running or not messagebox.askyesno(APP_TITLE, T("trash_ask", len(sel), name=sel[0].name), parent=self):
            return
        if not to_trash(self.winfo_id(), [self.path_of(r) for r in sel]):
            messagebox.showwarning(APP_TITLE, T("trash_fail"), parent=self)
        self.goto(self.folder, False)

    # --- Lauf ---------------------------------------------------------------------------------------
    def begin(self, what):
        self.running = what
        self.cancel.clear()
        self.pbar.configure(value=0)
        self.pbar.pack(side="right", padx=12)
        self.update_state()

    def end(self, text):
        self.running = ""
        self.pbar.pack_forget()
        self.update_state()
        self.say(text)

    def progress(self, key, total=0):
        """Fortschritt aus dem Arbeits-Thread, hoechstens eine wartende Meldung."""
        state = {"n": 0, "sent": False}

        def show():
            state["sent"] = False
            if self.running:
                self.say(T(key, **{"n": num(state["n"]), **({"total": num(total)} if total else {})}))
                if total:
                    self.pbar.configure(value=1000 * state["n"] / total)

        def step(n):
            state["n"] = n
            if not state["sent"]:
                state["sent"] = True
                self.ui.put(show)
        return step

    def failed(self, e):
        self.end(T("st_cancel") if isinstance(e, engine.Cancelled) else getattr(e, "strerror", None) or str(e))

    def go(self):
        if self.running:
            self.cancel.set()
            return
        if not self.folder:
            messagebox.showinfo(APP_TITLE, T("no_folder"), parent=self)
            return
        if not any(j.enabled for j in self.jobs):
            messagebox.showinfo(APP_TITLE, T("no_jobs"), parent=self)
            return
        m = self.mask.get().strip()
        if m and m not in self.settings["masks"]:
            self.settings["masks"] = [m, *self.settings["masks"]][:15]
            self.mask_box.configure(values=self.settings["masks"])
        self.save_settings()
        root, opts, jobs, mode = self.folder, self.options(), [copy.copy(j) for j in self.jobs], self.mode.get()
        ask, undo = self.v["confirm"].get(), self.v["undo"].get()
        self.begin("scan")
        self.work(lambda: engine.make_plan(root, opts, jobs, self.progress("st_scan"), self.cancel.is_set),
                  lambda plans: self.planned(plans, mode, ask and mode == "go", undo), self.failed)

    def planned(self, plans, mode, ask, undo):
        if self.cancel.is_set():
            self.failed(engine.Cancelled())
            return
        if mode == "sim":
            self.report(plans, True)
            return
        root, total = plans[0].path, sum(engine.count(plans, "rename"))
        if mode == "check" and (total or engine.count(plans, "error") != (0, 0)):
            # Ausgefuehrt wird genau der gezeigte Plan ohne die abgewaehlten Eintraege
            ok = ResultWindow(self, plans, True, self.summary(plans, "st_check", "rename"), ask=total).answer()
            if ok is None:  # App wurde inzwischen beendet
                return
            if not ok:
                self.failed(engine.Cancelled())
                return
            total = sum(engine.count(plans, "rename"))  # einzelne koennen abgewaehlt sein
        if total and is_risky(root) and not messagebox.askyesno(APP_TITLE, T("risky", path=root, n=num(total)), icon="warning", default="no", parent=self):
            self.failed(engine.Cancelled())
            return
        if ask and total:
            if not self.confirm_each(plans, total):
                self.failed(engine.Cancelled())
                return
            total = sum(engine.count(plans, "rename"))
        if not total:
            self.report(plans, False)
            return
        self.running = "run"
        self.work(lambda: engine.execute(plans, undo=undo, progress=self.progress("st_run", total), cancelled=self.cancel.is_set),
                  lambda _r: self.report(plans, False), self.failed)

    def confirm_each(self, plans, total) -> bool:
        """Alles vorab fragen: solange noch gefragt wird, ist auf der Platte nichts geaendert."""
        i = 0
        for plan in plans:
            skipped = False
            for it in plan.items:
                if it.status != "rename":
                    continue
                i += 1
                d = ConfirmDialog(self, plan.path, it, i, total)
                answer = d.run(d.first)
                if answer is None:
                    return False
                if answer == "all":
                    if skipped:
                        engine.resolve(plan)
                    return True
                if answer == "no":
                    it.status, it.error, skipped = "skip", "e_skip", True
            if skipped:
                engine.resolve(plan)
        return True

    @staticmethod
    def problems(plans) -> int:
        return sum(engine.count(plans, "error")) + sum(bool(p.error) for p in plans)

    def summary(self, plans, key, status) -> str:
        files, dirs = engine.count(plans, status)
        bad = self.problems(plans)
        text = T(key, files=num(files), dirs=num(dirs)) if files + dirs or bad else T("st_nothing")
        return text + (T("st_err", n=num(bad)) if bad else "")

    def report(self, plans, sim, undone=False):
        bad = self.problems(plans)
        text = self.summary(plans, "st_sim" if sim else "st_undone" if undone else "st_done", "rename" if sim else "done")
        if self.cancel.is_set():
            text = T("st_cancel") + " " + text
        if self.v["log"].get():
            self.write_log(plans, "log_sim" if sim else "log_undo" if undone else "log_run", text)
        self.end(text)
        self.counts = None
        if sim or bad:
            ResultWindow(self, plans, sim, text)
        if not sim:
            self.goto_after(text, plans)

    def goto_after(self, text, plans):
        """Liste neu lesen; Ergebnismeldung und Auswahl bleiben.

        Ohne die Auswahl wuerde der naechste Klick auf den Startknopf ploetzlich alle Dateien treffen.
        """
        self._result = text
        done = {it.old: it.new for p in plans if p.path == self.folder for it in p.items if it.status == "done"}
        self.goto(self.folder, False, keep=[done.get(r.name, r.name) for r in self.view.selected()])
        self.fill_places()

    def write_log(self, plans, key, text):
        root = plans[0].path if plans else self.folder
        out = [f"---- {datetime.datetime.now():%d.%m.%Y %H:%M:%S}  {T(key)} {root}"]
        for p in plans:
            lines = [f"  {'!' if it.status == 'error' else '-' if it.status == 'skip' else '*'} {it.old}  ->  {it.new}" + (f"  ({why(it.error)})" if it.error else "")
                     for it in p.items if it.status != "same"]
            if lines or p.error:
                out += ["> " + p.path + (f"  ! {p.error}" if p.error else ""), *lines]
        self.log += [*out, "= " + text, ""]
        del self.log[:-200000]
        for w in self.winfo_children():
            if isinstance(w, LogWindow):
                w.fill()

    def show_log(self):
        for w in self.winfo_children():
            if isinstance(w, LogWindow):
                w.lift()
                w.focus_set()
                return
        LogWindow(self)

    def undo(self):
        if self.running or not self.folder:
            return
        root = self.folder
        self.begin("scan")
        self.work(lambda: engine.find_undo(root, self.progress("st_scan"), self.cancel.is_set), lambda r: self.undo_found(root, r), self.failed)

    def undo_found(self, root, found):
        if self.cancel.is_set():
            self.failed(engine.Cancelled())
            return
        total = sum(engine.count(found[1], "rename", "error")) if found else 0
        if not total:
            self.end("")
            self.show_counts()
            messagebox.showinfo(APP_TITLE, T("undo_none"), parent=self)
            return
        run_id, plans = found
        try:
            when = datetime.datetime.fromisoformat(run_id).strftime(T("date"))
        except ValueError:
            when = run_id
        if not messagebox.askyesno(APP_TITLE, T("undo_ask", when=when, n=num(total), dirs=num(len(plans)), path=root), parent=self):
            self.failed(engine.Cancelled())
            return
        self.running = "run"

        def run():
            try:
                engine.execute(plans, undo=False, progress=self.progress("st_undo", total), cancelled=self.cancel.is_set)
            finally:
                engine.finish_undo(run_id, plans)

        self.work(run, lambda _r: self.report(plans, False, True), self.failed)

    def on_close(self):
        if self.running:
            if not messagebox.askyesno(APP_TITLE, T("quit_ask"), parent=self):
                return
            self.cancel.set()
            self._quit_when_done()
            return
        self.save_settings()
        self.destroy()

    def _quit_when_done(self):
        """Den laufenden Schritt samt Rueckgaengig-Datei sauber beenden lassen."""
        if self.running == "run":
            self.after(50, self._quit_when_done)
        else:
            self.save_settings()
            self.destroy()


def main():
    with contextlib.suppress(Exception):
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    App(*sys.argv[1:]).mainloop()
    # Alles ist gespeichert und kein Lauf mehr aktiv; nicht auf haengende Abfragen von Netzlaufwerken warten
    os._exit(0)


if __name__ == "__main__":
    main()
