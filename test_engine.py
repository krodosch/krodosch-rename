"""Tests des Kerns: python -m unittest test_engine"""
import os
import random
import tempfile
import unittest

import engine as E
from engine import Job, Options


def names(root):
    out = {}
    for d, ds, fs in os.walk(root):
        for f in fs:
            if f != E.UNDO_FILE:
                with open(os.path.join(d, f)) as h:
                    out[os.path.relpath(os.path.join(d, f), root).replace("\\", "/")] = h.read()
        for x in ds:
            out[os.path.relpath(os.path.join(d, x), root).replace("\\", "/") + "/"] = ""
    return out


def one(name, *jobs, index=0, is_dir=False):
    return E.compile_jobs(jobs)(name, is_dir, index)


class Jobs(unittest.TestCase):
    def test_case(self):
        self.assertEqual(one("ÄB c.JPG", Job("lower")), "äb c.JPG")
        self.assertEqual(one("ÄB c.JPG", Job("lower", scope="full")), "äb c.jpg")
        self.assertEqual(one("ab.jpg", Job("upper", scope="ext")), "ab.JPG")
        self.assertEqual(one("Straße.txt", Job("upper")), "STRAßE.txt")
        self.assertEqual(one("THIS IS A TEST.TXT", Job("normal")), "This Is a Test.TXT")
        self.assertEqual(one("ein_bild-über don't.txt", Job("normal")), "Ein_Bild-Über Don't.txt")

    def test_insert(self):
        for place, want in (("start", "_abcab.x"), ("end", "abcab_.x"), ("after_n", "ab_cab.x"), ("before_s", "a_bcab.x"), ("after_s", "ab_cab.x")):
            self.assertEqual(one("abcab.x", Job("insert", text="_", place=place, n=2, anchor="B")), want)
        self.assertEqual(one("abc.x", Job("insert", text="_", place="before_s", anchor="B", case=True)), "abc.x")
        self.assertEqual(one("abc.x", Job("insert", text="_", place="after_n", n=99)), "abc_.x")

    def test_remove(self):
        for place, want in (("start", "cdef.x"), ("end", "abcd.x"), ("after_n", "adef.x"), ("before_s", "adef.x"), ("after_s", "abcd.x")):
            self.assertEqual(one("abcdef.x", Job("remove", count=2, place=place, n=1, anchor="d")), want)
        self.assertEqual(one("abc.x", Job("remove", count=2, place="before_s", anchor="b")), "bc.x")

    def test_replace(self):
        self.assertEqual(one("a.b.TXT", Job("replace", text=".", repl="$1\\")), "a$1\\b.TXT")
        self.assertEqual(one("IMG_12 img.x", Job("replace", text="img", repl="f")), "f_12 f.x")
        self.assertEqual(one("IMG_12 img.x", Job("replace", text="img", repl="f", case=True)), "IMG_12 f.x")
        self.assertEqual(one("2024-05.x", Job("replace", text=r"(\d+)-(\d+)", repl="$2_${1}$$[$0]", regex=True)), "05_2024$[2024-05].x")
        self.assertEqual(one("a€b.x", Job("replace", text=r"\x{20AC}", repl="E", regex=True)), "aEb.x")
        for bad in (Job("replace", text="("), Job("replace", text="a", repl="$1")):
            bad.regex = True
            self.assertRaises(E.JobError, bad.compile)
        self.assertRaises(E.JobError, Job("replace").compile)

    def test_counter_and_order(self):
        jobs = [Job("lower"), Job("insert", text="_"), Job("counter", count=1)]
        self.assertEqual(one("Build.xml", *jobs), "0_build.xml")
        self.assertEqual(one("a.x", Job("counter", count=3, start=98), index=4), "102a.x")
        self.assertEqual(one("Ver 1.2", Job("insert", text="!", place="end"), is_dir=True), "Ver 1.2!")
        self.assertEqual(one("A.x", Job("lower", enabled=False)), "A.x")

    def test_mask(self):
        m = E.compile_mask("*.jpg; a?.txt")
        self.assertEqual([m(x) for x in ("X.JPG", "ab.txt", "abc.txt", "jpg", "a.jpg.bak")], [True, True, False, False, False])
        self.assertTrue(E.compile_mask("*.*")("ohne"))
        self.assertTrue(E.compile_mask("[a].x")("[a].x"))

    def test_xml(self):
        jobs = [Job("replace", text=' <"&ä ', repl="$1 ", regex=True, enabled=False), Job("counter", count=4, start=7, place="after_n", n=3)]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "j.xml")
            E.save_jobs(p, jobs)
            self.assertEqual(E.load_jobs(p), jobs)
            with open(p, "w") as f:
                f.write("<jobs><job kind='x'/></jobs>")
            self.assertRaises(E.JobError, E.load_jobs, p)

    def test_check(self):
        for n, want in (("a:b", "e_chars"), ("a ", "e_tail"), ("nul.txt", "e_reserved"), (" .txt", "e_empty"), ("", "e_empty"), ("x" * 256, "e_long"), (".git", ""), ("com10", "")):
            self.assertEqual(E.check_name(n, False), want, n)


