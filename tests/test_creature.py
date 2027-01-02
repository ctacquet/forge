"""Characters of any skeleton: their joints, their feet on the ground, the files that s&box plays. Without Blender."""
import json
import math
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import numpy as np  # noqa: E402

import creature  # noqa: E402
import fall  # noqa: E402
import graph  # noqa: E402
import hands  # noqa: E402
import person  # noqa: E402
import rig  # noqa: E402
from beast import Said  # noqa: E402
from test_rig import links  # noqa: E402


def kit():
    return types.SimpleNamespace(rig=rig.Rig(), parts=[])


def biped(machine=True):
    c = creature.Creature(kit(), (0, 0, .98), machine=machine)
    c.bone("chest", (0, 0, 1.12), "body", (0, 0, 1.5))
    c.bone("head", (0, 0, 1.62), "chest", (0, 0, 1.85))
    c.leg("leg", [(0, .14, .95), (.05, .16, .52), (-.05, .16, .12), (0, .16, 0)], toe=.18, heel=.1)
    c.arm("arm", [(0, .28, 1.45), (-.04, .36, 1.15), (.06, .38, .88), (.08, .38, .72)])
    c.piston("ram", ("leg_2", (0, .16, .3)), ("leg_1", (.03, .15, .75)))
    return c


def crawler():
    c = creature.Creature(kit(), (0, 0, .45), (.3, 0, .45))
    for name, x in (("hind", -.3), ("mid", 0), ("front", .28)):
        c.leg(name, [(x, .18, .45), (x * 1.3, .45, .70), (x * 1.8, .80, 0)])
    return c


def roller():
    c = creature.Creature(kit(), (0, 0, .5))
    c.wheel("big", (-.2, .25, .2), .2)
    c.wheel("small", (.25, .2, .1), .1)
    return c


def mixed(own, one, two):
    """The pose half way between two."""
    out = {}
    for bone in own.names[1:]:
        (a, m), (b, n) = (p.get(bone, ((0, 0, 0), (0, 0, 0))) for p in (one, two))
        a, b = (np.array(v) if np.ndim(v) == 2 else rig.turned(v) for v in (a, b))
        out[bone] = a @ fall.turning(fall.turned_by((a.T @ b)[None])[0] / 2), (np.array(m, float) + n) / 2
    return out


def placed(c, clip, t, bone, point):
    places, turns = c.rig.world(clip, t)
    i = c.rig.index(bone)
    return places[i] + turns[i] @ (np.array(point) - c.rig.at[i])


class Skeletons(unittest.TestCase):
    def test_said_on_the_left_made_on_both(self):
        c = biped()
        for bone in ("leg_1", "leg_3", "arm_2", "ram_a"):
            left, right = (c.rig.at[c.rig.index(f"{bone}_{s}")] for s in "lr")
            np.testing.assert_allclose(left * (1, -1, 1), right)
        self.assertEqual(c.rig.names[c.rig.up[c.rig.index("arm_1_r")]], "chest")
        with self.assertRaisesRegex(rig.RigError, "left"):
            crawler().leg("more", [(0, -.2, .4), (.1, -.3, .3), (0, -.3, 0)])

    def test_what_cannot_bend_is_said(self):
        with self.assertRaisesRegex(rig.RigError, "straight"):
            crawler().leg("post", [(0, .2, .4), (0, .2, .2), (0, .2, 0)])
        with self.assertRaisesRegex(rig.RigError, "same place"):
            crawler().leg("post", [(0, .2, .4), (0, .2, .4), (0, .2, 0)])

    def test_a_chain_reaches_what_it_can(self):
        chain = creature.Chain([(0, 0, 1), (.1, 0, .6), (-.05, 0, .3), (0, 0, 0)], "leg")
        for to in ((0, 0, -.9), (.3, .1, -.6), (-.2, -.2, -.7)):
            first, joints, missing = chain.aim(np.array(to))
            turn, at = first, first @ chain.spans[0]
            for j, span in zip(joints, chain.spans[1:]):
                turn = turn @ j
                at = at + turn @ span
            np.testing.assert_allclose(at, to, atol=1e-4)
            self.assertEqual(missing, 0)
        self.assertAlmostEqual(chain.aim(np.array((0, 0, -2.0)))[2], 2 - chain.long, places=5)


