"""Bones, clips and the files of AnimGraph 2, without Blender."""
import json
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np  # noqa: E402

import beast  # noqa: E402
import dmx  # noqa: E402
import fall  # noqa: E402
import flesh  # noqa: E402
import graph  # noqa: E402
import hair  # noqa: E402
import rig  # noqa: E402


def read(path):
    """The elements of a binary DMX: [(type, name, {attribute: value})]; a reader apart from the writer, to catch a slip in either."""
    b = Path(path).read_bytes()
    at = b.index(b"\0") + 1

    def take(form):
        nonlocal at
        v = struct.unpack_from("<" + form, b, at)
        at += struct.calcsize("<" + form)
        return v if len(v) > 1 else v[0]

    def text():
        nonlocal at
        end = b.index(b"\0", at)
        s, at = b[at:end].decode(), end + 1
        return s
    assert take("i") == 0
    words = [text() for _ in range(take("i"))]
    heads = []
    for _ in range(take("i")):
        heads.append(take("ii"))
        at += 16
    forms = {1: "i", 2: "i", 3: "f", 4: "?", 7: "i", 8: "4B", 9: "2f", 10: "3f", 11: "4f", 13: "4f"}

    def value(kind, listed):
        nonlocal at
        if kind == 5:
            return text() if listed else words[take("i")]
        if kind == 6:
            n = take("i")
            at += n
            return b[at - n:at]
        return take(forms[kind])
    out = []
    for kind, name in heads:
        said = {}
        for _ in range(take("i")):
            n, t = take("iB")
            said[words[n]] = value(t, False) if t < 32 else [value(t - 32, True) for _ in range(take("i"))]
        out.append((words[kind], words[name], said))
    assert at == len(b)
    return out


