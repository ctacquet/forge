"""From the joints a stranger's program finds to the lines of a recipe (no Blender, no SkinTokens)."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

import beast  # noqa: E402
import rig  # noqa: E402
import skeleton  # noqa: E402

# (the bone it grows on, where): what SkinTokens found on a boar, less its jaw
BOAR = [(-1, (-.48, 0, .63)), (0, (-.36, 0, .64)), (1, (-.21, 0, .64)), (2, (-.09, 0, .64)), (3, (.18, 0, .67)), (4, (.42, 0, .66)),
        (5, (.44, .09, .77)), (6, (.42, .14, .81)), (5, (.44, -.09, .77)), (8, (.42, -.14, .81)),
        (3, (.10, .09, .74)), (10, (.20, .13, .52)), (11, (.11, .12, .36)), (12, (.12, .11, .17)), (13, (.14, .12, .07)),
        (3, (.10, -.09, .74)), (15, (.20, -.13, .52)), (16, (.11, -.12, .36)), (17, (.12, -.11, .17)), (18, (.14, -.12, .07)),
        (0, (-.48, .12, .63)), (20, (-.50, .12, .39)), (21, (-.59, .12, .23)), (22, (-.59, .14, .08)),
        (0, (-.48, -.12, .63)), (24, (-.48, -.12, .39)), (25, (-.53, -.12, .23)), (26, (-.50, -.14, .08)),
        (0, (-.65, 0, .68)), (28, (-.69, 0, .57)), (29, (-.71, 0, .46)), (30, (-.72, 0, .37))]
WALKER = [(-1, (0, 0, 1.0)), (0, (0, 0, 1.4)), (1, (0, 0, 1.6)), (2, (0, 0, 1.75)),
          (1, (0, .2, 1.5)), (4, (0, .4, 1.2)), (5, (.05, .42, .85)), (1, (0, -.2, 1.5)), (7, (0, -.4, 1.2)), (8, (.05, -.42, .85)),
          (0, (0, .17, 1.0)), (10, (.05, .17, .55)), (11, (0, .17, .13)), (12, (.1, .17, .02)), (0, (0, -.17, 1.0)), (14, (.05, -.17, .55)), (15, (0, -.17, .13)), (16, (.1, -.17, .02))]


def found(bones, extra=()):
    """A skin of a few points round each joint, those of the feet down to the ground; extra: [(bone, point)]."""
    up, at = zip(*bones)
    at = np.array(at, float)
    round_ = np.array([(x, y, z) for x in (-.03, .03) for y in (-.03, .03) for z in (-.03, .03)])
    points, lead = [], []
    for i, p in enumerate(at):
        some = p + round_
        if i not in up and p[2] < .1:
            some[:, 2] = np.where(some[:, 2] < p[2], 0, some[:, 2])
        points.append(some)
        lead += [i] * len(some)
    return skeleton.Found(up, at, np.concatenate([*points, np.array([p for _, p in extra]).reshape(-1, 3)]), lead + [i for i, _ in extra])


class Skeleton(unittest.TestCase):
    def test_four_legs(self):
        """The spine, the legs of each side without the shoulder blade, the nose at the tip of the snout: and Forge sbox can make its bones of them."""
        lines, joints, notes = skeleton.suggest(found(BOAR, [(5, (.75, 0, .47))]))
        self.assertTrue(lines[0].startswith("b = f.quadruped("))
        for name, at in (("hips", (-.48, 0, .63)), ("head", (.42, 0, .66)), ("nose", (.75, 0, .47))):
            np.testing.assert_allclose(joints[name][0], at, atol=.02, err_msg=name)
        np.testing.assert_allclose(joints["front left"][:3], [(.20, .13, .52), (.11, .12, .36), (.12, .11, .17)])
        self.assertEqual([p[-1][2] for n, p in joints.items() if n.startswith(("front", "hind"))], [0] * 4)
        self.assertTrue(any("hind legs do not stand level" in n for n in notes) and not any("front" in n for n in notes))
        self.assertTrue(joints["chest"][0][0] < joints["neck"][0][0] < joints["head"][0][0])
        self.assertLess(joints["tail"][1][2], joints["tail"][0][2])

        class Kit:
            def quadruped(self, **at):
                return beast.Beast(rig.Rig(), *(at[k] for k in ("hips", "chest", "neck", "head", "nose", "tail", "hind", "front")), None)
        made = {}
        exec("\n".join(lines[:-1]), {"f": Kit()}, made)
        self.assertIn("thigh_l", made["b"].bones)

    def test_four_legs_otherwise(self):
        """What it drew other times on the same boar: a pelvis that carries the hind legs, a foot of several bones, the skeleton started elsewhere, the head carried low,
        a second bone at the knee, a leg hung on the one of the other side."""
        plain = skeleton.suggest(found(BOAR, [(5, (.75, 0, .47))]))[1]
        pelvis = [*BOAR, (0, (-.46, 0, .64))]
        pelvis[20], pelvis[24], pelvis[28] = (32, BOAR[20][1]), (32, BOAR[24][1]), (32, BOAR[28][1])
        toes = [*BOAR, (14, (.16, .12, .03)), (19, (.16, -.12, .03)), (23, (-.57, .14, .03)), (27, (-.48, -.14, .03))]
        low = [*BOAR]
        low[5:10] = [(4, (.42, 0, .55)), (5, (.44, .09, .66)), (6, (.42, .14, .70)), (5, (.44, -.09, .66)), (8, (.42, -.14, .70))]
        again = [(1, p) if i == 0 else (2, p) if i == 1 else (-1, p) if i == 2 else (u, p) for i, (u, p) in enumerate(BOAR)]
        fork = [*BOAR, (21, (-.50, .12, .39)), (25, (-.48, -.12, .39))]
        hung = [*BOAR]
        hung[15] = (11, BOAR[15][1])
        for name, bones in dict(pelvis=pelvis, toes=toes, low=low, again=again, fork=fork, hung=hung).items():
            with self.subTest(name):
                lines, joints, _ = skeleton.suggest(found(bones, [(5, (.75, 0, .47))]))
                self.assertIn("f.quadruped", lines[0])
                for part in ("hind left", "hind right", "front left", "front right", "tail"):
                    np.testing.assert_allclose(joints[part], plain[part], atol=.05, err_msg=part)

    def test_agreed(self):
        """Among several draws: four legs before anything else, then the one in the middle of those that agree."""
        def four(x):
            return ["b = f.quadruped("], {"head": [np.array([x, 0, 1])], "hind left": [np.zeros(3)] * 4}, []
        other = ["c = f.creature("], {"head": [np.zeros(3)], "leg left": [np.zeros(3)] * 4, "leg right": [np.zeros(3)] * 4}, []
        self.assertEqual(skeleton.agreed([other, four(.9), other, four(.5), other, four(.52)]), (5, 3))
        self.assertEqual(skeleton.agreed([other]), (0, 1))

    def test_two_legs(self):
        """Two legs and two arms are a creature; the head that carries nothing is found above the shoulders."""
        lines, joints, notes = skeleton.suggest(found(WALKER))
        text = "\n".join(lines)
        for wanted in ('f.creature((0, 0, 1)', 'c.bone("head", (0, 0, 1.75)', 'c.leg("leg", [(0, 0.17, 1), (0.05, 0.17, 0.55), (0, 0.17, 0.13),', 'c.arm("arm", [(0, 0.2, 1.5)'):
            self.assertIn(wanted, text)
        self.assertNotIn("pair=False", text)

    def test_no_legs(self):
        """A model that faces the wrong way, or without legs, is said rather than guessed."""
        with self.assertRaisesRegex(skeleton.SkeletonError, "no pair of legs"):
            skeleton.suggest(found(BOAR[:6]))

    def test_read(self):
        """The joints come from the bind matrices, y up in the file; the bone that leads most of a point is its own."""
        at = np.array([(0, 1, 0), (0, 2, 3)], "<f4")            # x, y up, z
        inverse = np.stack([np.eye(4, dtype="<f4")] * 2)
        inverse[:, 3, :3] = -at                                 # written by columns
        blocks = [inverse.tobytes(), np.array([(1, 2, 3)], "<f4").tobytes(), np.array([(0, 1, 0, 0)], "u1").tobytes(), np.array([(.2, .8, 0, 0)], "<f4").tobytes()]
        kinds, views, start = [(5126, "MAT4", 2), (5126, "VEC3", 1), (5121, "VEC4", 1), (5126, "VEC4", 1)], [], 0
        for b in blocks:
            views.append(dict(buffer=0, byteOffset=start, byteLength=len(b)))
            start += len(b)
        said = dict(nodes=[dict(children=[1]), dict(), dict(mesh=0, skin=0)], skins=[dict(joints=[0, 1], inverseBindMatrices=0)], bufferViews=views,
                    accessors=[dict(bufferView=i, componentType=c, type=t, count=n) for i, (c, t, n) in enumerate(kinds)],
                    meshes=[dict(primitives=[dict(attributes=dict(POSITION=1, JOINTS_0=2, WEIGHTS_0=3))])])
        text = json.dumps(said).encode()
        text += b" " * (-len(text) % 4)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "a.glb"
            path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(text) + start) + struct.pack("<I4s", len(text), b"JSON") + text + struct.pack("<I4s", start, b"BIN\0") + b"".join(blocks))
            got = skeleton.read(path)
        self.assertEqual((got.up, got.lead.tolist()), ([-1, 0], [1]))
        np.testing.assert_allclose(got.at, [(0, 0, 1), (0, -3, 2)])
        np.testing.assert_allclose(got.points, [(1, -3, 2)])

    def test_changes(self):
        """The changes are made once, the little server listens to this computer only, and another version of the code is refused."""
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            for file in {f for f, *_ in skeleton.CHANGES}:
                (repo / file).parent.mkdir(parents=True, exist_ok=True)
                (repo / file).write_text("\n".join(was for f, was, _ in skeleton.CHANGES if f == file))
            skeleton.change(repo)
            skeleton.change(repo)
            self.assertEqual((repo / "src/server/bpy_server.py").read_text(), "host='127.0.0.1'")
            (repo / "demo.py").write_text("something else")
            with self.assertRaises(skeleton.SkeletonError):
                skeleton.change(repo)


if __name__ == "__main__":
    unittest.main()
