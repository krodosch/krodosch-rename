"""Oberflaechen-Bausteine im Design von krodosch-transfer: Farben, Schaltflaechen, Menues, Dialoge."""
from __future__ import annotations

import contextlib
import os
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageFont

LIGHT = {"bg": "#fafafa", "fg": "#1b1b1b", "dim": "#a0a0a0", "hover": "#e8e8e8", "accent": "#0067c0", "line": "#e0e0e0",
         "side": "#f3f3f3", "muted": "#707070", "sel": "#cce4f7", "track": "#dcdcdc", "ok": "#1a7f37", "bad": "#c42b1c",
         "drop": "#e5f1fb", "old": "#8a5a00", "mark_old": "#fbe7bd", "mark_new": "#cdf0d3"}
DARK = {"bg": "#1c1c1c", "fg": "#f3f3f3", "dim": "#6b6b6b", "hover": "#2f2f2f", "accent": "#60cdff", "line": "#333333",
        "side": "#202020", "muted": "#9a9a9a", "sel": "#1f4a66", "track": "#3d3d3d", "ok": "#6ccb5f", "bad": "#ff99a4",
        "drop": "#16303f", "old": "#e8a93a", "mark_old": "#4b3a14", "mark_new": "#23512b"}
ICON_FONT = "Segoe MDL2 Assets"
ICON_FONT_FILE = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts", "segmdl2.ttf")
ZOOMS = [70, 80, 90, 100, 110, 125, 150, 175, 200]

# Dateiart -> (Symbol, Farbe, Endungen)
FILE_KINDS = {
    "folder": ("\uE8D5", "#e8a93a", ()),
    "video": ("\uE714", "#8a7be0", ("mp4", "mkv", "avi", "mov", "m4v", "webm", "wmv", "mpg", "mpeg", "ts", "flv")),
    "audio": ("\uE8D6", "#d4537e", ("mp3", "m4a", "flac", "wav", "ogg", "opus", "aac", "m4b", "wma")),
    "image": ("\uE8B9", "#1d9e75", ("jpg", "jpeg", "png", "gif", "heic", "webp", "bmp", "tif", "tiff", "svg")),
    "pdf": ("\uEA90", "#d85a30", ("pdf",)),
    "archive": ("\uE7B8", "#ba7517", ("zip", "rar", "7z", "tar", "gz")),
    "text": ("\uE8A5", "#378add", ("txt", "md", "doc", "docx", "pages", "rtf", "srt", "sub", "ass", "epub", "csv", "xlsx", "html")),
    "other": ("\uE7C3", "#8a8a8a", ()),
}
KIND_BY_EXT = {e: k for k, (_g, _c, exts) in FILE_KINDS.items() for e in exts}


def system_is_dark() -> bool:
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:  # noqa: BLE001
        return False


def dark_titlebar(win, dark: bool):
    try:
        import ctypes

        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        val = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val), ctypes.sizeof(val))
    except Exception:  # noqa: BLE001
        pass


