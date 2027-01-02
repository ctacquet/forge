"""What grows in a scene, the ground under it, the photographed skies and the command that brings them. Without Blender, s&box nor internet."""
import hashlib
import json
import os
import re
import sys
import tempfile
import types
import unittest
import unittest.mock as mock
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import common  # noqa: E402
import fetch  # noqa: E402
import plant  # noqa: E402
import scene  # noqa: E402
import wild  # noqa: E402
from rig import INCH  # noqa: E402


def spots(scene_, name):
    lot = next((v for k, v in scene_.lots.items() if f"/{name}.vmdl" in k), None)        # sown, or an object each
    if lot is not None:
        return np.array(lot)[:, :3] / INCH
    group = next(o for o in scene_.objects if o["Name"] == name)
    return np.array([[float(v) / INCH for v in c["Position"].split(",")] for c in group["Children"]])


class Wood(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        cls.project = types.SimpleNamespace(folder="models/props", prefix="", assets=root, work=root / ".forge", root=None, ref=root / "ref")
        for name in ("lawn", "litter", "mud"):
            (cls.project.ref / name).mkdir(parents=True)
            Image.new("RGB", (8, 8), {"lawn": "#6a8a3a"}.get(name, "#705040")).save(cls.project.ref / name / "color.jpg")
            (cls.project.ref / name / "source.json").write_text(json.dumps(dict(kind="surface", files=["color.jpg"], metres=2.0)))
        cls.s = s = scene.Scene(cls.project, "wood")
        s.ground(size=60, hills=1.5, flat=[(5, 4, 4)], paths=[[(-28, -8), (-5, -3), (28, -10)]], path_wide=1.5, photos=dict(open="lawn", shade="litter", path="mud"))
        s.wood([("fir", 2), ("oak", 1)], gap=3.5, share=.6, seed=2)
        s.strew("fern", 15, "shade", gap=.6)
        s.strew("tuft", 15, "open", gap=.5, shadows=False)
        s.strew("rock", 1, gap=2, solid=True, sink=.2)
        s.strew("pebble", 6, "path", gap=.2, clump=0)
        s.strew("weed", 6, "verge", gap=.2, clump=0)
        s.grass(per_m2=3)
        s.camera(-10, -5)
        s.write(root)
        cls.out = root / s.base

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_trees_keep_their_distance(self):
        t = spots(self.s, "Wood")[:, :2]
        self.assertGreater(len(t), 60)
        d = np.hypot(*(t[:, None] - t[None]).transpose(2, 0, 1)) + np.eye(len(t)) * 99
        self.assertGreater(d.min(), 3.5 * .72)
        for name in ("Wood", "fern", "rock"):
            p = spots(self.s, name)
            self.assertGreater(wild.away(p[:, 0], p[:, 1], self.s.land.paths).min(), .9, name)       # the path stays open
            self.assertGreater(np.hypot(p[:, 0] - 5, p[:, 1] - 4).min(), 4, name)

    def test_each_where_it_lives(self):
        c = self.s.country
        fern, tuft = (c.read(c.shade, *spots(self.s, n)[:, :2].T).mean() for n in ("fern", "tuft"))
        self.assertGreater(fern, tuft + .3)
        rock, tree = spots(self.s, "rock"), spots(self.s, "Wood")
        self.assertGreater(np.hypot(*(rock[:, None, :2] - tree[None, :, :2]).transpose(2, 0, 1)).min(), .4)

    def test_everything_is_on_the_ground(self):
        for name, sink in (("Wood", .05), ("tuft", .01)):
            p = spots(self.s, name)
            gap = self.s.land.height(p[:, 0], p[:, 1]) - p[:, 2]
            self.assertTrue((gap > .4 * sink).all() and (gap < 1.6 * sink).all(), name)

    def test_neighbours_are_alike(self):
        x, y = np.random.default_rng(1).uniform(-60, 60, (2, 1500))
        k = wild.species(x, y, [("a", 1), ("b", 1)], 3)
        d = np.hypot(x[:, None] - x, y[:, None] - y) + np.eye(len(x)) * 1e9
        self.assertGreater((k == k[d.argmin(1)]).mean(), .6)
        self.assertTrue(.25 < k.mean() < .75)

        y = np.linspace(0, 1, len(x))                        # one that asks for a place is nearly never elsewhere
        k = wild.species(x, x * 0, [("a", 1), ("b", 1, "damp")], 3, likes=lambda place: np.where(y > .5, 1.0, 0.0))
        self.assertLess((k[y < .5] == 1).mean(), .1)
        self.assertGreater((k[y > .5] == 1).mean(), .3)

    def test_on_the_path_and_beside_it(self):
        land = self.s.land
        pebble, weed = (land.edge(*spots(self.s, n)[:, :2].T) for n in ("pebble", "weed"))
        self.assertLess(pebble.max(), .6)
        self.assertLess(np.median(pebble), 0)
        self.assertTrue((weed > 0).all() and np.median(weed) < .8)
        with self.assertRaises(scene.SceneError):
            self.s.planted("x", np.zeros((1, 3)), [("a", 1, "moon")], 1, False, False, 0, False)

    def test_the_ground_follows(self):
        mesh = self.s.files["ground.dmx"]
        x, y = mesh["points"][:, 0] / INCH, mesh["points"][:, 1] / INCH
        blend = dict(mesh["paint"])["VertexPaintBlendParams"]
        on = wild.away(x, y, self.s.land.paths) < .3
        self.assertGreater(blend[on, 1].mean(), .8)
        shade = self.s.country.read(self.s.country.shade, x, y)
        self.assertGreater(blend[shade > .8, 0].mean(), blend[shade < .1, 0].mean() + .5)
        self.assertTrue((blend >= 0).all() and (blend <= 1).all())
        said = (self.out / "ground.vmat").read_text()
        self.assertIn('"F_MULTIBLEND"\t\t"2"', said)
        for name in re.findall(r'"(models/[^"]+)"', said):
            self.assertTrue((self.project.assets / name).exists(), name)
        self.assertIn(b"VertexPaintBlendParams$0", (self.out / "ground.dmx").read_bytes())
        self.assertFalse((self.out / "ground.obj").exists())

    def test_what_is_sown(self):
        """The file that s&box reads beside the scene, byte for byte as its own brush writes it, and the short grass off the paths."""
        rows = [(1, 2, 3, 0, 0, .5 ** .5, .5 ** .5, 1.5), (4, 5, 6, 0, 0, 0, 1, .5)]
        data, part = scene.sown({"models/props/wild_tuft/wild_tuft.vmdl": rows, "models/props/bush/bush.vmdl": rows[:1]}, "x")
        self.assertEqual((data[:8] + data[24:48]).hex(), "0100000001000000" + "020000002800000000000000bb000000" + "0200000002000000")
        self.assertEqual(data[48:52].hex() + data[89:93].hex(), "2500000002000000")
        self.assertEqual(data[93:126].hex(), "0000803f" "00000040" "00004040" "00000000" "00000000" "f304353f" "f304353f" "0000c03f" "00")
        self.assertEqual(len(data), 227)
        text, beside = (self.project.assets / "scenes" / f"wood.scene{e}" for e in ("", "_d"))
        said = json.loads(text.read_text())["SceneProperties"]["GameObjectSystems"]["Sandbox.Clutter.ClutterGridSystem"]["Storage"]
        self.assertEqual(uuid.UUID(bytes_le=beside.read_bytes()[8:24]), uuid.UUID(said["$blob"]))
        self.assertEqual(set(said["$refs"]), set(self.s.lots))
        grass = np.concatenate([np.array(v)[:, :2] / INCH for k, v in self.s.lots.items() if "/grass" in k])
        self.assertGreater(len(grass), 3000)
        size = np.concatenate([np.array(v)[:, 7] for k, v in self.s.lots.items() if "/grass" in k])
        edge = self.s.land.edge(*grass.T)
        self.assertLess((edge < -.3).sum(), .02 * len(grass))                                    # next to nothing on a path, and shorter beside it
        self.assertLess(np.median(size[(edge > 0) & (edge < .6)]), .8 * np.median(size[edge > 3]))

    def test_what_did_not_change_is_left(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for name, old, new in (("same", b"1", b"1"), ("other", b"1", b"2"), ("new", None, b"3")):
                (Path(a) / "x").mkdir(exist_ok=True)
                (Path(b) / "x").mkdir(exist_ok=True)
                (Path(a) / "x" / name).write_bytes(new)
                if old:
                    (Path(b) / "x" / name).write_bytes(old)
                    os.utime(Path(b) / "x" / name, (1, 1))
            common.settle(Path(a), Path(b))
            self.assertEqual([(Path(b) / "x" / n).read_bytes() for n in ("same", "other", "new")], [b"1", b"2", b"3"])
            self.assertEqual([(Path(b) / "x" / n).stat().st_mtime == 1 for n in ("same", "other")], [True, False])

    def test_said_when_wrong(self):
        s = scene.Scene(self.project, "no")
        with self.assertRaisesRegex(scene.SceneError, "ground"):
            s.wood([("fir", 1)])
        with self.assertRaisesRegex(scene.SceneError, "fetch nowhere"):
            s.ground(size=20, photos=dict(open="nowhere"))
        with self.assertRaisesRegex(scene.SceneError, "strew where"):
            self.s.strew("fern", 1, "sea")
        with self.assertRaisesRegex(scene.SceneError, "sky"):
            s.sky("../lawn")


class Sky(unittest.TestCase):
    def test_finds_the_sun(self):
        """A grey sky with a small sun, written as a .hdr: its place comes back, to a degree."""
        w, h, x, y = 256, 128, 64, 32
        a = np.full((h, 4, w), 128, np.uint8)
        a[y, :3, x:x + 2], a[y, 3, x:x + 2] = 200, 140
        data = b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 128 +X 256\n"
        for row in a:
            data += bytes((2, 2, w >> 8, w & 255))
            for c in row:
                data += b"".join(bytes((128, *c[i:i + 128])) for i in range(0, w, 128))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sky.hdr"
            path.write_bytes(data)
            sun = wild.light(path)
            self.assertAlmostEqual(sun["up"], 90 - 180 * 32.5 / 128, delta=1)
            self.assertAlmostEqual(sun["way"], 360 * 65 / 256, delta=1)
            self.assertGreater(sun["clear"], .9)
            path.write_bytes(b"GIF89a")
            with self.assertRaises(ValueError):
                wild.light(path)


class Fetch(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.ref = Path(self.folder.name)
        self.ink = b"a picture"
        self.sum = hashlib.md5(self.ink).hexdigest()

    def tearDown(self):
        self.folder.cleanup()

    def answer(self, url, most=0):
        fetch.safe(url)
        if url.endswith("/assets"):
            return json.dumps({"moss": dict(type=1, name="Moss", tags=["green"], dimensions=[1500, 1500])}).encode()
        if url.endswith("/files/moss"):
            return json.dumps({"Diffuse": {"1k": {"jpg": dict(url="https://dl.polyhaven.org/a.jpg", size=len(self.ink), md5=self.sum)}}}).encode()
        return self.ink

    def test_brings_and_checks(self):
        with mock.patch.object(fetch, "get", self.answer):
            folder, kind, _, files = fetch.bring("moss", self.ref)
            self.assertEqual((kind, files), ("surface", ["color.jpg"]))
            self.assertEqual(json.loads((folder / "source.json").read_text())["metres"], 1.5)
            self.ink = b"a pictura"                          # as long, but not the same
            (folder / "color.jpg").unlink()
            with self.assertRaisesRegex(fetch.FetchError, "whole"):
                fetch.bring("moss", self.ref)
        self.assertEqual([p.name for p in self.ref.iterdir()], ["moss"])             # nothing half done is left

    def test_refuses(self):
        for url in ("http://dl.polyhaven.org/a", "https://dl.polyhaven.org.evil.com/a", "file:///c:/a"):
            with self.assertRaises(fetch.FetchError):
                fetch.safe(url)
        for name in ("../a", "/a", "a/../../b"):
            with self.assertRaises(fetch.FetchError):
                fetch.inside(self.ref / "x", name)
        (self.ref / "moss").mkdir()                          # the person's own folder is never replaced
        with mock.patch.object(fetch, "get", self.answer), self.assertRaisesRegex(fetch.FetchError, "does not come from here"):
            fetch.bring("moss", self.ref)


class Leaves(unittest.TestCase):
    def test_bark_is_fine_at_the_foot(self):
        """Whatever the height of a tree, the trunk one stands before has 600 pixels a metre, and every strip is inside the picture."""
        for what in (("tree", 11, 8.5, .24, 7), ("tree", 20, 9, .35, 3), ("fir", 12, 5, .18, 2), ("bush", 1.4, 1.5, .03, 1)):
            made = plant.grow(*what)
            strips = plant.laid(made)
            self.assertGreater(2048 * strips[0][0.0][3] / plant.pieces(made[0])[0][1], 400, what)
            for x, y, w, h in (place for one in strips for place in one.values()):
                self.assertTrue(x >= 0 and y >= 0 and x + w <= 1.0001 and y + h <= 1.0001, what)

    def test_photos_of_leaves(self):
        """Each picture that comes with Forge is cut into leaves, and a sprig of it is as bright as a real one."""
        from PIL import Image
        for kind, (file, *_) in plant.LEAVES.items():
            a = np.asarray(Image.open(ROOT / "leaves" / f"{file}.png").convert("RGBA"), float)[::-1] / 255
            self.assertGreater(len(plant.split(a)), 1, kind)
        maps, mean = plant.picture("beech", np.asarray(Image.open(ROOT / "leaves/beech.png").convert("RGBA"), float)[::-1] / 255, n=128)
        self.assertTrue(.05 < mean @ (.2126, .7152, .0722) < .14)
        self.assertEqual({k: v.shape[:2] for k, v in maps.items()}, dict(color=(256, 512), mask=(256, 512), normal=(128, 256), ao=(128, 256)))
        self.assertTrue(.15 < (maps["mask"] > 100).mean() < .6)
        self.assertLess(maps["color"][128:].mean(), maps["color"][:128].mean() * .9)             # those of the inside, at the bottom in the game, are darker
        for rind, bright in plant.RINDS.items():
            bark = np.asarray(Image.open(ROOT / "leaves" / f"bark_{rind}.jpg").convert("RGB"), float) / 255
            self.assertAlmostEqual((bark ** 2.2).mean(), bright, delta=.03)
        with self.assertRaises(ValueError):
            plant.split(np.zeros((50, 50, 4)))


if __name__ == "__main__":
    unittest.main()