class Moves(unittest.TestCase):
    def setUp(self):
        self.rig = rig.Rig()
        self.rig.bone("arm", (1, 0, 0), tip=(2, 0, 0))
        self.rig.bone("hand", (2, 0, 0), parent="arm", tip=(3, 0, 0))

    def test_a_child_follows_and_turns_with_its_parent(self):
        r = self.rig
        r.clip("up", 1, {"arm": [(0, (0, 0, 0)), (1, (0, -90, 0))], "hand": [(0, (0, 0, 0)), (1, (0, 0, 90))]})
        p = np.array([[3.0, 0, 0]])
        links = r.weights(p, np.array([0]), ["hand"])
        np.testing.assert_allclose(r.posed(p, links, None, 0), p, atol=1e-9)
        # the arm points up: the hand is 1 m above; its own turn about z comes first, so it points left
        np.testing.assert_allclose(r.posed(p, links, r.clips["up"], 1), [[1, 1, 1]], atol=1e-9)

    def test_a_point_is_shared_between_the_nearest_bones(self):
        index, w = self.rig.weights(np.array([[1.5, .1, 0], [2, .1, 0], [2.9, .1, 0]]), np.zeros(3, int), [("arm", "hand")])
        np.testing.assert_allclose(w.sum(1), 1)
        self.assertEqual([index[0, w[0].argmax()], index[2, w[2].argmax()]], [1, 2])
        np.testing.assert_allclose(sorted(w[1])[-2:], [.5, .5])

    def test_past_its_reach_a_bone_lets_go(self):
        r = rig.Rig()
        r.bone("trunk", (0, 0, 1), tip=(1, 0, 1))
        r.bone("leg", (.5, .3, 1), parent="trunk", tip=(.5, .3, 0), reach=.2)
        index, w = r.weights(np.array([[.5, .25, .5], [.5, 0, .65]]), np.zeros(2, int), [("trunk", "leg")])
        self.assertGreater(w[0][index[0] == 2].sum(), .9)
        self.assertLess(w[1][index[1] == 2].sum(), .3)

    def test_what_is_behind_its_joint_stays_with_the_bone_before(self):
        def share(ahead):
            r = rig.Rig()
            r.bone("neck", (0, 0, 0), tip=(.2, 0, 0))
            r.bone("head", (.2, 0, 0), parent="neck", tip=(.5, 0, -.2), girth=.1, ahead=ahead)
            index, w = r.weights(np.array([[.1, 0, .2], [.25, 0, .2]]), np.zeros(2, int), [("neck", "head")])
            return (w * (index == 2)).sum(1)
        self.assertGreater(share(None)[0], .5)
        self.assertLess(share((1, 0, 0))[0], .2)
        self.assertAlmostEqual(share((1, 0, 0))[1], share(None)[1])

    def test_quaternions(self):
        for rot in ((0, 0, 0), (180, 0, 0), (0, -107, 0), (20, 30, 200)):
            m = rig.turned(rot)
            x, y, z, w = dmx.quat(m)
            np.testing.assert_allclose([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                                        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]], m, atol=1e-9)

    def test_what_is_wrong_is_said(self):
        r = self.rig
        for bad in (lambda: r.bone("arm", (0, 0, 0)), lambda: r.bone("x", (0, 0, 0), parent="leg"), lambda: r.clip("c", 1, {"leg": [(0, (0, 0, 0))]})):
            with self.assertRaises(rig.RigError):
                bad()
        r.clip("jumps", 1, {"arm": [(0, (0, 0, 0)), (1, (0, 40, 0))]}, loop=True)
        p = np.array([[2.0, 0, 0]])
        errors, warnings = r.problems(p, r.weights(p, np.array([0]), ["arm"]))
        self.assertIn("jumps loops, but its end is 684 mm", errors[0])
        self.assertIn("under the ground", warnings[0])
        self.assertIn("no graph", warnings[1])

    def test_clip_file(self):
        r = self.rig
        r.clip("up", .5, {"arm": dict(rot=[(0, (0, 0, 0)), (.5, (0, 0, 90))], move=[(0, (0, 0, 0)), (.5, (0, 0, 1))])})
        with tempfile.TemporaryDirectory() as folder:
            r.write_clip(Path(folder) / "a.dmx", r.clips["up"])
            made = read(Path(folder) / "a.dmx")
        logs = {name: made[said["log"]][2] for kind, name, said in made if kind == "DmeChannel"}
        layer = {k: made[v["layers"][0]][2] for k, v in logs.items()}
        self.assertEqual(len(layer["arm_p"]["values"]), 16)
        self.assertEqual(layer["arm_p"]["times"][-1], 5000)
        np.testing.assert_allclose(layer["arm_p"]["values"][-1], (39.37, 0, 39.37), rtol=1e-5)
        np.testing.assert_allclose(layer["arm_o"]["values"][-1], (0, 0, .5 ** .5, .5 ** .5), atol=1e-6)

    def test_mesh_file(self):
        with tempfile.TemporaryDirectory() as folder:
            links = np.array([[1, 0, 0, 0]] * 3), np.array([[1.0, 0, 0, 0]] * 3)
            dmx.mesh(Path(folder) / "a.dmx", "a", self.rig.bones(), np.eye(3), np.eye(3), np.zeros((3, 2)), np.array([[0, 1, 2]]), links, "a")
            made = read(Path(folder) / "a.dmx")
        data = next(said for kind, _, said in made if kind == "DmeVertexData")
        self.assertEqual(data["blendindices$0"][:4], [2, 1, 1, 1])                   # 0 is the model, 1 the root
        self.assertEqual(next(said for kind, _, said in made if kind == "DmeFaceSet")["faces"], [0, 1, 2, -1])
        joints = {name: [made[i][1] for i in said["children"]] for kind, name, said in made if kind == "DmeJoint"}
        self.assertEqual(joints, {"root": ["arm"], "arm": ["hand"], "hand": []})