class Disk(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = self.t.name

    def tearDown(self):
        self.t.cleanup()

    def make(self, *files):
        for f in files:
            p = os.path.join(self.root, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w") as h:
                h.write(f)

    def run_jobs(self, jobs, **kw):
        plans = E.make_plan(self.root, Options(**kw), jobs)
        E.execute(plans)
        return plans

    def undo(self):
        run, plans = E.find_undo(self.root)
        E.execute(plans, undo=False)
        E.finish_undo(run, plans)
        return plans

    def test_roundtrip_with_dirs(self):
        self.make("B.TXT", "Sub.One/A.TXT", "Sub.One/Deep/C.TXT", "Two/C.TXT")
        before = names(self.root)
        plans = E.make_plan(self.root, Options(recurse=True, dirs=True), [Job("lower", scope="full"), Job("insert", text="x")])
        self.assertEqual(names(self.root), before)  # Planen aendert nichts
        E.execute(plans)
        self.assertEqual(set(names(self.root)), {"xb.txt", "xsub.one/", "xsub.one/xa.txt", "xsub.one/xdeep/", "xsub.one/xdeep/xc.txt", "xtwo/", "xtwo/xc.txt"})
        self.assertEqual(E.count(plans, "done"), (4, 3))
        self.undo()
        self.assertEqual(names(self.root), before)
        self.assertIsNone(E.find_undo(self.root))
        self.assertFalse(any(E.UNDO_FILE in fs for _d, _s, fs in os.walk(self.root)))

    def test_chain_and_ring(self):
        self.make(*[f"{i}.x" for i in range(5)])
        before = names(self.root)
        # Name ist zwischendurch leer, die Endung bleibt trotzdem die Endung
        self.run_jobs([Job("replace", text=r"\d", repl="", regex=True), Job("counter", start=1, place="end")])
        self.assertEqual(names(self.root), {f"{i + 1}.x": f"{i}.x" for i in range(5)})
        self.undo()
        self.assertEqual(names(self.root), before)
        plan = E.DirPlan(self.root, [E.Item(f"{i}.x", f"{i + 1}.x", status="rename") for i in range(5)])
        E.resolve(plan)
        E.execute([plan])
        self.assertEqual(names(self.root), {f"{i + 1}.x": f"{i}.x" for i in range(5)})
        self.undo()
        plan = E.DirPlan(self.root, [E.Item(f"{i}.x", f"{(i + 1) % 5}.x", status="rename") for i in range(5)])
        E.resolve(plan)
        E.execute([plan])
        self.assertEqual(names(self.root), {f"{(i + 1) % 5}.x": f"{i}.x" for i in range(5)})
        self.undo()
        self.assertEqual(names(self.root), before)

    def test_renumber(self):
        self.make(*[f"b{i}.x" for i in range(1, 12)])
        self.run_jobs([Job("replace", text=r"\d+", repl="", regex=True), Job("counter", place="end")])
        got = names(self.root)
        self.assertEqual({got[f"b{i}.x"] for i in range(11)}, {f"b{i}.x" for i in range(1, 12)})
        self.assertEqual(got["b9.x"], "b10.x")  # natuerliche Reihenfolge

    def test_conflicts(self):
        self.make("aa.x", "ab.x", "b.y", "ac.y")
        plans = self.run_jobs([Job("remove", count=1, place="end")], mask="*.x")
        self.assertEqual(E.count(plans, "done", "error"), (2, 0))
        self.assertEqual(names(self.root), {"a.x": "aa.x", "ab.x": "ab.x", "b.y": "b.y", "ac.y": "ac.y"})
        self.make("q1.z", "q2.z")
        plan = E.DirPlan(self.root, [E.Item("q1.z", "q2.z", status="rename"), E.Item("q2.z", "B.y", status="rename")], ["b.y"])
        E.resolve(plan)
        self.assertEqual([i.status for i in plan.items], ["error", "error"])

    def test_locked_file_and_undo_keeps_rest(self):
        self.make("a.x", "b.x", "c.x")
        before = names(self.root)
        with open(os.path.join(self.root, "b.x")):
            plans = self.run_jobs([Job("upper")])
        self.assertEqual(E.count(plans, "done"), (2, 0))
        self.assertEqual(E.count(plans, "error"), (1, 0))
        with open(os.path.join(self.root, "A.x")):
            self.undo()
        self.assertEqual(sorted(names(self.root)), ["A.x", "b.x", "c.x"])
        self.undo()
        self.assertEqual(names(self.root), before)

    def test_undo_two_runs_and_crash(self):
        self.make("a.x", "s/a.x")
        before = names(self.root)
        self.run_jobs([Job("insert", text="1")], recurse=True)
        mid = names(self.root)
        self.run_jobs([Job("insert", text="2")])
        self.undo()
        self.assertEqual(names(self.root), mid)
        self.undo()
        self.assertEqual(names(self.root), before)
        # Absturz mitten im Tausch: Datei liegt unter dem Zwischennamen
        self.make("p", "q")
        E.append_undo(self.root, "9999", [E.Item("p", "q", tmp="~t1"), E.Item("q", "p", tmp="~t2")])
        os.rename(os.path.join(self.root, "p"), os.path.join(self.root, "~t1"))
        self.undo()
        # Absturz in einer Kette 1->2->3->4 nach dem ersten Schritt
        self.make("1", "2", "3")
        E.append_undo(self.root, "99999", [E.Item(str(i), str(i + 1), tmp=f"~u{i}") for i in (1, 2, 3)])
        os.rename(os.path.join(self.root, "3"), os.path.join(self.root, "4"))
        self.assertEqual(E.count(self.undo(), "error"), (0, 0))
        got = names(self.root)
        self.assertEqual([got[k] for k in "123"], ["1", "2", "3"])
        self.assertEqual((got["p"], got["q"]), ("p", "q"))

    def test_undo_file_cannot_escape(self):
        self.make("s/a.x")
        with open(os.path.join(self.root, "s", E.UNDO_FILE), "w") as f:
            f.write(E.UNDO_HEAD + "\n[1]\n..\\weg.x\ta.x\tt\t0\n")
        self.assertIsNone(E.find_undo(self.root))
        self.assertIn("s/a.x", names(self.root))

    def test_long_path(self):
        deep = "/".join(["x" * 60] * 6)
        os.makedirs(E.lp(os.path.join(self.root, deep.replace("/", "\\"))))
        with open(E.lp(os.path.join(self.root, deep.replace("/", "\\"), "a.x")), "w"):
            pass
        plans = self.run_jobs([Job("upper")], recurse=True)
        self.assertEqual(E.count(plans, "done"), (1, 0))
        import shutil
        shutil.rmtree(E.lp(os.path.join(self.root, "x" * 60)))

    def test_junction(self):
        import _winapi
        self.make("real/a.x")
        os.mkdir(os.path.join(self.root, "sel"))
        _winapi.CreateJunction(os.path.join(self.root, "real"), os.path.join(self.root, "sel", "j"))
        plans = E.make_plan(os.path.join(self.root, "sel"), Options(recurse=True), [Job("upper")])
        self.assertEqual(len(plans), 1)
        os.rmdir(os.path.join(self.root, "sel", "j"))

    def test_counter_scope(self):
        self.make("a.x", "b.x", "s/c.x", "t/d.x")
        c = [Job("counter")]
        got = [i.new for p in E.make_plan(self.root, Options(recurse=True, reset=False), c) for i in p.items]
        self.assertEqual(got, ["0a.x", "1b.x", "2c.x", "3d.x"])
        got = [i.new for p in E.make_plan(self.root, Options(recurse=True), c) for i in p.items]
        self.assertEqual(got, ["0a.x", "1b.x", "0c.x", "0d.x"])

    def test_only_selected(self):
        self.make("a.x", "b.x", "c.x", "s/d.x", "t/b.x", "s/u/e.x")
        plans = self.run_jobs([Job("counter")], recurse=True, dirs=True, only=frozenset({"b.x", "c.x", "s"}))
        self.assertEqual(E.count(plans, "done"), (4, 2))
        want = {"a.x": "a.x", "0b.x": "b.x", "1c.x": "c.x", "0s/": "", "0s/0d.x": "s/d.x", "0s/0u/": "", "0s/0u/0e.x": "s/u/e.x", "t/": "", "t/b.x": "t/b.x"}
        self.assertEqual(names(self.root), want)
        # Nicht ausgewaehlte Namen gelten als belegt
        plans = self.run_jobs([Job("remove", count=1)], only=frozenset({"0b.x"}))
        self.make("0a.x")
        plans = self.run_jobs([Job("remove", count=1)], only=frozenset({"0a.x"}))
        self.assertEqual(E.count(plans, "error"), (1, 0))

    def test_number(self):
        self.make("a1.x", "a2.x", "a3.x", "b.x", "b1.x", "a (2).y", "a7.y", "A.y")
        before = names(self.root)
        cut = Job("replace", text=r"\d$", repl="", regex=True)
        self.run_jobs([cut], number=True)
        got = names(self.root)
        self.assertEqual({k: got[k] for k in ("a.x", "a (2).x", "a (3).x", "b.x", "b (2).x", "a (2).y", "a (3).y", "A.y")},
                         {"a.x": "a1.x", "a (2).x": "a2.x", "a (3).x": "a3.x", "b.x": "b.x", "b (2).x": "b1.x", "a (2).y": "a (2).y", "a (3).y": "a7.y", "A.y": "A.y"})
        self.undo()
        self.assertEqual(names(self.root), before)

    def test_number_keeps_own(self):
        self.make("a.x", "a (2).x")
        plans = E.make_plan(self.root, Options(number=True), [Job("replace", text=" (2)", repl="")])
        self.assertEqual(E.count(plans, "same"), (2, 0))

    def test_number_many(self):
        items = [E.Item(f"f{i}.x", "g.x", status="rename") for i in range(20000)]
        plan = E.DirPlan(self.root, items)
        E.resolve(plan, True)
        self.assertEqual(len({i.new for i in items}), 20000)
        self.assertEqual(items[-1].new, "g (20000).x")

    def test_undo_file_hidden(self):
        import stat
        self.make("a.x", "b.x")
        path = os.path.join(self.root, E.UNDO_FILE)
        for _ in range(2):  # zweiter Lauf haengt an die versteckte Datei an
            self.run_jobs([Job("insert", text="1")])
            self.assertTrue(os.stat(path).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN)
        self.undo()  # ein Block bleibt uebrig: Datei wird neu geschrieben und bleibt versteckt
        self.assertTrue(os.stat(path).st_file_attributes & stat.FILE_ATTRIBUTE_HIDDEN)
        self.undo()
        self.assertEqual(sorted(os.listdir(self.root)), ["a.x", "b.x"])

    def test_random_permutations(self):
        rnd = random.Random(1)
        pool = list("abcdefgh")
        for _ in range(40):
            for f in os.listdir(self.root):
                os.remove(os.path.join(self.root, f))
            have = rnd.sample(pool, 6)
            self.make(*have)
            before = names(self.root)
            items = [E.Item(o, n, status="rename" if o != n else "same") for o in have for n in [rnd.choice(pool)]]
            plan = E.DirPlan(self.root, items)
            E.resolve(plan, number=_ % 2 == 1)
            E.execute([plan])
            want = {(i.new if i.status == "done" else i.old): i.old for i in items}
            self.assertEqual(names(self.root), want)
            self.assertFalse([i for i in items if i.status == "error" and i.error != "e_exists"])
            if any(i.status == "done" for i in items):
                self.undo()
            self.assertEqual(names(self.root), before)


if __name__ == "__main__":
    unittest.main()
