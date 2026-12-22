"""Dateiliste mit vier Ansichten. Zeichnet nur, was sichtbar ist, und bleibt so auch bei 100.000 Dateien fluessig."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

MODES = ("large", "small", "list", "details")


class Row:
    __slots__ = ("entry", "name", "kind", "match", "new", "error")

    def __init__(self, entry, kind):
        self.entry, self.name, self.kind = entry, entry.name, kind
        self.match, self.new, self.error = True, "", ""


class FileView(tk.Frame):
    """Erwartet von der App: pal, px(), elide(), f_list, f_ui, kind_img, kind_big sowie cell(row, spalte)."""

    COLS = ("name", "new", "date", "kind", "size")

    def __init__(self, app, parent, titles, on_open, on_select, on_menu, on_sort):
        super().__init__(parent)
        self.app, self.titles = app, titles
        self.on_open, self.on_select, self.on_menu, self.on_sort = on_open, on_select, on_menu, on_sort
        self.rows: list[Row] = []
        self.sel: set[int] = set()
        self.cur = self.anchor = 0
        self.mode, self.split, self.off = "details", 0.5, 0
        self.sort, self.desc = "name", False
        self.note = ""
        self._drag = self._job = None
        self._typed, self._typed_at = "", 0
        self.head = tk.Canvas(self, highlightthickness=0, height=24)
        self.body = tk.Canvas(self, highlightthickness=0, takefocus=1)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self._bar)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self._bar)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.body.grid(row=1, column=0, sticky="nsew")
        b = self.body
        b.bind("<Configure>", lambda _e: self.refresh())
        b.bind("<Button-1>", self._click)
        b.bind("<Double-1>", lambda e: self._hit(e) is not None and self.on_open(self.rows[self._hit(e)]))
        b.bind("<Button-3>", self._context)
        b.bind("<MouseWheel>", self._wheel)
        b.bind("<Key>", self._key)
        b.bind("<Control-a>", lambda _e: self.select(range(len(self.rows))))
        b.bind("<FocusIn>", lambda _e: self.refresh())
        b.bind("<FocusOut>", lambda _e: self.refresh())
        self.head.bind("<Button-1>", self._head_press)
        self.head.bind("<B1-Motion>", self._head_drag)
        self.head.bind("<ButtonRelease-1>", self._head_release)
        self.head.bind("<Motion>", lambda e: self.head.configure(cursor="sb_h_double_arrow" if self._on_split(e.x) else "hand2"))

    # --- Inhalt ---------------------------------------------------------------
    def set_rows(self, rows, keep=()):
        self.rows, keep = rows, set(keep)
        self.sel = {i for i, r in enumerate(rows) if r.name in keep}
        self.cur = self.anchor = min(self.sel, default=0)
        if not keep:
            self.off = 0
        self.refresh()

    def set_mode(self, mode):
        self.mode, self.off = mode, 0
        self.refresh()
        self.see(self.cur)

    def selected(self):
        return [self.rows[i] for i in sorted(self.sel)]

    def select(self, indexes, cur=None):
        self.sel = set(indexes)
        if cur is not None:
            self.cur = cur
        self.refresh()
        self.on_select()
        return "break"

    def refresh(self):
        if self._job is None:
            self._job = self.after_idle(self._draw)

    # --- Anordnung ------------------------------------------------------------
    def _measure(self):
        a = self.app
        self.w, self.h = max(1, self.body.winfo_width()), max(1, self.body.winfo_height())
        line = a.f_list.metrics("linespace")
        self.ch, self.cols, self.per = line + 14, 1, 0
        if self.mode == "details":
            self.cw = self.w
        elif self.mode == "large":
            self.cw, self.ch = a.px(118), a.px(58) + 2 * line + 10
            self.cols = max(1, self.w // self.cw)
        else:
            self.cw = min(a.px(240), self.w)
            if self.mode == "small":
                self.cols = max(1, self.w // self.cw)
            else:
                self.per = max(1, self.h // self.ch)
        n = len(self.rows)
        if self.per:
            self.extent, self.page = -(-n // self.per) * self.cw, self.w
        else:
            self.extent, self.page = -(-n // self.cols) * self.ch, self.h
        self.off = max(0, min(self.off, self.extent - self.page))

    def _columns(self):
        """Spalten mit (Schluessel, x, Breite)."""
        a = self.app
        w = {k: a.col_width(k) for k in ("date", "kind", "size")}
        shown = ["date", "kind", "size"]
        for k in ("kind", "date", "size"):  # bei wenig Platz faellt zuerst der Typ weg
            if self.w - sum(w[s] for s in shown) >= a.px(320):
                break
            shown.remove(k)
        rest = self.w - sum(w[s] for s in shown)
        w["name"] = round(rest * self.split)
        w["new"] = rest - w["name"]
        out, x = [], 0
        for k in ("name", "new", *shown):
            out.append((k, x, w[k]))
            x += w[k]
        return out

    def _pos(self, i):
        if self.per:
            return i // self.per * self.cw - self.off, i % self.per * self.ch
        return i % self.cols * self.cw, i // self.cols * self.ch - self.off

    def _hit(self, e):
        self._measure()
        if self.per:
            i = (e.x + self.off) // self.cw * self.per + e.y // self.ch if e.y // self.ch < self.per else -1
        else:
            i = (e.y + self.off) // self.ch * self.cols + e.x // self.cw if e.x // self.cw < self.cols else -1
        return i if 0 <= i < len(self.rows) else None

    # --- Zeichnen ---------------------------------------------------------------
    def _draw(self):
        self._job = None
        a, p, c = self.app, self.app.pal, self.body
        details = self.mode == "details"
        if details:
            self.head.grid(row=0, column=0, sticky="ew")
        else:
            self.head.grid_forget()
        self._measure()
        need = self.extent > self.page
        for bar, on in ((self.vbar, need and not self.per), (self.hbar, need and bool(self.per))):
            if on:
                bar.grid(**(dict(row=0, column=1, rowspan=2, sticky="ns") if bar is self.vbar else dict(row=2, column=0, sticky="ew")))
                bar.set(self.off / self.extent, (self.off + self.page) / self.extent)
            else:
                bar.grid_forget()
        c.configure(bg=p["bg"])
        c.delete("all")
        if not self.rows:
            c.create_text(self.w // 2, a.px(60), text=self.note, font=a.f_crumb, fill=p["muted"])
        if self.per:
            first, last = self.off // self.cw * self.per, ((self.off + self.w) // self.cw + 1) * self.per
        else:
            first, last = self.off // self.ch * self.cols, ((self.off + self.h) // self.ch + 1) * self.cols
        cols = self._columns() if details else ()
        focus = self.focus_get() is c
        pad = a.px(6)
        for i in range(first, min(last, len(self.rows))):
            r = self.rows[i]
            x, y = self._pos(i)
            if i in self.sel:
                c.create_rectangle(x, y, x + self.cw, y + self.ch, fill=p["sel"], width=0)
            if focus and i == self.cur:
                c.create_rectangle(x, y, x + self.cw - 1, y + self.ch - 1, outline=p["muted"], dash=(2, 2))
            color = p["fg"] if r.match else p["dim"]
            if self.mode == "large":
                big = a.kind_big[r.kind]
                c.create_image(x + self.cw // 2, y + a.px(32), image=big)
                c.create_text(x + self.cw // 2, y + a.px(60), text=a.elide(r.name, 2 * self.cw - a.px(50)), width=self.cw - pad,
                              font=a.f_list, fill=color, anchor="n", justify="center")
                continue
            img = a.kind_img[r.kind]
            left = pad + img.width() + a.px(3)
            c.create_image(x + pad, y + self.ch // 2, image=img, anchor="w")
            if not details:
                c.create_text(x + left, y + self.ch // 2, text=a.elide(r.name, self.cw - left - pad), font=a.f_list, fill=color, anchor="w")
                continue
            for key, cx, cw in cols:
                text = a.cell(r, key)
                if not text:
                    continue
                fill = color
                if key == "new":
                    fill = p["bad"] if r.error else p["accent"]
                if key == "size":
                    c.create_text(cx + cw - pad, y + self.ch // 2, text=text, font=a.f_list, fill=fill, anchor="e")
                else:
                    lx = left if key == "name" else pad
                    c.create_text(cx + lx, y + self.ch // 2, text=a.elide(text, cw - lx - pad), font=a.f_list, fill=fill, anchor="w")
        if details:
            self._draw_head(cols)

    def _draw_head(self, cols):
        a, p, h = self.app, self.app.pal, self.head
        hh = a.f_ui.metrics("linespace") + 10
        h.configure(bg=p["bg"], height=hh)
        h.delete("all")
        pad = a.px(6)
        for key, x, w in cols:
            text = self.titles[key] + ("" if key != self.sort else "  ▼" if self.desc else "  ▲")
            right = key == "size"
            h.create_text(x + (w - pad if right else pad), hh // 2, text=text, font=a.f_ui, fill=p["fg"], anchor="e" if right else "w")
            if x:
                h.create_line(x, 4, x, hh - 4, fill=p["line"])
        h.create_line(0, hh - 1, 10000, hh - 1, fill=p["line"])

    # --- Bedienung ----------------------------------------------------------------
    def _bar(self, what, value, unit=None):
        if what == "moveto":
            self.off = round(float(value) * self.extent)
        else:
            step = self.page if unit == "pages" else self.cw if self.per else self.ch
            self.off += int(value) * step
        self._measure()
        self.refresh()

    def _wheel(self, e):
        if e.state & 4:  # Strg + Rad ist Zoom
            return
        self._bar("scroll", -(e.delta // 120) * (1 if self.per or self.mode == "large" else 3) or (-1 if e.delta > 0 else 1), "units")

    def see(self, i):
        self._measure()
        x, y = self._pos(i)
        v, size = (x, self.cw) if self.per else (y, self.ch)
        if v < 0:
            self.off += v
        elif v + size > self.page:
            self.off += v + size - self.page
        self.refresh()

    def _click(self, e):
        self.body.focus_set()
        i = self._hit(e)
        if i is None:
            self.select(())
        elif e.state & 1:
            self.select(range(min(i, self.anchor), max(i, self.anchor) + 1), i)
        elif e.state & 4:
            self.anchor = i
            self.select(self.sel ^ {i}, i)
        else:
            self.anchor = i
            self.select({i}, i)

    def _context(self, e):
        self.body.focus_set()
        i = self._hit(e)
        if i is None:
            self.select(())
        elif i not in self.sel:
            self.anchor = i
            self.select({i}, i)
        self.on_menu(e.x_root, e.y_root)

    def _key(self, e):
        n = len(self.rows)
        if not n:
            return None
        self._measure()
        side, down = (self.per, 1) if self.per else (1, self.cols)
        page = max(1, self.page // self.ch - 1) * self.cols if not self.per else self.per * max(1, self.w // self.cw)
        if self.mode == "details":
            side = 0
        step = {"Up": -down, "Down": down, "Left": -side, "Right": side, "Prior": -page, "Next": page, "Home": -n, "End": n}.get(e.keysym)
        if step is not None:
            i = max(0, min(n - 1, self.cur + step))
            if e.state & 1:
                self.select(range(min(i, self.anchor), max(i, self.anchor) + 1), i)
            else:
                self.anchor = i
                self.select({i}, i)
            self.see(i)
            return "break"
        if e.keysym == "Return" and self.sel:
            self.on_open(self.rows[self.cur])
            return "break"
        if e.char and e.char.isprintable() and not e.state & 4:  # Anfangsbuchstaben tippen
            self._typed = (self._typed if e.time - self._typed_at < 900 else "") + e.char.casefold()
            self._typed_at = e.time
            start = self.cur + (len(self._typed) == 1)
            for k in range(n):
                i = (start + k) % n
                if self.rows[i].name.casefold().startswith(self._typed):
                    self.anchor = i
                    self.select({i}, i)
                    self.see(i)
                    break
        return None

    # --- Spaltenkoepfe ---------------------------------------------------------------
    def _on_split(self, x):
        return abs(x - self._columns()[1][1]) < 5

    def _head_press(self, e):
        self._drag = "split" if self._on_split(e.x) else e.x

    def _head_drag(self, e):
        if self._drag == "split":
            rest = sum(w for k, _x, w in self._columns() if k in ("name", "new"))
            self.split = max(0.2, min(0.8, e.x / rest))
            self.refresh()

    def _head_release(self, e):
        if self._drag != "split" and self._drag is not None:
            for key, x, w in self._columns():
                if x <= e.x < x + w and key != "new":
                    self.on_sort(key)
        self._drag = None
