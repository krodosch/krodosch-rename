"""Kern von krodosch-rename: Auftraege, Planung, Ausfuehrung und Rueckgaengig. Ohne Oberflaeche nutzbar.

Ablauf: make_plan() liest die Ordner und berechnet alle neuen Namen samt Konflikten, ohne etwas zu aendern.
execute() fuehrt genau diesen Plan aus. Simulation und echter Lauf koennen sich dadurch nicht unterscheiden.
"""
from __future__ import annotations

import contextlib
import ctypes
import datetime
import os
import re
import stat
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

UNDO_FILE = "_krodosch_rename_undo.txt"
UNDO_HEAD = "# krodosch-rename undo 1"
PROTECTED = {UNDO_FILE, "_wildrename_undo.txt"}  # nie umbenennen, sonst geht das Rueckgaengigmachen verloren

KINDS = ("lower", "upper", "normal", "insert", "remove", "replace", "counter")
SCOPES = ("name", "full", "ext")
PLACES = ("start", "end", "after_n", "before_s", "after_s")
SORTS = ("name_az", "name_za", "date_old", "date_new")


class Cancelled(Exception):
    pass


class JobError(ValueError):
    """code ist ein Textschluessel der Oberflaeche."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code)
        self.code, self.detail = code, detail


# --- Auftraege --------------------------------------------------------------------
@dataclass
class Job:
    kind: str
    enabled: bool = True
    scope: str = "name"
    place: str = "start"
    text: str = ""      # einzufuegender bzw. gesuchter Text
    repl: str = ""      # Ersatztext
    anchor: str = ""    # Bezugstext fuer before_s / after_s
    n: int = 1          # Position fuer after_n
    count: int = 1      # Anzahl zu entfernender Zeichen bzw. Stellen des Zaehlers
    start: int = 0      # erster Wert des Zaehlers
    case: bool = False  # Gross-/Kleinschreibung beim Suchen beachten
    regex: bool = False

    def compile(self):
        """Funktion (Text, Zaehlerstand) -> Text; meldet unvollstaendige Angaben als JobError."""
        k = self.kind
        if k == "lower":
            return lambda s, _i: s.lower()
        if k == "upper":
            return lambda s, _i: upper(s)
        if k == "normal":
            return lambda s, _i: normalize(s)
        if k == "replace":
            if not self.text:
                raise JobError("need_search")
            rx, fn = compile_replace(self.text, self.repl, self.case, self.regex)
            return lambda s, _i: rx.sub(fn, s)
        if self.place in ("before_s", "after_s") and not self.anchor:
            raise JobError("need_anchor")
        find = self._finder()
        if k == "remove":
            count = self.count
            back = self.place in ("end", "before_s")

            def cut(s, _i):
                p = find(s)
                if p is None:
                    return s
                return s[:max(0, p - count)] + s[p:] if back else s[:p] + s[p + count:]
            return cut
        if k == "insert" and not self.text:
            raise JobError("need_text")

        def put(s, i):
            p = find(s)
            if p is None:
                return s
            return s[:p] + (self.text if k == "insert" else str(self.start + i).zfill(self.count)) + s[p:]
        return put

    def _finder(self):
        """Position im Text; None, wenn der Bezugstext nicht vorkommt."""
        if self.place == "start":
            return lambda _s: 0
        if self.place == "end":
            return len
        if self.place == "after_n":
            return lambda s: min(self.n, len(s))
        rx = re.compile(re.escape(self.anchor), 0 if self.case else re.IGNORECASE)
        before = self.place == "before_s"

        def pos(s):
            m = rx.search(s)
            return None if not m else m.start() if before else m.end()
        return pos


def upper(s: str) -> str:
    """Wie str.upper(), aber ohne die Laenge zu aendern (aus "ß" wird nicht "SS")."""
    return "".join(u if len(u := c.upper()) == 1 else c for c in s)


def normalize(s: str) -> str:
    """Woerter gross beginnen, einzelne Buchstaben klein lassen: "THIS IS A TEST" -> "This Is a Test"."""
    def word(m):
        w = m.group().lower()
        return w if len(w) == 1 else upper(w[0]) + w[1:]
    return re.sub(r"[^\W_]+", word, s)


def compile_replace(search: str, repl: str, case: bool, regex: bool):
    """Suchmuster und Ersetzungsfunktion. Teilausdruecke heissen $1, $2 ...; $0 ist der ganze Treffer, $$ ein Dollar."""
    flags = 0 if case else re.IGNORECASE
    if not regex:
        return re.compile(re.escape(search), flags), lambda _m: repl
    # \x{nnnn} kennt Python nicht
    pattern = re.sub(r"(?<!\\)((?:\\\\)*)\\x\{([0-9a-fA-F]{1,6})\}", lambda m: f"{m[1]}\\U{int(m[2], 16):08x}", search)
    try:
        rx = re.compile(pattern, flags)
    except (re.error, OverflowError) as e:
        raise JobError("bad_regex", str(e)) from None
    parts = []
    last = 0
    for m in re.finditer(r"\$(?:(\$)|(\d)|\{(\d+)\})", repl):
        parts.append(repl[last:m.start()])
        if m[1]:
            parts.append("$")
        else:
            g = int(m[2] or m[3])
            if g > rx.groups:
                raise JobError("bad_group", f"${g}")
            parts.append(g)
        last = m.end()
    parts.append(repl[last:])
    return rx, lambda m: "".join(p if isinstance(p, str) else m.group(p) or "" for p in parts)


def split_name(name: str, is_dir: bool):
    """Ordner haben keine Endung, auch wenn ein Punkt im Namen steht."""
    return (name, "") if is_dir else os.path.splitext(name)


def compile_jobs(jobs):
    """Alle aktiven Auftraege zu einer Funktion (Name, ist Ordner, Zaehlerstand) -> neuer Name verbinden."""
    steps = [(j.scope, j.compile()) for j in jobs if j.enabled]

    def apply(name: str, is_dir: bool = False, index: int = 0) -> str:
        # Die Trennung gilt ueber alle Auftraege, sonst wuerde aus ".jpg" (Name kurz leer) ploetzlich der Name
        stem, ext = split_name(name, is_dir)
        for scope, fn in steps:
            if scope == "full":
                stem, ext = split_name(fn(stem + ext, index), is_dir)
            elif scope == "name":
                stem = fn(stem, index)
            elif len(ext) > 1:
                new = fn(ext[1:], index)
                ext = "." + new if new else ""
        return stem + ext
    return apply


def save_jobs(path: str, jobs):
    root = ET.Element("jobs", app="krodosch-rename", version="1")
    for j in jobs:
        ET.SubElement(root, "job", {k: (str(int(v)) if isinstance(v, bool) else str(v)) for k, v in vars(j).items()})
    ET.indent(root)
    ET.ElementTree(root).write(path, encoding="utf-8", xml_declaration=True)


def load_jobs(path: str):
    try:
        root = ET.parse(path).getroot()
        if root.tag != "jobs":
            raise ValueError
        return [job_from(e.attrib) for e in root.iter("job")]
    except (ET.ParseError, ValueError, KeyError):
        raise JobError("bad_file") from None


def job_from(d) -> Job:
    j = Job(d["kind"])
    for k, default in vars(Job("lower")).items():
        if k in d and k != "kind":
            v = d[k]
            setattr(j, k, bool(int(v)) if isinstance(default, bool) else int(v) if isinstance(default, int) else str(v))
    if j.kind not in KINDS or j.scope not in SCOPES or j.place not in PLACES or min(j.n, j.count, j.start) < 0:
        raise ValueError(j.kind)
    return j


# --- Ordner lesen -------------------------------------------------------------------
@dataclass(slots=True)
class Entry:
    name: str
    is_dir: bool
    link: bool  # Verknuepfung auf einen anderen Ordner: nie hineingehen
    mtime: float
    size: int
    system: bool  # versteckte Systemdatei, z. B. desktop.ini


def lp(path: str) -> str:
    """Pfad fuer Windows-Aufrufe, auch ueber 260 Zeichen."""
    if os.name != "nt" or path.startswith("\\\\?\\"):
        return path
    path = os.path.abspath(path)
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def natural_key(s: str):
    return [(0, int(p), "") if p.isdigit() and p.isascii() else (1, 0, p) for p in re.split(r"([0-9]+)", s.casefold())]


def list_dir(path: str) -> list[Entry]:
    hidden_system = stat.FILE_ATTRIBUTE_HIDDEN | stat.FILE_ATTRIBUTE_SYSTEM
    out = []
    with os.scandir(lp(path)) as it:
        for e in it:
            try:
                st = e.stat(follow_symlinks=False)
                link = e.is_symlink() or e.is_junction()
                out.append(Entry(e.name, e.is_dir(), link, st.st_mtime, st.st_size,
                                 st.st_file_attributes & hidden_system == hidden_system))
            except OSError:  # gerade geloescht oder nicht lesbar: zaehlt nur noch als belegter Name
                out.append(Entry(e.name, False, True, 0, 0, True))
    return out


def sort_entries(entries, order: str | None):
    if order in ("name_az", "name_za"):
        return sorted(entries, key=lambda e: natural_key(e.name), reverse=order == "name_za")
    if order in ("date_old", "date_new"):
        by_name = sorted(entries, key=lambda e: natural_key(e.name))
        return sorted(by_name, key=lambda e: e.mtime, reverse=order == "date_new")
    return list(entries)


def compile_mask(mask: str):
    """Windows-Platzhalter: * und ?, mehrere mit ; getrennt. *.* trifft auch Dateien ohne Endung."""
    alts = []
    for m in mask.split(";"):
        m = m.strip()
        if m in ("*.*", "*"):
            return lambda _n: True
        if m:
            alts.append("".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in m))
    if not alts:
        return lambda _n: True
    rx = re.compile("|".join(f"(?:{a})" for a in alts), re.IGNORECASE | re.DOTALL)
    return lambda n: rx.fullmatch(n) is not None


# --- Planung ------------------------------------------------------------------------
@dataclass
class Options:
    mask: str = "*.*"
    recurse: bool = False
    dirs: bool = False
    reset: bool = True
    sort: str | None = "name_az"
    only: frozenset | None = None  # nur diese Eintraege des Startordners; None = alle
    number: bool = False  # belegte Zielnamen mit (2), (3) ... ausweichen lassen statt sie abzulehnen


@dataclass(slots=True)
class Item:
    old: str
    new: str
    is_dir: bool = False
    status: str = "same"  # same | rename | error | skip | done
    error: str = ""       # Textschluessel oder Meldung von Windows
    tmp: str = ""
    numbered: bool = False


@dataclass
class DirPlan:
    path: str
    items: list[Item] = field(default_factory=list)
    others: list[str] = field(default_factory=list)  # Namen, die liegen bleiben
    error: str = ""


def fold(name: str) -> str:
    return name.lower()


RESERVED = re.compile(r"(?i)(con|prn|aux|nul|conin\$|conout\$|com[0-9¹²³]|lpt[0-9¹²³])\s*(\..*)?")


def check_name(name: str, is_dir: bool) -> str:
    """Textschluessel des Problems oder leer."""
    if not name.strip(" .") or (not is_dir and not name.startswith(".") and not split_name(name, False)[0].strip()):
        return "e_empty"
    if re.search(r'[<>:"/\\|?*\x00-\x1f]', name):
        return "e_chars"
    if name[-1] in " .":
        return "e_tail"
    if RESERVED.fullmatch(name):
        return "e_reserved"
    if len(name.encode("utf-16-le")) > 510:
        return "e_long"
    return ""


def resolve(plan: DirPlan, number: bool = False):
    """Zielnamen pruefen: jeder darf nur einmal vorkommen und nicht von etwas belegt sein, das liegen bleibt.

    Mit number bekommt ein belegter Name eine freie Nummer. Als frei gilt nur, was weder jetzt noch nachher existiert.
    """
    active = {}
    owner: dict[str, int] = {}
    blocked = {fold(n) for n in plan.others}
    todo = []
    for i, it in enumerate(plan.items):
        if it.status == "rename":
            active[i] = it
        else:
            blocked.add(fold(it.old))
    for i, it in active.items():
        key = fold(it.new)
        if key in blocked or key in owner:
            todo.append(i)
        else:
            owner[key] = i
    if number and todo:
        taken = blocked | owner.keys() | {fold(it.old) for it in active.values()}
        following: dict[str, int] = {}  # naechste Nummer je Name, sonst wuerde es bei vielen gleichen Namen langsam
        rest = []
        for i in todo:
            it = active[i]
            stem, ext = split_name(it.new, it.is_dir)
            k = following.get(fold(it.new), 2)
            while fold(f"{stem} ({k}){ext}") in taken and f"{stem} ({k}){ext}" != it.old:
                k += 1
            following[fold(it.new)] = k + 1
            new = f"{stem} ({k}){ext}"
            if new == it.old and fold(new) not in owner:  # traegt seine Nummer schon
                it.new, it.status = new, "same"
                del active[i]
            elif new == it.old or check_name(new, it.is_dir):
                rest.append(i)
            else:
                it.new, it.numbered = new, True
                owner[fold(new)] = i
                taken.add(fold(new))
        todo = rest
    while todo:
        i = todo.pop()
        it = active.pop(i, None)
        if it is None:
            continue
        it.status, it.error = "error", "e_exists"
        # Die Datei behaelt ihren Namen; wer genau den haben wollte, scheitert jetzt auch
        j = owner.get(fold(it.old))
        if j is not None and j != i:
            todo.append(j)


def plan_dir(path, entries, opts: Options, apply, match, index: int, dir_index: int, only=None) -> DirPlan:
    plan = DirPlan(path)
    for e in sort_entries(entries, opts.sort):
        take = not e.system and e.name.lower() not in PROTECTED and (opts.dirs if e.is_dir else match(e.name))
        if not take or (only is not None and e.name not in only):
            plan.others.append(e.name)
            continue
        new = apply(e.name, e.is_dir, dir_index if e.is_dir else index)
        if e.is_dir:
            dir_index += 1
        else:
            index += 1
        it = Item(e.name, new, e.is_dir)
        if new != e.name:
            it.error = check_name(new, e.is_dir)
            # ".jpg" aus "bild.jpg": der eigentliche Name ist verschwunden
            if not it.error and not e.is_dir and new.startswith(".") and not e.name.startswith(".") and split_name(e.name, False)[1].lower() == new.lower():
                it.error = "e_empty"
            it.status = "error" if it.error else "rename"
        plan.items.append(it)
    resolve(plan, opts.number)
    return plan


def make_plan(root: str, opts: Options, jobs, progress=None, cancelled=lambda: False) -> list[DirPlan]:
    """Plaene in der Reihenfolge der Bearbeitung: erst der Ordner selbst, dann in die Tiefe."""
    apply, match = compile_jobs(jobs), compile_mask(opts.mask)
    plans, stack, seen = [], [root], 0
    index = dir_index = 0
    while stack:
        if cancelled():
            raise Cancelled
        path = stack.pop()
        try:
            entries = list_dir(path)
        except OSError as e:
            if path == root:
                raise
            plans.append(DirPlan(path, error=e.strerror or str(e)))
            continue
        if opts.reset:
            index = dir_index = 0
        plan = plan_dir(path, entries, opts, apply, match, index, dir_index, opts.only if path == root else None)
        for it in plan.items:
            if it.is_dir:
                dir_index += 1
            else:
                index += 1
        plans.append(plan)
        seen += len(entries)
        if progress:
            progress(seen)
        if opts.recurse:
            subs = [e for e in entries if e.is_dir and not e.link and not e.system
                    and (path != root or opts.only is None or e.name in opts.only)]
            stack.extend(os.path.join(path, e.name) for e in reversed(sort_entries(subs, opts.sort or "name_az")))
    return plans


def count(plans, *status) -> tuple[int, int]:
    """(Dateien, Ordner) mit diesem Zustand."""
    f = d = 0
    for p in plans:
        for it in p.items:
            if it.status in status:
                if it.is_dir:
                    d += 1
                else:
                    f += 1
    return f, d


# --- Ausfuehrung --------------------------------------------------------------------
_last_run = datetime.datetime.min


def new_run_id() -> str:
    """Zeitstempel, auch bei zwei Laeufen im selben Uhrentakt eindeutig und aufsteigend."""
    global _last_run
    _last_run = max(datetime.datetime.now(), _last_run + datetime.timedelta(microseconds=1))
    return _last_run.isoformat(timespec="microseconds")


def execute(plans, run_id: str = "", undo: bool = True, progress=None, cancelled=lambda: False):
    """Plan ausfuehren. Unterordner zuerst, damit die geplanten Pfade bis zum Schluss stimmen."""
    run_id = run_id or new_run_id()
    done = 0
    for plan in reversed(plans):
        items = [it for it in plan.items if it.status == "rename"]
        if not items:
            continue
        if cancelled():
            break
        for i, it in enumerate(items):
            it.tmp = f"~krr{re.sub(r'[^0-9]', '', run_id)}-{i}.tmp"
        if undo:
            # Vor der ersten Aenderung schreiben: so ist auch nach einem Absturz alles umkehrbar
            try:
                before = append_undo(plan.path, run_id, items)
            except OSError:
                for it in items:
                    it.status, it.error = "error", "e_undo"
                continue
        for _ in _rename_all(plan.path, items, cancelled):
            done += 1
            if progress and done % 50 == 0:
                progress(done)
        if undo:
            ok = [it for it in items if it.status == "done"]
            if len(ok) < len(items):
                with contextlib.suppress(OSError):
                    restore_undo(plan.path, before)
                    if ok:
                        append_undo(plan.path, run_id, ok)
    if progress:
        progress(done)


def _rename_all(folder: str, items, cancelled):
    """Ketten (1->2, 2->3) von hinten aufrollen; nur bei Ringen (a<->b) ist ein Zwischenname noetig."""
    base = lp(folder)
    pending = {fold(it.old): it for it in items}

    def move(src, dst):
        os.rename(os.path.join(base, src), os.path.join(base, dst))  # ueberschreibt unter Windows nie

    for first in items:
        if fold(first.old) not in pending or pending[fold(first.old)] is not first:
            continue
        if cancelled():
            return
        chain, ring = [first], False
        while True:
            nxt = pending.get(fold(chain[-1].new))
            if nxt is None or nxt is chain[-1]:
                break
            if nxt is first:
                ring = True
                break
            chain.append(nxt)
        for it in chain:
            del pending[fold(it.old)]
        parked = False
        if ring:
            try:
                move(first.old, first.tmp)
                parked = True
            except OSError as e:
                for it in chain:
                    it.status, it.error = "error", e.strerror or str(e)
                    yield it
                continue
        for it in reversed(chain):
            try:
                move(it.tmp if it is first and parked else it.old, it.new)
                it.status = "done"
            except OSError as e:
                it.status, it.error = "error", e.strerror or str(e)
                if it is first and parked:  # nicht unter dem Zwischennamen liegen lassen
                    with contextlib.suppress(OSError):
                        move(it.tmp, it.old)
            yield it


# --- Rueckgaengig ---------------------------------------------------------------------
def append_undo(folder: str, run_id: str, items):
    """Block anhaengen; liefert den vorherigen Inhalt (None = Datei gab es nicht)."""
    path = os.path.join(lp(folder), UNDO_FILE)
    try:
        with open(path, encoding="utf-8", newline="") as f:
            before = f.read()
    except FileNotFoundError:
        before = None
    lines = [] if before else [UNDO_HEAD]
    lines.append(f"[{run_id}]")
    lines += [f"{it.old}\t{it.new}\t{it.tmp}\t{int(it.is_dir)}" for it in items]
    with open(path, "a", encoding="utf-8", newline="", errors="surrogatepass") as f:
        f.write("\n".join(lines) + "\n")
        f.flush()
        os.fsync(f.fileno())
    hide(path)
    return before


def hide(path: str):
    """Die Undo-Datei soll im Explorer nicht stoeren. Klappt es nicht (z. B. auf manchen Netzlaufwerken), bleibt sie sichtbar."""
    if os.name == "nt":
        kernel = ctypes.windll.kernel32
        kernel.GetFileAttributesW.restype = ctypes.c_uint32
        attrs = kernel.GetFileAttributesW(ctypes.c_wchar_p(path))
        if attrs != 0xFFFFFFFF:
            kernel.SetFileAttributesW(ctypes.c_wchar_p(path), ctypes.c_uint32(attrs | stat.FILE_ATTRIBUTE_HIDDEN))


def restore_undo(folder: str, content: str | None):
    path = os.path.join(lp(folder), UNDO_FILE)
    if content is None:
        os.remove(path)
    else:
        tmp = path + ".new"
        with open(tmp, "w", encoding="utf-8", newline="", errors="surrogatepass") as f:
            f.write(content)
        os.replace(tmp, path)
        hide(path)


def read_undo(folder: str) -> list[tuple[str, list[list[str]]]]:
    runs = []
    with open(os.path.join(lp(folder), UNDO_FILE), encoding="utf-8", errors="surrogatepass", newline="") as f:
        if f.readline().rstrip("\n") != UNDO_HEAD:
            return []
        for line in f.read().split("\n"):
            parts = line.split("\t")
            if len(parts) == 4 and runs:
                # Nur Namen, keine Pfade: eine fremde Datei darf nichts ausserhalb des Ordners verschieben
                if not any(re.search(r"[\\/:]", p) or p in ("", ".", "..") for p in parts[:3]):
                    runs[-1][1].append(parts)
            elif line.startswith("[") and line.endswith("]"):
                runs.append((line[1:-1], []))
    return [r for r in runs if r[1]]


def find_undo(root: str, progress=None, cancelled=lambda: False):
    """Juengster Lauf in diesem Ordner und darunter: (Kennung, Plaene) oder None."""
    found, stack, seen = [], [root], 0
    while stack:
        if cancelled():
            raise Cancelled
        path = stack.pop()
        try:
            entries = list_dir(path)
        except OSError:
            continue
        seen += len(entries)
        if progress:
            progress(seen)
        if any(e.name == UNDO_FILE for e in entries):
            with contextlib.suppress(OSError, UnicodeError):
                runs = read_undo(path)
                if runs:
                    found.append((path, runs, {fold(e.name): e.name for e in entries}))
        stack.extend(os.path.join(path, e.name) for e in entries if e.is_dir and not e.link and not e.system)
    if not found:
        return None
    run_id = max(r for _p, runs, _n in found for r, _i in runs)
    plans = []
    for path, runs, names in found:
        rows = [row for r, items in runs if r == run_id for row in items]
        if not any(r == run_id for r, _i in runs):
            continue
        plan = DirPlan(path)
        news = {fold(row[1]) for row in rows}
        for old, new, tmp, is_dir in rows:
            now = names.get(fold(tmp))  # liegt noch unter dem Zwischennamen: Absturz mitten im Tausch
            if now is None:
                if fold(old) in names and fold(old) not in news:
                    continue  # wurde nie umbenannt
                now = names.get(fold(new))
                if now != new:
                    now = None
            if now is None:
                if old not in names.values():
                    plan.items.append(Item(new, old, is_dir == "1", "error", "e_gone"))
                continue
            plan.items.append(Item(now, old, is_dir == "1", "rename"))
        mine = {fold(it.old) for it in plan.items if it.status == "rename"}
        plan.others = [n for k, n in names.items() if k not in mine]
        resolve(plan)
        plans.append(plan)
    return run_id, plans


def finish_undo(run_id: str, plans):
    """Erledigte Eintraege aus den Undo-Dateien streichen; was scheiterte, bleibt fuer einen neuen Versuch stehen."""
    for plan in plans:
        with contextlib.suppress(OSError):
            path = plan_path_now(plan, plans)
            left = {it.new for it in plan.items if it.status != "done" and it.error != "e_gone"}
            out = []
            for r, rows in read_undo(path):
                if r == run_id:
                    rows = [row for row in rows if row[0] in left]
                if rows:
                    out += [f"[{r}]"] + ["\t".join(row) for row in rows]
            restore_undo(path, "\n".join([UNDO_HEAD, *out]) + "\n" if out else None)


def plan_path_now(plan, plans) -> str:
    """Pfad des Ordners, nachdem auch seine uebergeordneten Ordner umbenannt wurden."""
    renamed = {os.path.join(p.path, it.old): it.new for p in plans for it in p.items if it.is_dir and it.status == "done"}
    parts, path = [], plan.path
    while True:
        head, tail = os.path.split(path)
        if not tail:
            return os.path.join(path, *reversed(parts))
        parts.append(renamed.get(path, tail))
        path = head