class Beasts(unittest.TestCase):
    def setUp(self):
        self.rig = rig.Rig()
        self.b = beast.Beast(self.rig, (-.44, 0, .60), (.26, 0, .60), (.36, 0, .66), (.56, 0, .63), (.91, 0, .44), ((-.62, 0, .64), (-.70, 0, .40)),
                             ((-.44, .11, .54), (-.36, .125, .35), (-.52, .125, .20), (-.47, .125, 0)), ((.28, .115, .48), (.23, .125, .33), (.28, .125, .17), (.29, .125, 0)))

    def soles(self, clip, t):
        places, turns = self.rig.world(clip, t)
        out = {}
        for leg, (names, _, p) in self.b.legs.items():
            i = self.rig.index(names[2])
            out[leg] = places[i] + turns[i] @ (p[3] - p[2])
        return out

    def test_an_animal_that_stands_with_one_foot_ahead_walks_level(self):
        left = ((-.44, .11, .54), (-.36, .125, .35), (-.52, .125, .20), (-.47, .125, 0))
        right = [(x + .08, -y, z) for x, y, z in left]
        r = rig.Rig()
        b = beast.Beast(r, (-.44, 0, .60), (.26, 0, .60), (.36, 0, .66), (.56, 0, .63), (.91, 0, .44), ((-.62, 0, .64), (-.70, 0, .40)),
                        (left, right), ((.28, .115, .48), (.23, .125, .33), (.28, .125, .17), (.29, .125, 0)))
        b.walk(.4)
        self.rig, self.b = r, b
        still = self.soles(None, 0)
        self.assertAlmostEqual(still["hind_r"][0] - still["hind_l"][0], .08, places=6)
        lands = beast.GAITS["walk"][0]
        a, c = (self.soles(r.clips["walk"], lands[leg])[leg] for leg in ("hind_l", "hind_r"))
        self.assertAlmostEqual(a[0], c[0], delta=.004)
        self.assertAlmostEqual(self.soles(r.clips["walk"], 0)["front_l"][0], self.soles(r.clips["walk"], .5)["front_r"][0], delta=.004)

    def test_standing_still_is_the_shape_that_was_drawn(self):
        for name, (turn, move) in self.b.stand({}, {}).items():
            np.testing.assert_allclose((*turn, *move), 0, atol=.5, err_msg=name)

    def test_a_foot_that_is_down_goes_with_the_ground(self):
        self.b.walk(.40, 1.0)
        self.b.run(.60, .5)
        for name, clip in self.rig.clips.items():
            speed, kept = self.b.speeds[name], 0
            for f in range(100):
                a, b = self.soles(clip, f / 100), self.soles(clip, (f + 1) / 100)
                for leg in a:
                    self.assertGreater(a[leg][2], -.002, f"{name} {leg}")
                    if a[leg][2] < .001 and b[leg][2] < .001:
                        kept += 1
                        self.assertAlmostEqual((a[leg] - b[leg])[0] / (clip.seconds / 100), speed, delta=speed * .06, msg=f"{name} {leg} {f}")
            self.assertGreater(kept, 85)          # 4 feet x 100 x its part of the cycle, less the end of a gallop, on tiptoe

    def test_it_falls_on_the_ground_and_stays_there(self):
        self.b.run(.60, .5)
        self.b.death()
        self.assertEqual({"death", "death_run"} - set(self.rig.clips), set())
        for name in ("death", "death_run"):
            clip = self.rig.clips[name]
            places = [self.rig.world(clip, f / (clip.frames - 1))[0] for f in range(clip.frames)]
            self.assertGreater(min(p[1:, 2].min() for p in places), -.02, name)
            self.assertLess(places[-1][1:, 2].max(), .45, f"{name}: something still stands")
            self.assertLess(np.abs(places[-1] - places[-2]).max(), .002, f"{name} does not end still")
            self.assertGreater(abs(clip.pose(1)["body"][0][0]), 60, f"{name} is not on its side")
            first = beast.Said({}) if name == "death" else self.rig.clips["run"]
            trunk = [self.rig.index(n) for n in ("body", "hips", "chest", "neck", "head", "tail")]           # the legs start folded, see below
            was = self.rig.world(first, .45)[0]
            np.testing.assert_allclose((places[0] - places[0][trunk[0]])[trunk, :2], (was - was[trunk[0]])[trunk, :2], atol=1e-6)
            for f in range(clip.frames):
                for bone, (turn, _) in clip.pose(f / (clip.frames - 1)).items():
                    low, high = fall.STOPS.get(bone[:-2] if bone[-2:] in ("_l", "_r") else bone, ((-181,) * 3, (181,) * 3))[1] if bone != "body" else (-181, 181)
                    drawn = [clip.pose(0)[bone][0][1], first.pose(.45).get(bone, ((0, 0, 0),))[0][1]]
                    low, high = min(low, *drawn), max(high, *drawn)
                    self.assertTrue(low - 14 < turn[1] < high + 14, f"{name} {bone}: {turn[1]:.0f} degrees")

    def test_the_same_fall_twice_and_a_quicker_one_for_a_small_animal(self):
        def made(k):
            r = rig.Rig()
            leg = [np.array(p) * k for p in ((-.44, .11, .54), (-.36, .125, .35), (-.52, .125, .20), (-.47, .125, 0))]
            arm = [np.array(p) * k for p in ((.28, .115, .48), (.23, .125, .33), (.28, .125, .17), (.29, .125, 0))]
            b = beast.Beast(r, *(tuple(np.array(p) * k) for p in ((-.44, 0, .60), (.26, 0, .60), (.36, 0, .66), (.56, 0, .63), (.91, 0, .44))),
                            [np.array(p) * k for p in ((-.62, 0, .64), (-.70, 0, .40))], leg, arm)
            b.death()
            return r.clips["death"]
        with mock.patch.object(fall, "HARDER", (1,)):
            a, b, small = made(1), made(1), made(.25)
        self.assertEqual(a.pose(1), b.pose(1))
        self.assertAlmostEqual(small.seconds, a.seconds / 2, places=6)

    def test_a_run_that_falls_does_not_cross_its_legs_through_the_ground(self):
        self.b.run(.60, .5)
        self.b.death()
        run, falls = self.rig.clips["run"], self.rig.clips["death_run"]
        deep = []
        for phase in np.arange(0, 1, .125):              # half way into the game's change of clip, from any moment of the run
            a, b = run.pose((phase + .06 / run.seconds) % 1), falls.pose(.06 / falls.seconds)
            half = {}
            for n in set(a) | set(b):
                (p, x), (q, y) = (said.get(n, ((0, 0, 0), (0, 0, 0))) for said in (a, b))
                u, _, v = np.linalg.svd(sum(r if np.ndim(r) == 2 else rig.turned(r) for r in (p, q)))
                half[n] = (u @ v, (np.array(x) + y) / 2)
            places, turns = self.rig.world(beast.Said(half))
            deep.append(min((places[k] + turns[k] @ (p[3] - self.rig.at[k]))[2] for names, _, p in self.b.legs.values() for k in [self.rig.index(names[2])]))
        self.assertGreater(np.mean(deep), -.04)

    def test_a_run_goes_on_into_its_fall(self):
        """The game mixes the run, which stays in place, with the fall, which goes forward: the body neither stops nor leaps."""
        self.b.run(.60, .5)
        self.b.death()
        falls, pace = self.rig.clips["death_run"], self.b.speeds["run"]
        t = np.arange(0, .2, 1 / rig.RATE)
        self.assertAlmostEqual(fall.JOIN * rig.RATE % 1, 0, msg="between two frames of the fall, the body leaps at the end of the mix")
        ahead = np.array([falls.pose(x / falls.seconds)["body"][1][0] * min(1, x / fall.JOIN) for x in t])
        going = np.diff(ahead) * rig.RATE
        self.assertGreater(going.min(), .4 * pace)
        self.assertLess(going.max(), 1.2 * pace)

    def test_of_two_falls_the_one_that_does_not_throw_its_legs_up(self):
        class Lying:
            names, touch, touch_of, big = ("foot_l", "foot_r", "hand_l", "hand_r"), np.zeros((4, 3)), np.arange(4), 1.0

            def __init__(self, high):
                self.high = high

            def run(self, seconds, shots, lets, aims, pushes):
                side = rig.turned((90, 0, 0))
                return [(np.array([[0, 0, z]] * 4), np.array([side] * 4)) for z in (0, self.high, .05)]
        tries = [Lying(z) for z in (.4, .3, .05, .02)]
        self.assertIs(fall.fallen(iter(tries).__next__, dict(seconds=1, lets={}, aims=(), pushes=()), 3)[0], tries[2])

    def test_its_graph(self):
        self.b.idle()
        self.b.walk(.40, 1.0)
        self.b.run(.60, .5)
        self.b.attack()
        self.b.death()
        self.b.play()
        said = json.loads(graph.written(self.rig.graph, "a.vmdl", "a.skel", {n: (n + ".anim", c.loop) for n, c in self.rig.clips.items()}))
        self.assertEqual([p["Name"] for p in said["parameters"]], ["move_groundspeed", "b_dead", "b_dead_run", "b_attack"])
        known, asked = links(said)
        self.assertEqual(len(known), len(set(known)))
        self.assertLessEqual({a for a in asked if a}, set(known))


