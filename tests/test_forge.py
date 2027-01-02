"""Each defect audit.py reports is built here on purpose, a clean model passes, and a project's settings are read (no Blender needed)."""
import ast
import base64
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

import audit  # noqa: E402
import common  # noqa: E402
import compare  # noqa: E402
import joints  # noqa: E402
import lod  # noqa: E402
import page  # noqa: E402
import slivers  # noqa: E402
import words  # noqa: E402


def box(x, y, z, sx, sy, sz):
    """A closed box standing on z, faces outwards: (points, faces)."""
    return [(x + sx * (i >> 2 & 1), y + sy * (i >> 1 & 1), z + sz * (i & 1)) for i in range(8)], [tuple(reversed(f)) for f in (
        (0, 4, 6, 2), (1, 3, 7, 5), (0, 1, 5, 4), (2, 6, 7, 3), (0, 2, 3, 1), (4, 5, 7, 6))]


class Forge(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def obj(self, *solids, name="a.obj", uv=True):
        lines, n = ["vt 0 0", "vt 1 0", "vt 1 1", "vt 0 1"], 1
        for points, faces in solids:
            lines += [f"v {y} {z} {x}" for x, y, z in points]       # the game turns (a, b, c) into (c, a, b)
            lines += ["f " + " ".join(f"{n + i}/{k + 1}" if uv else str(n + i) for k, i in enumerate(f)) for f in faces]
            n += len(points)
        path = Path(self.folder.name) / name
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def errors(self, *solids, **how):
        return audit.audit(self.obj(*solids), **how)[1]

    def test_clean(self):
        info, errors, warnings = audit.audit(self.obj(box(0, 0, 0, 1, 1, 1), box(.2, .2, .9, .3, .3, .5)), size=(1, 1, 1.4))
        self.assertEqual((errors, warnings), ([], []))
        self.assertEqual((info["tris"], info["pieces"], info["closed"]), (24, 2, 2))

    def test_loose_piece(self):
        self.assertIn("touches nothing", self.errors(box(0, 0, 0, 1, 1, 1), box(0, 0, 1.05, 1, 1, .1))[0])
        self.assertEqual(self.errors(box(0, 0, 0, 1, 1, 1), box(0, 0, 1.05, 1, 1, .1), floats=False), [])

    def test_long_plank_across_a_post_is_held(self):
        """Seen on 24/12: points spread over the faces missed contacts between big faces; only the exact distance tells."""
        self.assertEqual(self.errors(box(0, 0, 0, .01, .01, 2), box(-6, .004, 1, 12, .002, .4)), [])

    def test_on_the_ground_is_held(self):
        self.assertEqual(self.errors(box(0, 0, -.3, 1, 1, 1), box(3, 0, 0, .2, .2, .2)), [])

    def test_same_plane_twice(self):
        self.assertIn("flickers", self.errors(box(0, 0, 0, 1, 1, 1), box(.5, .2, .5, .5, .3, .3))[0])

    def test_same_plane_inside_another_solid_is_not_seen(self):
        self.assertEqual(self.errors(box(0, 0, 0, 1, 1, 1), box(.5, .2, .5, .5, .3, .3), box(.9, -.1, .4, .5, .8, .5)), [])

    def test_inside_out(self):
        points, faces = box(0, 0, 0, 1, 1, 1)
        self.assertIn("inside out", self.errors((points, [f[::-1] for f in faces]))[0])

    def test_flat_straw_is_not_inside_out(self):
        """The loose straws of prop_hay_bales: two faces back to back, their rounded corners give a volume a hair under zero."""
        a, b, c, d = (-1.4748, -.2929, .2826), (-1.4773, -.2863, .2826), (-1.4914, -.3256, .3218), (-1.4889, -.3321, .3218)
        self.assertEqual(self.errors(box(-1.47, -.3, 0, 1, 1, .6), ([a, b, c, d], [(0, 1, 2, 3), (1, 0, 3, 2)]), floats=False), [])

    def test_size(self):
        self.assertIn("meant", self.errors(box(0, 0, 0, 1, 1, 1), size=(1, 1, 2))[0])

    def test_no_texture_coordinates(self):
        self.assertIn("texture coordinates", audit.audit(self.obj(box(0, 0, 0, 1, 1, 1), uv=False))[1][0])

    def test_invisible_wall(self):
        drawn, solid = self.obj(box(0, 0, 0, 1, 1, 1)), self.obj(box(0, 0, 0, 1, 1, 3), name="a_col.obj")
        self.assertIn("invisible wall", audit.audit(drawn, solid)[2][0])

    def solid(self, *box_):
        return audit.Mesh(self.obj(box(*box_))).p

    def test_attached(self):
        """A handle 5 mm off its can: an error when the recipe says what it is on, a warning when it does not."""
        can, handle = self.solid(0, 0, 0, 1, 1, 1), self.solid(.3, .3, 1.005, .3, .1, .1)
        said = audit.attachments([("can", (), can), ("handle", ("can",), handle)])
        self.assertEqual((len(said[0]), said[1]), (1, []))
        self.assertIn("handle stands 5.0 mm off can", said[0][0])
        errors, warnings = audit.attachments([("can", [], can), ("handle", [], handle)])
        self.assertEqual(errors, [])
        self.assertIn("handle stands 5.0 mm off can", warnings[0])

    def test_attached_far_or_to_nothing(self):
        can = self.solid(0, 0, 0, 1, 1, 1)
        self.assertIn("500.0 mm off can", audit.attachments([("can", (), can), ("lid", ("can",), self.solid(0, 0, 1.5, 1, 1, .1))])[0][0])
        self.assertIn("no part has that name", audit.attachments([("can", (), can), ("lid", ("cna",), can)])[0][0])
        self.assertIn("20.0 mm off ground", audit.attachments([("can", ("ground",), self.solid(0, 0, .02, 1, 1, 1))])[0][0])

    def test_attached_through_its_own_part_or_buried(self):
        """A ring on a neck on a can: both are the same part, only the neck touches. A piece wholly inside another holds."""
        can, neck, ring = self.solid(0, 0, 0, 1, 1, 1), self.solid(.4, .4, 1, .1, .1, .2), self.solid(.35, .35, 1.2, .2, .2, .1)
        self.assertEqual(audit.attachments([("can", (), can), ("neck", ("can",), neck), ("neck", ("can",), ring)]), ([], []))
        self.assertEqual(audit.attachments([("can", (), can), ("core", ("can",), self.solid(.4, .4, .4, .1, .1, .1))]), ([], []))

    def picture(self, *boxes, size=(400, 600), ground=(240, 240, 240)):
        im = Image.new("RGB", size, ground)
        for b in boxes:
            ImageDraw.Draw(im).rectangle(b, fill=(60, 90, 50))
        return im

    def test_compared_with_itself(self):
        mesh = audit.Mesh(self.obj(box(-.5, 0, 0, 1, .5, 2)))
        match, said, *_ = compare.against(mesh, "right", self.picture((100, 100, 299, 499)))
        self.assertGreater(match, .98)
        self.assertEqual(said, [])

    def test_what_differs_is_measured(self):
        """The reference has a 20 cm chimney in front that the model lacks: said in the model's own metres, from either side."""
        mesh = audit.Mesh(self.obj(box(-.5, 0, 0, 1, .5, 1.6), box(-.5, 0, 1.6, .2, .5, .4)))
        for view, chimney in (("right", (260, 100, 299, 180)), ("left", (100, 100, 139, 180))):
            match, said, *_ = compare.against(mesh, view, self.picture((100, 180, 299, 499), chimney))
            self.assertLess(match, .95)
            missing = next(s for s in said if s.startswith("missing"))
            self.assertRegex(missing, r"x 0\.(29|30|31)\d to 0\.(49|50|51)\d, z 1\.[56]\d+ to (1\.99|2\.00)")

    def test_width(self):
        mesh = audit.Mesh(self.obj(box(-.5, 0, 0, 1, .5, 2)))
        self.assertRegex(compare.against(mesh, "right", self.picture((75, 100, 324, 499)))[1][0], r"model is 100\.\d cm across, the reference 125\.\d cm")

    def test_unusable_reference(self):
        noisy = Image.fromarray(np.random.default_rng(0).integers(0, 255, (200, 200, 3), np.uint8))
        for im in (noisy, self.picture()):
            with self.assertRaises(compare.Unusable):
                compare.cut_out(im)

    def test_inside(self):
        """A panel 5 cm lower than on the picture, then none at all: the outline sees nothing, the lines inside say where and how far."""
        def model(z):
            return audit.Mesh(self.obj(box(-.5, 0, 0, 1, .5, 2), *([box(-.25, -.05, z, .5, .1, .5)] if z else [])))
        im = self.picture((100, 100, 299, 499))
        ImageDraw.Draw(im).rectangle((150, 200, 249, 299), fill=(130, 160, 120))         # 50 cm wide, from 1 m to 1.5 m
        for z, wanted in ((1, None), (.95, r"x -0\.2\d+ to 0\.2\d+, z 0\.9\d+ to 1\.4\d+ would .* x [+-]0\.0[01]\d, z \+0\.0[45]\d"), (0, r"the model lacks: x -0\.2\d+ to 0\.2\d+, z (0\.99|1\.0)\d* to 1\.(49|50)")):
            match, said, _, _, alike, within, *_ = compare.against(model(z), "right", im)
            self.assertGreater(match, .98)
            self.assertEqual(said, [])
            if wanted:
                self.assertRegex(" / ".join(within), wanted)
            else:
                self.assertEqual(within, [])
                self.assertGreater(alike, .7)

    def test_colours(self):
        """A lid that should be red is found where it is; a darker lamp over the whole picture is told apart and costs nothing."""
        mesh = audit.Mesh(self.obj(box(-.5, 0, 0, 1, .5, 2)))
        im = self.picture((100, 100, 299, 499))
        even = Image.new("RGBA", (400, 600))
        ImageDraw.Draw(even).rectangle((100, 100, 299, 499), fill=(60, 90, 50, 255))
        near, said, _ = compare.against(mesh, "right", im, even)[7]
        self.assertGreater(near, .98)
        self.assertEqual(said, [])
        red = im.copy()
        ImageDraw.Draw(red).rectangle((100, 100, 299, 179), fill=(140, 42, 32))          # from 1.6 m up
        less, said, _ = compare.against(mesh, "right", red, even)[7]
        self.assertLess(less, near - .1)
        self.assertEqual(len(said), 1)
        self.assertRegex(said[0], r"x -0\.4\d+ to 0\.4\d+, z 1\.[56]\d+ to 1\.9\d+ the model is 3c5a32, the reference 8c2a20: redder")
        dark = Image.eval(im, lambda v: v if v == 240 else round(v * .7))
        lamp, said, _ = compare.against(mesh, "right", dark, even)[7]
        self.assertGreater(lamp, .93)
        self.assertIn("the whole reference is darker than the model", said[-1])
        self.assertIsNone(compare.against(mesh, "right", im)[7])                         # `look` has no colours

    def test_colours_between_tries(self):
        def best(*tries):
            return compare.verdict([dict(scores=dict(front=f), inside={}, bad=False, **({"colours": dict(front=c)} if c else {})) for f, c in tries])
        self.assertEqual(best((.95, .70), (.95, .80)), (1, ""))
        self.assertEqual(best((.95, .80), (.95, .70)), (0, "no real gain"))
        self.assertEqual(best((.95, .70), (.90, .99))[0], 0)                             # the right colour does not pay for a spoilt shape
        self.assertEqual(best((.95, None), (.95, .60)), (1, ""))                         # the first one made takes over from the shape
        self.assertEqual(best((.95, .60), (.95, None)), (0, "no real gain"))

    def test_the_best_try(self):
        def best(*tries):
            return compare.verdict([dict(scores=dict(front=f, right=r), inside={}, bad=bad) for f, r, bad in tries])
        self.assertEqual(best((.90, .90, False), (.92, .90, False)), (1, ""))
        kept, why = best((.90, .90, False), (.99, .88, False))                          # the front is better, the side is spoilt
        self.assertEqual((kept, why), (0, "worse: right 90.0% -> 88.0%"))
        self.assertEqual(best((.90, .90, False), (.99, .99, True)), (0, "it has an error"))
        self.assertEqual(best((.90, .90, True)), (None, "it has an error"))
        self.assertEqual(best((.90, .90, False), (.92, .898, False), (.94, .896, False))[0], 1)      # small losses do not add up

    def test_tries_and_back(self):
        root = Path(self.folder.name)
        recipe, picture = root / "can.py", root / "can.front.png"
        picture.write_bytes(b"one")

        class Project:
            work = root / ".forge"

        def look(text, score, **how):
            recipe.write_text(text, encoding="utf-8")
            tries = compare.Tries(Project.work, "can", [picture], **how)
            n = tries.add(recipe, dict(front=score), False)
            return n, " / ".join(tries.said(n, "can"))
        self.assertIn("no try to go back to", compare.back(Project, "can", "can", recipe))
        self.assertEqual(look("a", .90)[0], 1)
        self.assertIn("try 2 is the best so far / go on", look("b", .95)[1])
        self.assertEqual(look("b", .95)[0], 2)                                          # the same recipe is the same try
        self.assertIn("try 2 stays the best (worse: front 95.0% -> 80.0%): `back can`", look("c", .80)[1])
        self.assertIn("is try 2 again", compare.back(Project, "can", "can", recipe))
        self.assertEqual(recipe.read_text(encoding="utf-8"), "b")
        self.assertIn("is try 1 again", compare.back(Project, "can", "can", recipe, 1))
        self.assertIn("FAIL", compare.back(Project, "can", "can", recipe, 9))
        self.assertIn("go on from there", look("d", .81)[1])
        self.assertIn("stop here", look("e", .82)[1])
        self.assertEqual(look("f", .82, fresh=True)[0], 1)
        self.assertTrue((Project.work / "tries/can.before/2.py").exists())
        picture.write_bytes(b"two")                                                     # another picture: the old scores mean nothing
        self.assertEqual(look("g", .50)[0], 1)

    def test_references(self):
        root = Path(self.folder.name)
        (root / "a/ref").mkdir(parents=True)
        (root / "b/ref").mkdir(parents=True)
        for n in ("a/ref/can.left.png", "b/ref/can.left.png", "a/ref/can.photo.jpg", "a/ref/can.txt", "a/ref/cannon.left.png"):
            (root / n).write_bytes(b"")
        self.assertEqual(compare.references([root / "a", root / "b"], "can"), [("left", root / "b/ref/can.left.png"), ("photo", root / "a/ref/can.photo.jpg")])

    def test_variants(self):
        source = Path(self.folder.name) / "can.py"
        source.write_text('SIZE = (1, 1, 1)\nVARIANTS = {"red": dict(colour="ff0000", SIZE=(2, 1, 1)), "odd": dict(colr="0")}\ndef make(f, colour="0"):\n    pass')
        module = common.load(source)
        self.assertEqual(common.variant(module, "can"), ({}, {"SIZE": (1, 1, 1)}))
        self.assertEqual(common.variant(module, "can", "red"), ({"colour": "ff0000"}, {"SIZE": (2, 1, 1)}))
        for which in ("odd", "blue"):
            with self.assertRaises(SystemExit):
                common.variant(module, "can", which)

    def test_two_models_of_one_name(self):
        """box:red and box_red write the same files: refused both ways, capitals or not. The project's recipe wins over an example's variant."""
        root = Path(self.folder.name).resolve()
        (root / "a.sbproj").write_text("{}")
        (root / "forge").mkdir()
        for name, text in (("box", 'VARIANTS = {"red": {}, "Blue": {}, "sand": {}}'), ("box_red", ""), ("box_blue", ""), ("broken_red", "("), ("barrel_old", "")):
            (root / f"forge/{name}.py").write_text(text)
        project = common.Project(root)
        for name, other in (("box:red", "box_red"), ("box_red", "box:red"), ("box:Blue", "box_blue"), ("box_blue", "box:Blue"), ("barrel:old", "barrel_old")):
            with self.assertRaisesRegex(SystemExit, f"{other} writes the same model"):
                project.alone(name)
        for name in ("box", "box:sand", "barrel_old", "barrel", "jerrycan:red", "nothing"):
            project.alone(name)
        examples = common.Project()
        for name, path in examples.recipes().items():
            for which in ("", *common.variant_names(path)):
                examples.alone(f"{name}:{which}" if which else name)

    def test_rules(self):
        """Kept in order, one line each, the project's own after those of every project."""
        root = Path(self.folder.name).resolve()
        (root / "a.sbproj").write_text("{}")
        project = common.Project(root)
        everywhere, here = root / "all.md", root / "forge/RULES.md"
        project.rule_files = lambda: [everywhere, here]
        project.add_rule("handles\n are round")
        project.add_rule("no moss", here=True)
        project.add_rule("bolts have a head")
        self.assertEqual([r.split(" (")[0] for r in project.rules()], ["- handles are round", "- bolts have a head", "- no moss"])

    def test_markings(self):
        """A marking beside the model is an error; one half off, hidden or too small is a warning; a good one is silent."""
        errors, warnings = audit.markings([("GOOD", 1.0, 0.0, 30), ("LOST", .1, 0.0, 30), ("OFF", .7, 0.0, 30), ("BEHIND", 1.0, .5, 30), ("TINY", 1.0, 0.0, 6)])
        self.assertEqual([len(errors), len(warnings)], [1, 3])
        self.assertIn("LOST", errors[0])
        for name, line in zip(("OFF", "BEHIND", "TINY"), warnings):
            self.assertIn(name, line)

    def test_planned_parts(self):
        """The list written first: a forgotten part is an error; a wrong count, size, place, colour or an extra part is a warning."""
        def solid(*b):
            p, f = box(*b)
            return np.array([[p[i] for i in t] for q in f for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))], float)
        made = [("body", None, "paint", "4a5238"), ("foot", None, "steel", None), ("foot", None, "steel", None)]
        shapes = [solid(-.5, -.5, .1, 1, 1, 1), solid(-.5, -.05, 0, .1, .1, .1), solid(.4, -.05, 0, .1, .1, .1)]
        body, foot = ("body", 1, (1, 1, 1), (0, 0, .6), "4a5238", "paint"), ("foot", 2, (.1, .1, .1), (0, 0, .05), None, "steel")
        self.assertEqual(audit.planned([body, foot], made, shapes), ([], []))
        self.assertEqual(audit.planned(None, made, shapes), ([], []))
        self.assertIn("no handle", audit.planned([body, foot, ("handle", 1, None, None, None, None)], made, shapes)[0][0])
        for rows, word in (([body], "foot was built"), ([body, ("foot", 4, *foot[2:])], "2 foot, 4 planned"), ([("body", 1, (1, 1, 2), *body[3:]), foot], "size"),
                           ([("body", 1, body[2], (0, 0, 1.2), *body[4:]), foot], "middle"), ([(*body[:4], "ffffff", "paint"), foot], "colour"),
                           ([(*body[:5], "wood"), foot], "wood planned")):
            errors, warnings = audit.planned(rows, made, shapes)
            self.assertEqual((errors, len(warnings)), ([], 1), rows)
            self.assertIn(word, warnings[0])
        self.assertEqual(audit.planned([(*body[:4], "ffffff", "paint"), foot], made, shapes, colours=False), ([], []))

    def test_recipes(self):
        """Each example says its size, its budget and what it is, which `make` checks the model against."""
        project = common.Project()
        for name, path in project.recipes().items():
            module = project.recipe(name)[1]      # stops on a surface s&box does not know
            for which in getattr(module, "VARIANTS", {}):
                common.variant(module, name, which)
            tree = ast.parse(path.read_text(encoding="utf-8"))
            names = {t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets} | {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
            self.assertTrue(ast.get_docstring(tree) and {"TRIS", "make"} <= names and names & {"SIZE", "WEARS"}, path.name)

    def test_project(self):
        """Found from a folder inside it; its settings, its own recipes and its own surfaces count."""
        root = Path(self.folder.name).resolve()
        (root / "a.sbproj").write_text("{}")
        (root / "forge.json").write_text('{"folder": "models/things", "prefix": "prop_", "material": "own.vmat"}')
        for sub in ("Code/Deep", "forge", "Assets/surfaces"):
            (root / sub).mkdir(parents=True)
        (root / "Assets/surfaces/snow.surface").write_text("{}")
        (root / "forge/jerrycan.py").write_text('SURFACE = "snow"')
        (root / "forge/bad.py").write_text('SURFACE = "snwo"')
        project = common.Project.find(root / "Code/Deep")
        self.assertEqual((project.root, project.folder, project.material), (root, "models/things", root / "own.vmat"))
        self.assertEqual(project.recipe("prop_jerrycan")[0], root / "forge/jerrycan.py")
        with self.assertRaises(SystemExit):
            project.recipe("bad")
        (root / "forge.json").write_text('{"foldr": "models/things"}')
        with self.assertRaises(SystemExit):
            common.Project(root)

    def test_tripo(self):
        """Nobody asked, yes, no, forgotten; a broken file counts as nobody asked, and what else it holds stays."""
        file = Path(self.folder.name) / "me.json"
        self.assertIsNone(common.tripo(file=file))
        self.assertFalse(file.exists())
        file.write_text('{"other": 1}')
        for answer, after in (("yes", "yes"), ("no", "no"), ("forget", None)):
            self.assertEqual((common.tripo(answer, file), common.tripo(file=file)), (after, after))
        self.assertEqual(file.read_text().split(), ["{", '"other":', "1", "}"])
        file.write_text("{broken")
        self.assertIsNone(common.tripo(file=file))

    def test_tripo_model(self):
        """H3.5 unless the person chose; a choice is also a yes, outlives a no, and is forgotten with the rest; an unknown one does not count."""
        file = Path(self.folder.name) / "me.json"
        self.assertEqual(common.tripo_model(file), "h3.5")
        self.assertEqual((common.tripo("h3.1", file), common.tripo_model(file)), ("yes", "h3.1"))
        self.assertEqual((common.tripo("no", file), common.tripo_model(file)), ("no", "h3.1"))
        self.assertEqual((common.tripo("forget", file), common.tripo_model(file)), (None, "h3.5"))
        file.write_text('{"tripo_model": "h9"}')
        self.assertEqual(common.tripo_model(file), "h3.5")

    def test_skintokens(self):
        """A folder, no, forgotten; the answer about Tripo beside it stays."""
        file = Path(self.folder.name) / "me.json"
        common.tripo("yes", file)
        self.assertIsNone(common.skintokens(file=file))
        for answer, folder, after in (("yes", "D:/my tools", "D:/my tools"), ("no", None, "no"), ("forget", None, None)):
            self.assertEqual((common.skintokens(answer, folder, file), common.skintokens(file=file)), (after, after))
        self.assertEqual(common.tripo(file=file), "yes")

    def test_help(self):
        """A topic, a function, a mistyped one, a word of the guide; and every topic the guide sends to exists."""
        self.assertIn("f.toggle(", words.explain("moving"))
        self.assertTrue(words.explain("f.bevel").startswith("solid.bevel(width, segs=2"))
        self.assertIn("solid.bevel(", words.explain("bevle"))
        self.assertIn("f.mark(", words.explain("logo"))
        self.assertIn("nothing about", words.explain("zzzzz"))
        said = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        for topic in words.topics():
            self.assertIn(f"| `{topic}` |", said)

    def test_guide_names_real_functions(self):
        """What the guide writes f.something exists."""
        known = set(words.functions()) | {"random", "math"}
        for path in [ROOT / "AGENTS.md", *(ROOT / "guide").glob("*.md")]:
            for name in re.findall(r"\bf\.(\w+)", path.read_text(encoding="utf-8")):
                self.assertIn(name, known, path.name)

    def test_page(self):
        """One file: the model and its collision are in it, nothing is left blank or fetched, and a name cannot close the script."""
        points, faces = box(0, 0, 0, 1, 2, 3)
        self.obj((points, faces))
        path = Path(self.folder.name) / "a.obj"
        path.write_text(path.read_text() + "\nvn 0 0 1" * 8, encoding="utf-8")
        self.obj((points, faces), name="a_col.obj")
        triangles = np.array([[points[f[i]] for i in t] for f in faces for t in ((0, 1, 2), (0, 2, 3))], float)
        page.write(path.with_suffix(".html"), "a", "</script>", Path(self.folder.name), False, [triangles], ["ff0000"])
        text = path.with_suffix(".html").read_text(encoding="utf-8")
        self.assertNotIn("__MODEL__", text)
        self.assertEqual(re.findall(r"(?:src|href)=", text), [])
        said = json.loads(re.search(r'id="model">(.*?)</script>', text, re.S).group(1))
        self.assertEqual((said["about"], said["size"], said["tris"], list(said["hulls"])), ("</script>", [1, 2, 3], 12, [""]))
        self.assertEqual(set(base64.b64decode(said["mesh"]["colour"])), {255, 0})

    def test_slivers(self):
        """A piece that no pixel falls in takes the pixel of the face beside it, turned the same way; a piece that has pixels is left alone."""
        points = np.array([(0, 0, 0), (1, 0, 0), (1, 1, 0), (1, .001, 0), (0, 0, -1), (9, 9, 9)], float)
        corner = np.array([(0, 1, 2), (0, 1, 3), (0, 1, 4)])                      # a face, a sliver in the same plane, a face at a right angle
        uv = np.array([[(.1, .1), (.4, .1), (.4, .4)], [(.6, .61), (.9, .61), (.9, .611)], [(.1, .6), (.4, .6), (.4, .9)]])
        to, of = slivers.lent(uv, points, corner, [[0], [1], [2]], 64)
        self.assertEqual(set(of), {int(.2 * 64) * 64 + int(.3 * 64)})
        self.assertIn(int(.61 * 64) * 64 + int(.75 * 64), to)
        self.assertEqual(set(to // 64), {38, 39})
        self.assertEqual(len(slivers.lent(uv[[0, 2]], points, corner[[0, 2]], [[0], [1]], 64)[0]), 0)

    def test_joints(self):
        """Two walls meet when their ends are the same, or against a wider post; the check says which piece, and where."""
        def triangles(*b):
            points, faces = box(*b[:3], *(hi - lo for lo, hi in zip(b[:3], b[3:])))
            return np.array(points)[np.array([(f[0], f[i], f[i + 1]) for f in faces for i in (1, 2)])]
        end = lambda y, wider=False: [dict(name="end", at=(0, s * y, 0), way=(0, s, 0), wider=wider) for s in (-1, 1)]
        folder, known = Path(self.folder.name) / "joints", ["kit"]
        wall = [triangles(-.05, -1, 0, .05, 1, 2)]
        square = joints.section(wall, (0, 1, 0), (0, 1, 0))
        self.assertEqual(len(square), 20 * 400)
        say = lambda key, j, *solids: joints.review(folder, key, "kit", j, solids, known)
        self.assertEqual(say("kit", end(1), *wall), ([], []))
        self.assertEqual(say("kit_window", end(1), *wall, triangles(-.05, -.2, 1, .09, .2, 1.1)), ([], []))
        self.assertEqual(say("kit_post", end(.1, True), triangles(-.1, -.1, 0, .1, .1, 2)), ([], []))
        self.assertIn("4.0 mm short of", say("kit_short", end(1.004), *wall)[0][0])
        self.assertIn("20.0 mm past", say("kit_long", end(.98), *wall)[0][0])
        errors, warnings = say("kit_low", end(1), triangles(-.05, -1, 0, .05, 1, 1.8))
        self.assertEqual((errors, len(warnings)), ([], 2))                          # with the wall and the window; the post is wider
        self.assertIn("190 cm up", warnings[0])
        self.assertEqual(joints.review(folder, "other", "other", end(1), [triangles(-.05, -1, 0, .05, 1, 1.8)], ["other"]), ([], []))

    def test_far_versions(self):
        """Whole within 40 m of the surface whatever the size, an error in metres, and `lod` corrects a model made before."""
        blank = (ROOT / "templates/model.vmdl").read_text(encoding="utf-8")
        for size in ((.3, .2, .1), (100, 20, 10)):
            text = lod.fitted(Template(blank).substitute(key="k", folder="f", surface="s", lods=lod.auto()), size)
            near, *starts = (float(v) / lod.PER_METRE for v in re.findall(r"switch_threshold = ([\d.]+)", text))
            half = np.linalg.norm(size) / 2
            self.assertEqual(near, 0)
            np.testing.assert_allclose(starts, [half + 40, half + 120], atol=.05)
            for error, most in zip(re.findall(r"auto_max_error = ([\d.]+)", text), (.02, .03), strict=True):
                self.assertLessEqual(float(error) * max(size), most + 1e-3)
                self.assertLessEqual(float(error), .08)
        with tempfile.TemporaryDirectory() as folder:
            at = Path(folder) / "Assets/models/props/k"
            at.mkdir(parents=True)
            (Path(folder) / "k.sbproj").write_text("{}")
            self.obj(box(0, 0, 0, 1, 1, 1)).replace(at / "k.obj")
            old = Template(blank).substitute(key="k", folder="models/props/k", surface="s", lods=lod.auto()).replace("auto_protect_uv_seams = false", "auto_protect_uv_seams = true")
            (at / "k.vmdl").write_text(old)
            forge = lambda order: subprocess.run([sys.executable, ROOT, order, "--project", folder], capture_output=True, text=True).stdout
            self.assertIn("`lod k`", forge("check"))
            self.assertIn("1 set", forge("lod"))
            self.assertEqual((at / "k.vmdl").read_text(), lod.fitted(old, (1, 1, 1)))
            self.assertNotIn("`lod k`", forge("check"))
            self.assertIn("0 set", forge("lod"))
            bones = (ROOT / "templates/rigged.vmdl").read_text(encoding="utf-8").replace("%%\n", "")
            text = Template(bones).safe_substitute(key="k", folder="models/props/k", surface="s", bone="lid", lods=lod.auto())
            (at / "k.vmdl").write_text(text)                         # its shape is a .dmx: the size is that of the .obj beside it, not of its collision, in inches
            self.assertIn("_col", text)
            self.assertEqual(audit.files_of(at / "k.vmdl")[0], "models/props/k/k.obj")

    def test_news(self):
        """The second time, only what changed is said; errors are not its business."""
        news, one, two = common.load(ROOT / "__main__.py").news, np.zeros((2, 3, 3)), np.ones((2, 3, 3))
        with tempfile.TemporaryDirectory() as d:
            file = Path(d) / "k.last.json"
            self.assertEqual(news(file, [("lid", {}, one), ("box", {}, one)], ["thin lid", "dark"]), (["thin lid", "dark"], []))
            warnings, lines = news(file, [("lid", {}, two), ("foot", {}, one)], ["dark", "new one"])
            self.assertEqual(warnings, ["new one"])
            self.assertIn("since the last time: changed lid; new foot; gone box", lines)
            self.assertTrue(any("1 warning solved" in x for x in lines))
            self.assertEqual(news(file, [("lid", {}, two), ("foot", {}, one)], ["dark"], fresh=True)[0], ["dark"])
            self.assertIn("since the last time: the same shapes", news(file, [("lid", {}, two), ("foot", {}, one)], [])[1])

    def test_templates(self):
        """Every blank of a template is one that pack.write fills."""
        more = {"rigged.vmdl": dict(bone="b", hair_mesh="", hair_material="", hair_shown="", lods=""), "plant.vmdl": dict(meshes="", lods=""), "model.vmdl": dict(lods=""), "grass.vmdl": dict(lods=""), "wood.vmat": dict(sway="1", edge="1", branch="1"), "leaves.vmat": dict(sway="1", edge="1", branch="1", through="1 1 1"), "ground.vmat": dict(more="1", layers=""), "sky.vmat": dict(source="s", bias="0")}
        for path in [*(ROOT / "templates").iterdir(), ROOT / "examples/own_shader/my_shader.vmat"]:
            if path.suffix == ".cs":                     # copied as it is
                continue
            text = Template(path.read_text(encoding="utf-8")).substitute(key="k", folder="f", surface="s", **more.get(path.name, {}))
            self.assertNotIn("$", text, path.name)


if __name__ == "__main__":
    unittest.main()
