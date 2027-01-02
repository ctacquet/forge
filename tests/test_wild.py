"""What grows in a scene, the ground under it, the photographed skies and the command that brings them. Without Blender, s&box nor internet."""
import hashlib
import json
import re
import sys
import tempfile
import types
import unittest
import unittest.mock as mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

import fetch  # noqa: E402
import plant  # noqa: E402
import scene  # noqa: E402
import wild  # noqa: E402
from rig import INCH  # noqa: E402


def spots(scene_, name):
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
            (cls.project.ref / name / "color.jpg").write_bytes(name.encode())
            (cls.project.ref / name / "source.json").write_text(json.dumps(dict(kind="surface", files=["color.jpg"], metres=2.0)))
        cls.s = s = scene.Scene(cls.project, "wood")
        s.ground(size=60, hills=1.5, flat=[(5, 4, 4)], paths=[[(-28, -8), (-5, -3), (28, -10)]], path_wide=1.5, photos=dict(open="lawn", shade="litter", path="mud"))
        s.wood([("fir", 2), ("oak", 1)], gap=3.5, share=.6, seed=2)
        s.strew("fern", 15, "shade", gap=.6)
        s.strew("tuft", 15, "open", gap=.5, shadows=False)
        s.strew("rock", 1, gap=2, solid=True, sink=.2)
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
        with self.assertRaises(ValueError):
            plant.split(np.zeros((50, 50, 4)))


if __name__ == "__main__":
    unittest.main()