def links(said):
    """(identifiers given, identifiers asked for) in a graph."""
    known, asked = [], []

    def walk(v):
        if isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            if set(v) == {"Identifier", "Output"}:
                asked.append(v["Identifier"])
            elif "Identifier" in v:
                known.append(v["Identifier"])
            asked.extend([v["ParameterIdentifier"]] if "ParameterIdentifier" in v else [])
            for x in v.values():
                walk(x)
    walk(said)
    return known, asked


class Skin(unittest.TestCase):
    def test_ears_go_with_the_head_and_the_belly_with_the_trunk(self):
        r = rig.Rig()
        b = beast.Beast(r, (-.56, 0, .64), (.08, 0, .64), (.24, 0, .68), (.38, 0, .66), (.74, 0, .47), ((-.735, 0, .67), (-.80, 0, .45)),
                        ((-.56, .11, .56), (-.55, .115, .37), (-.70, .112, .27), (-.655, .11, 0)), ((.08, .11, .52), (.045, .112, .33), (.052, .108, .165), (.085, .108, 0)))
        spots = np.array([(.36, .17, .88), (0, 0, .35), (.05, .15, .30)])           # top of an ear, belly between the front legs, elbow
        index, w = r.weights(spots, np.zeros(3, int), [b.bones])
        share = [{r.names[i]: x for i, x in zip(*row)} for row in zip(index, w)]
        self.assertGreater(share[0].get("head", 0), .6)
        self.assertGreater(share[1].get("chest", 0) + share[1].get("body", 0), .5)
        self.assertGreater(share[2].get("arm_l", 0) + share[2].get("fore_l", 0), .9)
        nape, w = r.weights(np.array([(.27, 0, .90)]), np.zeros(1, int), [b.bones])            # above the neck: a head thrown up does not fold it
        self.assertLess(w[nape == r.index("head")].sum(), .3)