class Movements(unittest.TestCase):
    def test_feet_on_the_ground_do_not_slide(self):
        for make, most in ((biped, .02), (crawler, .02)):
            c = make()
            c.walk(1.0 if make is biped else .5)
            for name, (ahead, left) in c.goes.items():
                clip = c.rig.clips[name]
                for leg in c.legs:
                    soles = np.array([placed(c, clip, t, leg.bones[-1], leg.sole) for t in np.linspace(0, 1, 121)])
                    self.assertGreater(soles[:, 2].min(), -.004, (name, leg.key))
                    down = (soles[1:, 2] < .001) & (soles[:-1, 2] < .001)
                    self.assertGreater(down.sum(), 10, (name, leg.key))
                    pace = np.diff(soles, axis=0)[down, :2] * 120 / clip.seconds + (ahead, left)
                    self.assertLess(np.median(np.linalg.norm(pace, axis=1)), most, (name, leg.key))

    def test_soles_that_slide_are_said(self):
        c = biped()
        c.walk(1.0, ways=1)
        c.idle()
        c.attack()
        points, which = [], []
        for leg in c.legs:
            for x in np.linspace(-leg.heel, leg.toe, 8):
                points.append(leg.sole + (x, 0, 0))
                which.append(c.rig.index(leg.bones[-1]))
        points = np.array(points)
        said = lambda: [w for w in c.rig.problems(points, (np.array(which)[:, None], np.ones((len(which), 1))))[1] if "slides" in w]
        self.assertEqual(said(), [])
        c.rig.paces["walk"] = (1.4, 0.0)                     # the game moves it faster than its feet go
        self.assertEqual(len(said()), 1)
        self.assertIn("walk", said()[0])

    def test_the_ways_are_at_the_same_pace(self):
        for make in (biped, crawler):
            c = make()
            c.walk(.8)
            self.assertEqual(len(c.goes), 8)
            self.assertEqual(len({round(c.rig.clips[n].seconds, 6) for n in c.goes}), 1)

    def test_two_ways_mixed_do_not_slide(self):
        """What s&box does between two ways: every joint half way between the two clips. Not from the side to behind it: the hips of two legs change side there."""
        for make in (biped, crawler):
            c = make()
            c.walk(1.0)
            for one, two in (("walk", "walk_front_left"), ("walk_front_left", "walk_left"), ("walk_back_left", "walk_back")):
                a, b = c.rig.clips[one], c.rig.clips[two]
                want = (np.array(c.goes[one]) + c.goes[two]) / 2
                poses = [c.rig.world(Said(mixed(c.rig, a.pose(t), b.pose(t)))) for t in np.linspace(0, 1, 49)]
                slides = []
                for leg in c.legs:
                    i = c.rig.index(leg.bones[-1])
                    under = [leg.sole + (leg.toe, 0, 0), leg.sole - (leg.heel, 0, 0), leg.sole] if leg.held else [leg.sole]
                    at = np.array([[p[i] + r[i] @ (q - c.rig.at[i]) for q in under] for p, r in poses])
                    low = at[..., 2].argmin(1)
                    slides += [np.linalg.norm((at[f + 1, k] - at[f, k])[:2] * 48 / a.seconds + want) for f, k in enumerate(low[:-1]) if at[f, k, 2] < .02]
                self.assertLess(np.median(slides), .1, (one, two))

    def test_feet_pass_beside_each_other_sideways(self):
        c = biped()
        c.walk(1.0)
        for name in ("walk_left", "walk_right"):
            for t in np.linspace(0, 1, 25):
                left, right = (placed(c, c.rig.clips[name], t, leg.bones[-1], leg.last) for leg in c.legs)
                self.assertGreater(abs(left[0] - right[0]), .23, (name, t))

    def test_four_ways(self):
        c = biped()
        c.walk(1.0, ways=4)
        self.assertEqual({n: tuple(round(x, 6) + 0 for x in v) for n, v in c.goes.items()}, {"walk": (1, 0), "walk_back": (-1, 0), "walk_left": (0, 1), "walk_right": (0, -1)})

    def test_wheels_turn_as_they_go(self):
        c = roller()
        c.walk(1.0, ways=1)
        clip = c.rig.clips["walk"]
        self.assertAlmostEqual(clip.seconds, 2 * math.pi * .2)
        top = placed(c, clip, .05, "big_l", (-.2, .25, .4))
        self.assertGreater(top[0], -.2)                  # its top goes ahead

    def test_a_piston_holds_at_both_ends(self):
        c = biped()
        c.run(3.0, ways=1)
        clip = c.rig.clips["run"]
        for t in (.1, .4, .8):
            places, turns = c.rig.world(clip, t)
            a, b = (c.rig.index(f"ram_{e}_l") for e in "ab")
            way = turns[a] @ (c.rig.at[b] - c.rig.at[a])
            to = places[b] - places[a]
            self.assertGreater(way @ to / np.linalg.norm(way) / np.linalg.norm(to), .9999)

    def test_an_arm_goes_where_told(self):
        c = biped()
        c.act("reach", 1.0, [(0, {}), (.5, {"arm_r": (.40, -.30, 1.40)}), (1, {})])
        wrist = placed(c, c.rig.clips["reach"], .5, "arm_3_r", c.arms[1].last)
        np.testing.assert_allclose(wrist, (.40, -.30, 1.40), atol=1e-3)
        self.assertIn("arm_1_r", c.acts[0][2])
        self.assertNotIn("leg_1_l", c.acts[0][2])        # plays over the walk
        with self.assertRaisesRegex(rig.RigError, "cannot reach"):
            c.act("far", 1.0, [(0, {}), (.5, {"arm_r": (3, 0, 1)})])
        with self.assertRaisesRegex(rig.RigError, "no wing"):
            c.act("fly", 1.0, [(0, {}), (.5, {"wing": (0, 9, 0)})])
        with self.assertRaisesRegex(rig.RigError, "in order"):
            c.act("late", 1.0, [(0, {}), (1.5, {"head": (0, 9, 0)})])

    def test_a_blow_is_quickest_when_it_lands(self):
        c = biped()
        c.attack()
        clip = c.rig.clips["attack"]
        fist = np.array([placed(c, clip, f / (clip.frames - 1), "arm_3_r", c.arms[1].sole) for f in range(clip.frames)])
        steps = np.linalg.norm(np.diff(fist, axis=0), axis=1)
        self.assertAlmostEqual((steps.argmax() + 1) / (clip.frames - 1), .48, delta=.04)
        self.assertLess(steps[steps.argmax() + 1], .2 * steps.max())
        with self.assertRaisesRegex(rig.RigError, "none of its keys"):
            c.act("miss", 1.0, [(0, {}), (.5, {"arm_r": (.40, -.30, 1.40)}), (1, {})], hit=.4)

    def test_it_does_not_stop_at_each_key(self):
        c = biped()
        c.act("rise", 1.5, [(0, {}), (.5, {"chest": (0, 10, 0)}), (1, {"chest": (0, 20, 0)}), (1.5, {})], late=0)
        lean = [c.rig.clips["rise"].pose(t / 1.5)["chest"][0][1] for t in (.48, .5, .52)]
        self.assertAlmostEqual(lean[1], 10)
        self.assertGreater(lean[2] - lean[0], .4)

    def test_the_head_comes_after_the_chest(self):
        c = biped(machine=False)
        c.act("nod", 1.0, [(0, {}), (.5, {"chest": (0, 10, 0), "head": (0, 10, 0)}), (1, {})])
        pose = c.rig.clips["nod"].pose(.25)
        self.assertLess(pose["head"][0][1], pose["chest"][0][1])
        self.assertAlmostEqual(c.rig.clips["nod"].pose(1.0)["head"][0][1], 0)

    def test_hurt_plays_over_the_walk(self):
        c = biped()
        c.hurt()
        parameter, clip, bones = c.acts[0]
        self.assertEqual((parameter, clip), ("b_hurt", "hurt"))
        self.assertIn("head", bones)
        self.assertNotIn("leg_1_l", bones)
        d = crawler()
        d.hurt()
        self.assertIsNone(d.acts[0][2])                  # no chest: its whole body

    def test_in_the_air_its_arms_are_off_its_legs(self):
        c = biped()
        c.jump()
        hand = placed(c, c.rig.clips["air"], 0, "arm_3_l", c.arms[0].sole)
        self.assertGreater(hand[1], c.arms[0].sole[1])

    def test_it_bends_where_it_comes_down(self):
        for make in (biped, crawler):
            c = make()
            c.land()
            low = lambda t: c.rig.world(c.rig.clips["land"], t)[0][c.rig.index("body")][2]
            feet = [placed(c, c.rig.clips["land"], t, g.bones[-1], g.sole) for t in (0, .2, .5, 1) for g in c.legs]
            self.assertLess(low(.2), low(1) - .10 * c.tall)
            self.assertLess(max(abs(a - b) for p, g in zip(feet, c.legs * 4) for a, b in zip(p, g.sole)), .01)

    def test_a_joint_that_flips_is_said(self):
        r = rig.Rig()
        r.bone("arm", (0, 0, 1))
        r.clip("smooth", 1.0, lambda t: {"arm": (0, 90 * t, 0)})
        r.clip("flips", 1.0, lambda t: {"arm": (0, 90 * (t > .5), 0)})
        self.assertIsNone(r.jolt(r.clips["smooth"]))
        self.assertEqual(r.jolt(r.clips["flips"])[0], "arm")

    def test_flesh_moves_too(self):
        c = biped(machine=False)
        c.idle()
        c.walk(1.0, ways=1)
        self.assertEqual(set(c.goes), {"idle", "walk"})


