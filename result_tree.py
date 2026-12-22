"""Ordnerbaum fuer Simulation und Pruefung: alter Name links, neuer rechts, geaenderte Stellen hinterlegt."""
from __future__ import annotations

import difflib
import os
import tkinter as tk
from itertools import groupby
from tkinter import ttk

import engine

FILTERS = ("all", "changes", "problems")


def diff_flags(old: str, new: str) -> tuple[list[bool], list[bool]]:
    """Je Zeichen: gehoert es zu einer Aenderung? Einzelne gleiche Zeichen mitten in einer Aenderung zaehlen mit."""
    a, b = [True] * len(old), [True] * len(new)
    blocks = [m for m in difflib.SequenceMatcher(None, old, new, False).get_matching_blocks() if m.size]
    for m in blocks:
        inside = m.size == 1 and m.a and m.b and m.a + 1 < len(old) and m.b + 1 < len(new)
        if not inside:
            a[m.a:m.a + m.size] = [False] * m.size
            b[m.b:m.b + m.size] = [False] * m.size
    return a, b


class ResultTree(tk.Frame):
    """Zeichnet nur die sichtbaren Zeilen.

    titles = Spaltentitel fuer old, new, note; note(it, plan) liefert den Hinweis.
    on_toggle macht Haekchen vor den Aenderungen sichtbar und wird nach jedem Umschalten aufgerufen.
    """

    def __init__(self, app, parent, plans, titles, icons, note, on_toggle=None):
        super().__init__(parent)
        self.app, self.titles, self.icons, self.note, self.on_toggle = app, titles, icons, note, on_toggle
        self.plans = {p.path: p for p in plans}
        self.root = plans[0].path
        self.parents: dict[str, list[str]] = {}
        for path in self.plans:
            if path != self.root:
                self.parents.setdefault(os.path.dirname(path), []).append(path)
        # Ausgangszustand, damit ein wieder gesetztes Haekchen alles so herstellt, wie es war
        self.base = {p.path: [(it.status, it.error) for it in p.items] for p in plans} if on_toggle else {}
        self.off_items: dict[str, set[int]] = {p.path: set() for p in plans}  # abgewaehlte Eintraege je Ordner
        self.filter = "all"
        self.keep: set[str] = set()  # Ordner, unter denen der Filter etwas findet
        self.open = {self.root}
        self.rows: list[tuple] = []  # (Tiefe, Pfad, Eintrag, hat Unterpunkte, (Ordner, Nummer) oder None)
        self.off, self._job = 0, None
        self.head = tk.Canvas(self, highlightthickness=0)
        self.body = c = tk.Canvas(self, highlightthickness=0, takefocus=1)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self._scroll)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.head.grid(row=0, column=0, sticky="ew")
        c.grid(row=1, column=0, sticky="nsew")
        self.bar.grid(row=0, column=1, rowspan=2, sticky="ns")
        self.head.bind("<Button-1>", self._click_head)
        c.bind("<Configure>", lambda _e: self.refresh())
        c.bind("<Button-1>", self._click)
        c.bind("<Double-1>", lambda e: self._click(e, True))
        c.bind("<MouseWheel>", lambda e: None if e.state & 4 else self._scroll("scroll", -3 if e.delta > 0 else 3, "units"))
        for key, args in (("Up", (-1, "units")), ("Down", (1, "units")), ("Prior", (-1, "pages")), ("Next", (1, "pages"))):
            c.bind(f"<{key}>", lambda _e, a=args: self._scroll("scroll", *a))
        c.bind("<Home>", lambda _e: self._scroll("moveto", 0))
        c.bind("<End>", lambda _e: self._scroll("moveto", 1))
        self.rebuild()

    # --- Inhalt ---------------------------------------------------------------
    def matches(self, it) -> bool:
        if self.filter == "problems":
            return it.status == "error"
        return self.filter == "all" or it.status != "same"

    def counts(self) -> dict[str, int]:
        items = [it for p in self.plans.values() for it in p.items]
        bad = sum(bool(p.error) for p in self.plans.values())
        return {"all": len(items), "changes": sum(it.status != "same" for it in items) + bad, "problems": sum(it.status == "error" for it in items) + bad}

    def _find_keep(self):
        self.keep = set()
        if self.filter == "all":
            return
        for path, plan in self.plans.items():
            if plan.error or any(map(self.matches, plan.items)):
                while path not in self.keep:
                    self.keep.add(path)
                    if path == self.root:
                        break
                    path = os.path.dirname(path)

    def kids(self, path):
        """(Eintrag, (Ordner, Nummer) oder None) in Anzeigereihenfolge, Ordner zuerst."""
        plan = self.plans.get(path)
        items = [(it, (path, i)) for i, it in enumerate(plan.items)] if plan else []
        known = {it.old for it, _r in items if it.is_dir}
        # Ordner, die selbst nicht umbenannt werden, aber Inhalt haben
        items += [(engine.Item(n, n, True), None) for n in map(os.path.basename, self.parents.get(path, ())) if n not in known]
        if self.filter != "all":
            items = [(it, r) for it, r in items if (r and self.matches(it)) or (it.is_dir and os.path.join(path, it.old) in self.keep)]
        items.sort(key=lambda x: not x[0].is_dir)
        return items

    def has_kids(self, path):
        if self.filter != "all":
            plan = self.plans.get(path)
            return path in self.keep and bool(plan and (any(map(self.matches, plan.items)) or any(k in self.keep for k in self.parents.get(path, ()))))
        return path in self.plans and bool(self.plans[path].items or path in self.parents)

    def rebuild(self):
        self._find_keep()
        rows, stack = [], [(0, self.root, engine.Item(self.root, self.root, True), None)]
        while stack:
            depth, path, it, ref = stack.pop()
            more = it.is_dir and self.has_kids(path)
            rows.append((depth, path, it, more, ref))
            if more and path in self.open:
                stack += [(depth + 1, os.path.join(path, k.old), k, r) for k, r in reversed(self.kids(path))]
        self.rows = rows
        self.refresh()

    def set_filter(self, key):
        self.filter, self.off = key, 0
        self.rebuild()

    def expand(self):
        self.open = set(self.plans)
        self.rebuild()

    def collapse(self):
        self.open = {self.root}
        self.rebuild()

    def refresh(self):
        if self._job is None:
            self._job = self.after_idle(self._draw)

    # --- Haekchen ------------------------------------------------------------------
    def _checkable(self, ref):
        return bool(self.on_toggle and ref and self.base[ref[0]][ref[1]][0] == "rename" and self.plans[ref[0]].items[ref[1]].status != "error")

    def _apply(self, paths):
        """Abgewaehltes behaelt seinen Namen und kann dadurch andere Aenderungen blockieren: Konflikte neu pruefen."""
        for path in paths:
            plan, off = self.plans[path], self.off_items[path]
            for i, (it, (status, error)) in enumerate(zip(plan.items, self.base[path])):
                it.status, it.error = ("skip", "e_skip") if i in off else (status, error)
            engine.resolve(plan)
        self.rebuild()
        self.on_toggle()

    def toggle(self, ref):
        self.off_items[ref[0]] ^= {ref[1]}
        self._apply([ref[0]])

    def toggle_all(self):
        """Ist alles angehakt, alles abwaehlen, sonst alles anhaken."""
        clear = not any(self.off_items.values())
        for path, base in self.base.items():
            self.off_items[path] = {i for i, (status, _e) in enumerate(base) if status == "rename"} if clear else set()
        self._apply(self.plans)

    # --- Zeichnen ---------------------------------------------------------------
    def _measure(self):
        a = self.app
        self.w, self.h = self.body.winfo_width(), self.body.winfo_height()
        self.rh = a.f_list.metrics("linespace") + 10
        self.extent = max(1, len(self.rows) * self.rh)
        self.off = max(0, min(self.off, self.extent - self.h))
        self.pad = a.px(8)
        self.left = self.pad + (a.px(26) if self.on_toggle else 0)  # hier beginnt der Baum
        self.note_x = self.w - a.px(170)
        self.new_x = self.left + round((self.note_x - self.left) * 0.52)

    def _write_name(self, x, y, text, flags, width, color, mark):
        """Name schreiben und die geaenderten Stellen hinterlegen, auch wenn er gekuerzt werden muss."""
        f, c = self.app.f_list, self.body
        short = self.app.elide(text, width)
        if short != text:
            head = short.index("…") if "…" not in text else len(os.path.commonprefix([text, short]))
            tail = len(short) - head - 1
            flags = flags[:head] + [False] + (flags[-tail:] if tail > 0 else [])
        pos = 0
        for on, run in groupby(flags):
            n = len(list(run))
            part = short[pos:pos + n]
            w = f.measure(part)
            if on:
                c.create_rectangle(x, y - self.rh // 2 + 4, x + w, y + self.rh // 2 - 3, fill=mark, width=0)
            c.create_text(x, y, text=part, font=f, anchor="w", fill=color)
            x += w
            pos += n

    def _draw(self):
        self._job = None
        a, p, c = self.app, self.app.pal, self.body
        self._measure()
        self.bar.set(self.off / self.extent, min(1, (self.off + self.h) / self.extent))
        c.configure(bg=p["bg"])
        c.delete("all")
        pad, step = self.pad, a.px(16)
        for i in range(self.off // self.rh, min(len(self.rows), (self.off + self.h) // self.rh + 1)):
            depth, path, it, more, ref = self.rows[i]
            y = i * self.rh - self.off + self.rh // 2
            plan = self.plans.get(path) if it.is_dir else None
            state = "error" if it.status == "error" or (plan and plan.error) else "rename" if it.status in ("rename", "done") else "same"
            if self._checkable(ref):
                c.create_image(pad, y, image=a.check_img[it.status == "rename"], anchor="w")
            img = self.icons[int(it.is_dir), state][(2 if path in self.open else 1) if more else 0]
            x = self.left + depth * step
            c.create_image(x, y, image=img, anchor="w")
            x += img.width() + a.px(3)
            changed = it.new != it.old and it.status != "same"
            if not changed:
                c.create_text(x, y, text=a.elide(it.old, self.note_x - x - pad), font=a.f_list, anchor="w", fill=p["bad" if state == "error" else "muted"])
            else:
                skipped = it.status == "skip"
                fa, fb = ([False] * len(it.old), [False] * len(it.new)) if skipped or state == "error" else diff_flags(it.old, it.new)
                self._write_name(x, y, it.old, fa, self.new_x - x - pad, p["dim" if skipped else "old"], p["mark_old"])
                self._write_name(self.new_x, y, it.new, fb, self.note_x - self.new_x - pad, p["dim" if skipped else "bad" if state == "error" else "ok"], p["mark_new"])
            note = self.note(it, plan)
            if note:
                c.create_text(self.note_x, y, text=a.elide(note, self.w - self.note_x - pad), font=a.f_list, anchor="w", fill=p["bad" if state == "error" else "muted"])
        h, hh = self.head, a.f_ui.metrics("linespace") + 12
        h.configure(bg=p["bg"], height=hh)
        h.delete("all")
        if self.on_toggle:
            h.create_image(pad, hh // 2 - 1, image=a.check_img[not any(self.off_items.values())], anchor="w")
        for x, text, color in ((self.left, self.titles[0], "old"), (self.new_x, self.titles[1], "ok"), (self.note_x, self.titles[2], "fg")):
            h.create_text(x, hh // 2, text=text, font=a.f_ui_semi, fill=p[color], anchor="w")
        h.create_line(0, hh - 1, 10000, hh - 1, fill=p["line"])

    # --- Bedienung ----------------------------------------------------------------
    def _scroll(self, what, value, unit=None):
        self._measure()
        if what == "moveto":
            self.off = round(float(value) * self.extent)
        else:
            self.off += int(value) * (max(self.rh, self.h - self.rh) if unit == "pages" else self.rh)
        self._measure()
        self.refresh()
        return "break"

    def _click_head(self, e):
        self._measure()
        if self.on_toggle and e.x < self.left:
            self.toggle_all()

    def _click(self, e, double=False):
        self.body.focus_set()
        self._measure()
        i = (e.y + self.off) // self.rh
        if i >= len(self.rows):
            return
        depth, path, _it, more, ref = self.rows[i]
        if self.on_toggle and e.x < self.left:
            if self._checkable(ref):
                self.toggle(ref)
            return
        x = self.left + depth * self.app.px(16)
        on_arrow = x <= e.x < x + self.app.px(18)
        # Ein Doppelklick auf den Pfeil sind zwei einzelne Klicks, daneben klappt er einmal
        if more and (on_arrow or double):
            self.open ^= {path}
            self.rebuild()