class Hair(unittest.TestCase):
    def cards(self):
        """Two locks lying back on a flat ground."""
        flat = lambda q: (np.array([q[0], q[1], 0]), np.array([0.0, 0, 1]))
        up = np.array([[0.0, 0, 1]] * 2)
        return hair.cards(np.array([[0.0, 0, 0], [1, 0, 0]]), up, np.array([[-1.0, 0, 0]] * 2), [.1, .2], [.03, .03], [.3, .3], [0, 4], flat, np.random.default_rng(1), 2)

    def test_both_faces_share_their_normals(self):
        c = self.cards()
        self.assertEqual((len(c["points"]), len(c["triangles"])), (24, 16))
        self.assertTrue(np.allclose(c["normals"][:6], c["normals"][6:12]))
        a, b = c["triangles"][0], c["triangles"][4]
        way = lambda t: np.cross(c["points"][t[1]] - c["points"][t[0]], c["points"][t[2]] - c["points"][t[0]])
        self.assertTrue(np.allclose(way(a), -way(b)))

    def test_lies_back_and_leaves_the_skin(self):
        p = self.cards()["points"][:6]
        self.assertTrue((np.diff(p[::2, 0]) < 0).all() and (np.diff(p[::2, 2]) > 0).all())
        self.assertLess(p[0, 2], 0)                                  # rooted in the skin

    def test_picture(self):
        a = hair.picture(np.full((hair.TONES, 3), .2))
        self.assertTrue(all(n & (n - 1) == 0 for n in a.shape[:2]), a.shape)         # s&box refuses any other
        self.assertEqual(a.shape, (hair.LONG, hair.STRIP * hair.SHAPES * hair.TONES, 4))
        self.assertLess(a[:6, :, 3].mean(), 90)                      # no straight edge at the roots
        self.assertLess(a[-3:, :, 3].mean(), 20)

    def test_from_afar(self):
        """Whole locks go, none is cut."""
        c = self.cards()
        p, t = hair.fewer(c, 2)
        self.assertEqual((len(t), set(c["root"][t.ravel()])), (8, {0}))
        self.assertGreater(np.linalg.norm(p[1] - p[0]), np.linalg.norm(c["points"][1] - c["points"][0]) * 1.3)

    def test_palette(self):
        inks = np.concatenate([np.full((9, 3), v) for v in (.1, .2, .3, .4)])
        tones, which = hair.palette(inks)
        self.assertTrue(np.allclose(tones[which], inks))