class Hands(unittest.TestCase):
    """A right and a left hand laid flat, their fingers a little bent at rest."""
    def person(self):
        names, up, at = ["root"], [-1], [(0, 0, 0)]
        for s, k in (("R", -1), ("L", 1)):
            names.append(f"hand_{s}")
            up.append(0)
            at.append((0, k * .3, 1))
            for f, y in (("index", .03), ("middle", .01), ("ring", -.01), ("pinky", -.03), ("thumb", .05)):
                for j, (x, z) in enumerate(((.09, 0), (.13, -.005), (.155, -.012))):
                    x -= .06 * (f == "thumb")
                    names.append(f"finger_{f}_{j}_{s}")
                    up.append(names.index(f"finger_{f}_{j - 1}_{s}" if j else f"hand_{s}"))
                    at.append((x, k * (.3 - y), 1 + z))      # palms down, thumbs towards the middle
        p = person.Person.__new__(person.Person)
        p.rig, p.names = rig.Rig(), names
        p.rig.adopt(names, up, at, [np.eye(3)] * len(names), None, 100)
        return p

    def tip(self, p, s, finger, shape):
        """Where the end of a finger is from its wrist: along the hand, towards the thumb, out of the palm."""
        bent, axes = p.hand(s, shape, .25, .25), p.palm(s)[2]
        turns = bent @ axes.T * np.linalg.det(axes)
        said = {f"finger_{f}_{j}_{s}": hands.turn(turns[i, j]) for i, f in enumerate(hands.FINGERS) for j in range(3)}
        places, whole = p.rig.world(Said({b: (t, (0, 0, 0)) for b, t in said.items()}))
        i = p.rig.index(f"finger_{finger}_2_{s}")
        end = places[i] + whole[i] @ (p.at(f"finger_{finger}_2_{s}") - p.at(f"finger_{finger}_1_{s}"))
        return axes.T @ (end - p.at(f"hand_{s}"))

    def test_shapes(self):
        p = self.person()
        for s in "RL":
            self.assertGreater(self.tip(p, s, "index", "point")[0], .16)
            for f in ("middle", "ring", "pinky"):
                along, _, out = self.tip(p, s, f, "point")
                self.assertLess(along, .12)
                self.assertGreater(out, 0)
            self.assertGreater(self.tip(p, s, "thumb", "thumbs_up")[1], .09)
            np.testing.assert_allclose(self.tip(p, "R", "index", "ok"), self.tip(p, "L", "index", "ok"), atol=1e-6)      # a mirror
            self.assertLess(np.linalg.norm(self.tip(p, s, "index", "ok") - self.tip(p, s, "thumb", "ok")), .04)

    def test_the_thumb_holds_the_folded_finger(self):
        p = self.person()
        for shape, finger in hands.HELD.items():
            axes = p.palm("R")[2]
            joints = {f: [axes.T @ (p.at(f"finger_{f}_{j}_R") - p.at("hand_R")) for j in range(3)] for f in hands.FINGERS}
            bent, ways = p.hand("R", shape, 0, 0), {}
            for f, at in joints.items():
                ways[f] = [person.unit(at[1] - at[0]), person.unit(at[2] - at[1]), person.unit(at[2] - at[1])]
            at = {f: hands.chain([hands.turn(d) for d in bent[i]], ways[f], joints[f]) for i, f in enumerate(hands.FINGERS)}
            far = {f: min(hands.apart(*at["thumb"][2:], *at[f][j:j + 2]) for j in range(3)) for f in hands.FINGERS[:4]}
            self.assertAlmostEqual(far[finger], hands.THICK, 2, shape)
            self.assertGreater(min(far.values()), .8 * hands.THICK, shape)

    def test_an_unknown_shape(self):
        with self.assertRaisesRegex(rig.RigError, "thumbs_up"):
            self.person().hand("R", "claw", 0, 0)