def flag_image(code: str, h: int) -> Image.Image:
    """Kleine Flagge mit runden Ecken. Emoji-Flaggen zeigt Windows nicht an, deshalb gezeichnet."""
    W, H = 720, 480
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    if code == "de":
        for i, c in enumerate(("#000000", "#dd0000", "#ffce00")):
            d.rectangle([0, i * 160, W, i * 160 + 160], fill=c)
    elif code == "fr":
        for i, c in enumerate(("#0055a4", "#ffffff", "#ef4135")):
            d.rectangle([i * 240, 0, i * 240 + 240, H], fill=c)
    elif code == "es":
        d.rectangle([0, 0, W, H], fill="#aa151b")
        d.rectangle([0, 120, W, 360], fill="#f1bf00")
    elif code == "en":
        d.rectangle([0, 0, W, H], fill="#012169")
        for width, c in ((96, "white"), (36, "#c8102e")):
            d.line([(0, 0), (W, H)], fill=c, width=width)
            d.line([(0, H), (W, 0)], fill=c, width=width)
        for width, c in ((160, "white"), (96, "#c8102e")):
            d.rectangle([(W - width) // 2, 0, (W + width) // 2, H], fill=c)
            d.rectangle([0, (H - width) // 2, W, (H + width) // 2], fill=c)
    else:  # neue Sprache ohne gezeichnete Flagge: Kuerzel
        d.rectangle([0, 0, W, H], fill="#5a6b7b")
        d.text((W // 2, H // 2), code.upper(), font=ImageFont.truetype("seguisb.ttf", 300), fill="white", anchor="mm")
    d.rounded_rectangle([0, 0, W - 1, H - 1], 60, outline="#8a8a8a", width=16)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], 60, fill=255)
    im.putalpha(mask)
    return im.resize((h * 3 // 2, h), Image.LANCZOS)


class ToolButton(tk.Frame):
    """Flache Schaltflaeche im Stil der Explorer-Befehlsleiste.

    kind: "bar" = Symbol neben Text, "big" = Symbol ueber Text, "small" = niedrige Zeile in der grossen Leiste.
    """

    def __init__(self, master, icon, text, command, app, kind="bar", icon_font=None):
        super().__init__(master, cursor="hand2", padx=7, pady={"bar": 6, "big": 5, "small": 1}[kind])
        self.app, self.command, self.enabled, self.hover = app, command, True, False
        self.emph = False  # hervorgehoben, z. B. "Einfuegen", wenn etwas in der Zwischenablage liegt
        self.icon = tk.Label(self, text=icon, font=icon_font or {"big": app.f_bigbtn, "small": app.f_ui_icon}.get(kind, app.f_icon))
        self.lbl = tk.Label(self, text=text, font=app.f_ui, justify="center")
        if kind == "big":
            self.icon.pack(side="top", pady=(2, 4))
            self.lbl.pack(side="top")
        else:
            self.icon.pack(side="left")
            if text:
                self.lbl.pack(side="left", padx=(7, 0))
        for w in (self, self.icon, self.lbl):
            w.bind("<Enter>", lambda _e: self._set_hover(True))
            w.bind("<Leave>", lambda _e: self._set_hover(False))
            w.bind("<Button-1>", self._click)

    def _set_hover(self, v):
        self.hover = v
        self.paint()

    def _click(self, _e):
        if self.enabled:
            self.command()

    def set_enabled(self, v: bool):
        if v != self.enabled:
            self.enabled = v
            self.configure(cursor="hand2" if v else "arrow")
            self.paint()

    def set_emph(self, v: bool):
        if v != self.emph:
            self.emph = v
            self.paint()

    def paint(self):
        p = self.app.pal
        bg = p["bg"] if not self.enabled else p["sel"] if self.emph else p["hover"] if self.hover else p["bg"]
        self.configure(bg=bg)
        self.icon.configure(bg=bg, fg=p["accent"] if self.enabled else p["dim"])
        self.lbl.configure(bg=bg, fg=p["fg"] if self.enabled else p["dim"])


def work_area(x: int, y: int):
    """Nutzbare Flaeche des Bildschirms an dieser Stelle: links, oben, rechts, unten."""
    import ctypes
    from ctypes import wintypes

    class Info(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("mon", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    info = Info(size=ctypes.sizeof(Info))
    user = ctypes.windll.user32
    user.MonitorFromPoint.restype = wintypes.HANDLE
    user.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    user.GetMonitorInfoW(user.MonitorFromPoint(wintypes.POINT(x, y), 2), ctypes.byref(info))
    return info.work.left, info.work.top, info.work.right, info.work.bottom


class PopupMenu(tk.Toplevel):
    """Menue im Design der App: verfuegbare Eintraege kraeftig mit farbigem Symbol, gesperrte deutlich blass.

    items: None = Trennlinie, str = Ueberschrift, sonst dict(text, icon, key, cmd, on, emph)
    """

    def __init__(self, app, items, x: int, y: int, right_edge: int | None = None):
        super().__init__(app)
        self.withdraw()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.app, self.rows, self.cur = app, [], None
        self.back = app.focus_get()
        p = app.pal
        self.configure(bg=p["bg"], highlightthickness=1, highlightbackground=p["dim"], highlightcolor=p["dim"])
        box = tk.Frame(self, bg=p["bg"], padx=4, pady=4)
        box.pack()
        for it in items:
            if it is None:
                tk.Frame(box, height=1, bg=p["line"]).pack(fill="x", padx=8, pady=4)
                continue
            if isinstance(it, str):
                tk.Label(box, text=it, font=app.f_ui, bg=p["bg"], fg=p["muted"], anchor="w").pack(fill="x", padx=10, pady=(4, 2))
                continue
            on = it.get("on", True)
            row = tk.Frame(box, bg=p["bg"], padx=8, pady=5, cursor="hand2" if on else "arrow")
            row.pack(fill="x")
            emph = on and it.get("emph")
            if it.get("img"):
                icon = tk.Label(row, image=it["img"])
            else:
                icon = tk.Label(row, text=it.get("icon", ""), font=app.f_icon, width=2, fg=p["accent"] if on else p["dim"])
            text = tk.Label(row, text=it["text"], font=app.f_ui_semi if emph else app.f_ui, anchor="w", fg=p["fg"] if on else p["dim"])
            key = tk.Label(row, text=it.get("key", ""), font=app.f_ui, anchor="e", fg=p["muted"] if on else p["dim"])
            icon.pack(side="left")
            text.pack(side="left", padx=(8, 28))
            key.pack(side="right")
            r = {"w": (row, icon, text, key), "on": on, "emph": emph, "cmd": it.get("cmd"), "text": it["text"]}
            self.rows.append(r)
            for w in r["w"]:
                w.bind("<Enter>", lambda _e, r=r: self.highlight(r))
                w.bind("<ButtonRelease-1>", lambda _e, r=r: self.choose(r))
            self._paint(r)
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        left, top, right, bottom = work_area(x, y)
        if right_edge is not None:  # rechtsbuendig ausrichten
            x = max(left, right_edge - w)
        x = x if x + w <= right else max(left, x - w)
        y = y if y + h <= bottom else max(top, y - h)
        self.geometry(f"+{x}+{y}")
        self._round()
        self.deiconify()
        self.lift()
        self.grab_set()
        self.focus_force()
        self.bind("<Button>", self._outside)
        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<Down>", lambda _e: self._step(1))
        self.bind("<Up>", lambda _e: self._step(-1))
        self.bind("<Return>", lambda _e: self.cur and self.choose(self.cur))
        self._timer = self.after(150, self._watch_focus)

    def _round(self):
        try:  # abgerundete Ecken unter Windows 11
            import ctypes

            val = ctypes.c_int(3)
            for hwnd in (self.winfo_id(), ctypes.windll.user32.GetParent(self.winfo_id())):
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(val), ctypes.sizeof(val))
        except Exception:  # noqa: BLE001
            pass

    def _paint(self, r):
        p = self.app.pal
        bg = p["bg"] if not r["on"] else p["hover"] if r is self.cur and not r["emph"] else p["sel"] if r["emph"] else p["bg"]
        if r["emph"] and r is self.cur:
            bg = p["track"]
        for w in r["w"]:
            w.configure(bg=bg)

    def highlight(self, r):
        old, self.cur = self.cur, r if r and r["on"] else None
        for x in (old, self.cur):
            if x:
                self._paint(x)

    def _step(self, d: int):
        on = [r for r in self.rows if r["on"]]
        if on:
            i = on.index(self.cur) + d if self.cur in on else (0 if d > 0 else -1)
            self.highlight(on[i % len(on)])

    def choose(self, r):
        if r["on"]:
            self.close()
            self.app.after(1, r["cmd"])

    def _inside(self, x, y):
        return (self.winfo_rootx() <= x < self.winfo_rootx() + self.winfo_width()
                and self.winfo_rooty() <= y < self.winfo_rooty() + self.winfo_height())

    def _outside(self, e):
        if self._inside(e.x_root, e.y_root):
            return
        self.close()

    def _watch_focus(self):
        self._timer = None

        def out(_e):
            if self._timer is None:
                self._timer = self.after(20, self._lost_focus)

        self.bind("<FocusOut>", out)

    def _lost_focus(self):
        self._timer = None
        if self.winfo_exists() and self.focus_displayof() is None:
            self.close()

    def close(self):
        if self.winfo_exists():
            if self._timer:  # sonst ruft Tk spaeter einen inzwischen neu vergebenen Befehlsnamen auf
                self.after_cancel(self._timer)
            self.grab_release()
            self.destroy()
            if self.app.popup is self:
                self.app.popup = None
            with contextlib.suppress(Exception):  # Element kann inzwischen weg sein
                self.back.focus_set()


class Dialog(tk.Toplevel):
    """Modaler Dialog im Design der App. result bleibt None, wenn abgebrochen wird."""

    def __init__(self, app, title: str):
        super().__init__(app)
        self.withdraw()
        self.app, self.result = app, None
        self.title(title)
        self.resizable(False, False)
        self.transient(app)
        self.configure(bg=app.pal["bg"])
        self.body = tk.Frame(self, bg=app.pal["bg"], padx=22, pady=18)
        self.body.pack(fill="both", expand=True)
        self.bind("<Escape>", lambda _e: self.destroy())

    def label(self, parent, text, font=None, color="fg", **kw):
        return tk.Label(parent, text=text, font=font or self.app.f_ui, bg=parent["bg"], fg=self.app.pal[color], justify="left", **kw)

    def close(self, result):
        self.result = result
        self.destroy()

    def run(self, focus=None):
        self.update_idletasks()
        a = self.app
        x = a.winfo_rootx() + (a.winfo_width() - self.winfo_reqwidth()) // 2
        y = a.winfo_rooty() + (a.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{max(0, x)}+{max(0, y)}")
        dark_titlebar(self, a.pal is DARK)
        self.deiconify()
        self.grab_set()
        (focus or self).focus_set()
        self.wait_window()
        return self.result


class Tooltip:
    """Kurzer Hinweis fuer Schaltflaechen ohne Beschriftung."""

    def __init__(self, app, widget, text):
        self.app, self.widget, self.text, self.tip, self.job = app, widget, text, None, None
        for w in (widget, *widget.winfo_children()):
            w.bind("<Enter>", self._enter, add="+")
            w.bind("<Leave>", self._leave, add="+")
            w.bind("<Button-1>", self._leave, add="+")
        widget.bind("<Destroy>", self._leave, add="+")

    def _enter(self, _e):
        self._leave()
        self.job = self.app.after(500, self._show)

    def _show(self):
        self.job = None
        p = self.app.pal
        self.tip = t = tk.Toplevel(self.app)
        t.withdraw()
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=self.text, font=self.app.f_ui, bg=p["bg"], fg=p["fg"], padx=8, pady=4,
                 highlightthickness=1, highlightbackground=p["line"]).pack()
        t.update_idletasks()
        w = self.widget
        x, y = w.winfo_rootx(), w.winfo_rooty() + w.winfo_height() + 4
        _l, _t, right, bottom = work_area(x, y)
        if y + t.winfo_reqheight() > bottom:
            y = w.winfo_rooty() - t.winfo_reqheight() - 4
        t.geometry(f"+{min(x, right - t.winfo_reqwidth())}+{y}")
        t.deiconify()

    def _leave(self, _e=None):
        if self.job:
            self.app.after_cancel(self.job)
            self.job = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


class BranchTree(ttk.Treeview):
    """Baum mit eigenen Aufklapp-Pfeilen. Tk 8.6.15 meldet dem Design nicht mehr, ob ein Ast offen ist.

    Der Pfeil steckt im Bild der Zeile; icons = (ohne Unterpunkte, zu, offen) kommt von App.branch_icons().
    """

    def __init__(self, app, parent, **kw):
        super().__init__(parent, style="Folders.Treeview", selectmode="browse", **kw)
        self.app, self.icons, self.on_arrow = app, {}, False
        self.bind("<Button-1>", self._press)
        self.bind("<<TreeviewOpen>>", lambda _e: self._show(self.focus(), True), add="+")
        self.bind("<<TreeviewClose>>", lambda _e: self._show(self.focus(), False), add="+")

    def add(self, parent, text, icons, **kw):
        node = self.insert(parent, "end", text=" " + text, image=icons[0], **kw)
        self.icons[node] = icons
        return node

    def _show(self, node, opened):
        if node in self.icons:
            self.item(node, image=self.icons[node][(2 if opened else 1) if self.get_children(node) else 0])

    def update_icon(self, node):
        self._show(node, bool(self.item(node, "open")))

    def set_open(self, node, opened):
        self.item(node, open=opened)
        self._show(node, opened)

    def _press(self, e):
        node = self.identify_row(e.y)
        icon = self.app.kind_img["folder"].width()
        self.on_arrow = bool(node and self.get_children(node) and "image" in self.identify_element(e.x, e.y)
                             and "image" in self.identify_element(e.x + icon, e.y))
        if self.on_arrow:
            self.tk.call("ttk::treeview::Toggle", self._w, node)
            return "break"
        return None


class Segment(tk.Frame):
    """Auswahl nebeneinander, genau eins ist gewaehlt. items = [(Schluessel, Text)]; bedienbar mit Maus und Pfeiltasten."""

    def __init__(self, app, parent, items, value, command, stretch=False):
        super().__init__(parent, takefocus=1, highlightthickness=1)
        self.app, self.value, self.command, self.over = app, value, command, None
        self.parts = {}
        for i, (key, text) in enumerate(items):
            b = self.parts[key] = tk.Label(self, text=text, font=app.f_ui, cursor="hand2", padx=app.px(8), pady=app.px(4))
            b.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 2, 0))
            if stretch:
                self.columnconfigure(i, weight=1, uniform="s")
            b.bind("<Button-1>", lambda _e, k=key: self.choose(k))
            b.bind("<Enter>", lambda _e, k=key: self._hover(k))
            b.bind("<Leave>", lambda _e: self._hover(None))
        self.bind("<Left>", lambda _e: self._step(-1))
        self.bind("<Right>", lambda _e: self._step(1))
        self.paint()

    def _hover(self, key):
        self.over = key
        self.paint()

    def _step(self, d):
        keys = list(self.parts)
        self.choose(keys[(keys.index(self.value) + d) % len(keys)])

    def choose(self, key):
        self.focus_set()
        if key != self.value:
            self.value = key
            self.paint()
            self.command(key)

    def set_text(self, key, text):
        self.parts[key].configure(text=text)

    def paint(self):
        p = self.app.pal
        self.configure(bg=p["bg"], highlightbackground=p["bg"], highlightcolor=p["muted"])
        for key, b in self.parts.items():
            on = key == self.value
            b.configure(bg=p["sel"] if on else p["track"] if key == self.over else p["hover"], fg=p["fg"], font=self.app.f_ui_semi if on else self.app.f_ui)