class Flesh(unittest.TestCase):
    def test_front_and_back(self):
        """A leg thicker behind than in front, wide of its own, its end cut flat."""
        leg = flesh.Limb([(0, 0, 1, .1, .2, .3), (0, 0, 0, .1, .2, .3)], (1, 0, 0), end=.01)
        far = leg.far(np.array([[.2, 0, .5], [-.3, 0, .5], [0, .1, .5], [0, 0, -.01], [0, 0, .5]]))
        self.assertTrue(np.allclose(far[:4], 0, atol=1e-6) and far[4] < 0)

    def test_no_shared_edge(self):
        """A thin wall left by a cut: every edge still has two faces."""
        plate = flesh.Limb([(0, 0, 0, .2, .02, .02), (0, 0, .4, .2, .02, .02)], (1, .4, 0))
        cup = flesh.Limb([(.02, .0, .1, .1, .03, .03), (.02, .0, .3, .1, .03, .03)], (1, .4, 0), .01, True)
        _, q = flesh.surface([plate, cup], .01, .011)
        count = {}
        for f in q.tolist():
            for a, b in zip(f, f[1:] + f[:1]):
                count[min(a, b), max(a, b)] = count.get((min(a, b), max(a, b)), 0) + 1
        self.assertEqual(set(count.values()), {2})


class Gaits(unittest.TestCase):
    def test_paces(self):
        """Each clip is said slower and faster, in order, and one takes over from the other within a fifth."""
        said = [(n, s * f) for n, s, f in graph.paces([("idle", 0), ("walk", .62), ("run", 4.0)])]
        speeds = [s for _, s in said]
        self.assertEqual(speeds, sorted(speeds))
        last, first = max(s for n, s in said if n == "walk"), min(s for n, s in said if n == "run")
        self.assertLess(first / last, 1.2)


class Graphs(unittest.TestCase):
    def test_links_lead_somewhere(self):
        text = graph.written(("toggle", "b_open", "open", "close"), "a.vmdl", "a.skel", {"open": ("o.anim", False), "close": ("c.anim", False)})
        said = json.loads(text)
        known, asked = links(said)
        self.assertEqual(len(known), len(set(known)))
        self.assertLessEqual({a for a in asked if a}, set(known))
        self.assertEqual(said["nodes"][0]["DefaultState"], "Rest")
        self.assertEqual(text, graph.written(("toggle", "b_open", "open", "close"), "a.vmdl", "a.skel", {"open": ("o.anim", False), "close": ("c.anim", False)}))


if __name__ == "__main__":
    unittest.main()