class Files(unittest.TestCase):
    def made(self, make):
        c = make()
        c.idle()
        c.walk(.8)
        (c.jump(), c.land()) if c.legs else None
        c.attack()
        c.play()
        return c

    def test_every_link_of_the_graph_leads_somewhere(self):
        for make in (biped, crawler, roller):
            c = self.made(make)
            text = graph.written(c.rig.graph, "a.vmdl", "a.skel", {n: (n + ".anim", k.loop) for n, k in c.rig.clips.items()})
            known, asked = links(json.loads(text))
            self.assertTrue(asked, make.__name__)
            self.assertLessEqual(set(asked) - {None}, set(known), make.__name__)
            for word in ("move_x", "move_y", "b_attack"):
                self.assertIn(word, text)

    def test_what_plays_over_the_walk_is_in_the_skeleton(self):
        c = self.made(biped)
        text = graph.skeleton("a.dmx", c.rig.masks, c.rig.names)
        self.assertIn('m_ID = "only_attack"', text)
        self.assertEqual(text.count("{"), text.count("}"))
        self.assertNotIn("m_boneMaskSetDefinitions", graph.skeleton("a.dmx"))

    def test_a_player(self):
        source = json.loads((ROOT / "templates" / "player.json").read_text(encoding="utf-8"))
        root = graph.player(source, "robot", "models/robot.vmdl", "models/robot.ag", (.5, 2.0), (1.25, 3.4))
        text = json.dumps(root)
        self.assertIn("models/robot.ag", text)
        self.assertNotIn("citizen_human", text)
        self.assertNotIn("Sandbox.Dresser", text)
        said = next(c for c in root["Components"] if c["__type"].endswith("PlayerController"))
        self.assertEqual((said["WalkSpeed"], said["RunSpeed"]), (49, 134))
        self.assertEqual((said["BrakePower"], said["__version"]), (.25, 1))


if __name__ == "__main__":
    unittest.main()
