"""The human of s&box: clothes cut on its own body, and gestures of its own bones. The body stays s&box's: it is read in the installed game, and only
the clothes and the gestures are written.

Places are in metres, x forward, y left, z up, for the body as it stands at rest: arms a little apart, 1.8 m tall."""
import math
import os
import re
import sys
from pathlib import Path

import numpy as np

import fbx
import rig as R

BODY = "addons/citizen/Assets/models/citizen_human/citizen_human_male_REF.fbx"
MODEL, SKEL, GRAPH = "models/citizen_human/human.vmdl", "models/citizen_human/animgraphs/human.skel", "models/citizen_human/animgraphs/human.ag"
UNIT = 100                      # its files are in centimetres; human.skel brings them to inches
ZONES = {"torso": ("pelvis", "spine", "clavicle"), "neck": ("neck",), "head": ("head", "jaw", "eye"), "arms": ("arm_",), "hands": ("hand", "finger"), "legs": ("leg_",),
         "feet": ("ankle", "ball", "foot")}
NOT_SKIN = re.compile(r"eye|lash|teeth|tongue|jaw|mouth|lod[1-9]", re.I)
# beside the body, a little bent: what a gesture starts from
REST = dict(right=(.04, -.27, .86), left=(.04, .27, .86), right_elbow=(-.6, -1, -.2), left_elbow=(-.6, 1, -.2), right_fingers=(.15, .05, -1), left_fingers=(.15, -.05, -1),
            right_palm=(0, 1, 0), left_palm=(0, -1, 0), right_fist=.25, left_fist=.25, head=(0, 0, 0), lean=(0, 0, 0))


def whole(said):
    """All that a pose says; an index finger does as its fist unless told."""
    p = {**REST, **said}
    return {"right_index": p["right_fist"], "left_index": p["left_fist"], **p}


def game(project_says=None):
    """Where s&box is installed."""
    places = [project_says, os.environ.get("SBOX")]
    if sys.platform == "win32":
        import winreg
        steam = []
        for root, key, name in ((winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"), (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath")):
            try:
                with winreg.OpenKey(root, key) as k:
                    steam.append(Path(winreg.QueryValueEx(k, name)[0]))
            except OSError:
                pass
        for s in list(steam):
            listed = s / "steamapps" / "libraryfolders.vdf"
            if listed.exists():
                steam += [Path(p.replace("\\\\", "\\")) for p in re.findall(r'"path"\s+"([^"]+)"', listed.read_text(encoding="utf-8", errors="replace"))]
        places += [s / "steamapps" / "common" / "sbox" for s in steam]
    for p in places:
        if p and (Path(p) / BODY).exists():
            return Path(p)
    raise R.RigError("a person needs the body that comes with s&box, and the game is not found: say where it is with \"game\" in forge.json, or $SBOX")


def unit(v):
    v = np.array(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def frame(way, side):
    """Three axes: the first along `way`, the second as near to `side` as it can."""
    a = unit(way)
    b = np.array(side, float) - a * (a @ side)
    if np.linalg.norm(b) < 1e-6:
        b = np.cross(a, (0, 0, 1) if abs(a[2]) < .9 else (1, 0, 0))
    b = unit(b)
    return np.stack([a, b, np.cross(a, b)], 1)


def about(axis, degrees):
    a, c, s = unit(axis), math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + s * k + (1 - c) * k @ k


class Person:
    def __init__(self, rig, file):
        said = fbx.read(file)
        skins = [m for n, m in said["meshes"].items() if not NOT_SKIN.search(n)]
        if not skins:
            raise R.RigError(f"{file}: no skin in it")
        start = np.cumsum([0] + [len(m["points"]) for m in skins])
        self.points = np.concatenate([m["points"] for m in skins])
        self.faces = np.concatenate([m["faces"] + s for m, s in zip(skins, start)])
        self.index, self.weight = (np.concatenate([m[k] for m in skins]) for k in ("index", "weight"))
        self.rig, self.names = rig, said["names"]
        rig.adopt(said["names"], said["up"], said["at"], said["rest"], (self.points, self.index, self.weight), UNIT)
        self.bones = tuple(self.names[i] for i in np.unique(self.index[self.weight > .02]))
        self.gestures = {}

    def at(self, bone):
        return self.rig.at[self.rig.index(bone)]

    def zone(self, *zones):
        """Which points of the skin are of these parts of the body."""
        wanted = tuple(w for z in zones for w in ZONES[z])
        named = np.array([n.lower().startswith(wanted) for n in self.names])
        return named[self.index[:, 0]]

    def across(self, bone, to, share):
        """(place, way) of a cut square to a limb, at a share of the way from a bone to another: what is past it goes."""
        a, b = self.at(bone), self.at(to)
        return tuple(a + (b - a) * share), tuple(unit(b - a))

    # ---- gestures
    def limits(self, s):
        """(shoulder, elbow, wrist) at rest and the lengths of an arm."""
        a, b, c = (self.at(f"{n}_{s}") for n in ("arm_upper", "arm_lower", "hand"))
        return a, b, c, np.linalg.norm(b - a), np.linalg.norm(c - b)

    def arm(self, s, hand, elbow, fingers, palm, fist, index, name):
        """Turns of the bones of one arm that bring the wrist to a place. elbow: which way it points; fingers, palm: which way they look."""
        a, b, c, upper, lower = self.limits(s)
        to = np.array(hand, float) - a
        far = np.linalg.norm(to)
        if far > (upper + lower) * 1.02 or far < abs(upper - lower) * 1.05 + .02:
            raise R.RigError(f"{name}: the {'right' if s == 'R' else 'left'} hand cannot reach {tuple(round(float(v), 2) for v in hand)}: {far:.2f} m from the shoulder, the arm does {upper + lower:.2f}")
        far = min(far, (upper + lower) * .9995)
        along = (upper ** 2 - lower ** 2 + far ** 2) / (2 * far)
        f = frame(to, elbow)
        bent = a + f[:, 0] * along + f[:, 1] * math.sqrt(max(upper ** 2 - along ** 2, 0))
        wrist = a + f[:, 0] * far
        was = b - (a + unit(c - a) * ((b - a) @ unit(c - a)))                    # the way the elbow points at rest
        side, now = np.cross(c - a, was), np.cross(to, f[:, 1])
        one = frame(bent - a, now) @ frame(b - a, side).T
        two = frame(wrist - bent, now) @ frame(c - b, side).T
        first, last = self.at(f"finger_index_0_{s}"), self.at(f"finger_pinky_0_{s}" if f"finger_pinky_0_{s}" in self.names else f"finger_ring_0_{s}")
        ahead = (first + last) / 2 - c
        face = np.cross(ahead, last - first) * (1 if s == "R" else -1)           # out of the palm
        three = frame(fingers, palm) @ frame(ahead, face).T
        out = {f"arm_upper_{s}": one, f"arm_lower_{s}": one.T @ two, f"hand_{s}": two.T @ three}
        # the forearm turns with the hand, half on its way: the skin does not wring at the wrist
        turn = two.T @ three
        axis = unit(c - b)
        angle = math.degrees(2 * math.atan2(np.array([turn[2, 1] - turn[1, 2], turn[0, 2] - turn[2, 0], turn[1, 0] - turn[0, 1]]) @ axis / 2, 1 + np.trace(turn)) if 1 + np.trace(turn) > 1e-6 else 0)
        for n, share in ((f"arm_lower_{s}_twist0", .35), (f"arm_lower_{s}_twist1", .75)):
            if n in self.names:
                out[n] = about(axis, angle * share)
        hinge = np.cross(ahead, face)
        for n in self.names:
            got = re.fullmatch(rf"finger_(\w+)_([012])_{s}", n)
            if got:
                thumb = got[1] == "thumb"
                out[n] = about(hinge, (index if got[1] == "index" else fist) * (18 if thumb else (70, 85, 55)[int(got[2])]))
        return out

    def posed(self, said, name="pose"):
        """{bone: turn} of a pose: see REST for what it may say; the rest of the body stays as at rest."""
        unknown = set(said) - set(whole({}))
        if unknown:
            raise R.RigError(f"{name}: a pose knows no {', '.join(sorted(unknown))}: {', '.join(whole({}))}")
        p = whole(said)
        out = {}
        for s, side in (("R", "right"), ("L", "left")):
            out.update(self.arm(s, p[side], p[f"{side}_elbow"], p[f"{side}_fingers"], p[f"{side}_palm"], p[f"{side}_fist"], p[f"{side}_index"], name))
        spine = [n for n in ("spine_0", "spine_1", "spine_2") if n in self.names]
        out.update({n: tuple(v / len(spine) for v in p["lean"]) for n in spine})
        neck = [n for n in ("neck_0", "head") if n in self.names]
        out.update({n: tuple(v / len(neck) for v in p["head"]) for n in neck})
        return out

    def gesture(self, name, seconds, poses, loop=False):
        """A movement of the upper body, played over whatever the legs do. poses: [(second, {what differs from REST})]; hands go to places, in metres,
        that move along with the trunk."""
        keys = [(t, {k: np.array(v, float) for k, v in whole(p).items()}) for t, p in poses]
        for t, p in poses:
            self.posed(p, f"{name} at {t:g} s")
        if [t for t, _ in keys] != sorted(t for t, _ in keys) or keys[-1][0] > seconds:
            raise R.RigError(f"{name}: its poses must go in order and end by {seconds} s")

        def moves(share):
            t = share * seconds
            for (a, was), (b, then) in zip(keys, keys[1:]):
                if t <= b:
                    k = min(1, max(0, (t - a) / (b - a)))
                    k = k * k * (3 - 2 * k)
                    return self.posed({n: was[n] + (then[n] - was[n]) * k for n in was}, name)
            return self.posed(keys[-1][1], name)
        self.rig.clip(name, seconds, moves, loop)
        self.gestures[f"b_{name}"] = name
        self.rig.graph = ("gestures", [(p, c) for p, c in self.gestures.items()])


def patches(bm, through=lambda e: True):
    """The faces, by groups that hold together; through(edge): whether one goes on past an edge."""
    left, groups = set(bm.faces), []
    while left:
        one, todo = set(), [left.pop()]
        while todo:
            f = todo.pop()
            one.add(f)
            for e in f.edges:
                for g in e.link_faces if through(e) else ():
                    if g in left:
                        left.discard(g)
                        todo.append(g)
        groups.append(one)
    return groups


def cloth(person, zones, cuts, gap, thick, smooth, tris, loose):
    """(points, faces) of a garment: the skin of these zones, cut, smoothed, held off the body, and given a back."""
    import bmesh
    from mathutils.bvhtree import BVHTree
    body = BVHTree.FromPolygons(person.points.tolist(), person.faces.tolist())
    mine = person.zone(*zones)
    bm = bmesh.new()
    made = [bm.verts.new(p) for p in person.points.tolist()]
    for f in person.faces[mine[person.faces].any(1)].tolist():
        if len(set(f)) == 3 and not bm.faces.get([made[i] for i in f]):
            bm.faces.new([made[i] for i in f])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-4)
    # the parts of the body overlap at the waist: the hidden flap goes, so that no edge has three faces
    while any(len(e.link_faces) > 2 for e in bm.edges):
        on = [g for g in patches(bm, lambda e: len(e.link_faces) == 2) if any(len(e.link_faces) > 2 for f in g for e in f.edges)]
        bmesh.ops.delete(bm, geom=list(min(on, key=len)), context="FACES")
    for _ in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    for at, way in cuts:
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5, plane_co=at, plane_no=way, clear_outer=True)
    if not bm.faces:
        raise R.RigError("the cuts leave nothing of the cloth")
    # crumbs the cuts left apart
    groups = patches(bm)
    most = max(len(g) for g in groups)
    bmesh.ops.delete(bm, geom=[f for g in groups if len(g) < most * .05 for f in g], context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    if len(bm.faces) * 2 > tris:                             # half for the outside, half for the inside
        import bpy
        me = bpy.data.meshes.new("cloth")
        bm.to_mesh(me)
        ob = bpy.data.objects.new("cloth", me)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio, m.use_collapse_triangulate = tris / 2 / len(bm.faces), True
        bm.clear()
        bm.from_mesh(bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())))
        bpy.data.objects.remove(ob)
        bm.normal_update()

    def off(v, least):
        """Moved out until it is `least` metres from the skin."""
        for _ in range(4):
            hit, n, _, d = body.find_nearest(v)
            d = math.copysign(d, (v - hit).dot(n))
            if d >= least * .98:
                break
            v = v + n * (least - d)
        return v
    out = []
    for v in bm.verts:
        more = gap + (loose(*v.co) if loose else 0)
        out.append(off(v.co + v.normal * more, more * .8))
    for v, p in zip(list(bm.verts), out):
        v.co = p
    for _ in range(2):
        bmesh.ops.smooth_vert(bm, verts=[v for v in bm.verts if not v.is_boundary], factor=.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    bm.verts.index_update()
    top = np.array([v.co for v in bm.verts])
    low = np.array([off(v.co - v.normal * thick, gap * .25) for v in bm.verts])
    f = np.array([[v.index for v in t.verts] for t in bm.faces])
    n = len(top)
    faces = [*f.tolist(), *(f[:, ::-1] + n).tolist()]
    for e in bm.edges:
        if e.is_boundary:
            loop = e.link_loops[0]
            a, b = loop.vert.index, loop.link_loop_next.vert.index
            faces += [[b, a, a + n], [b, a + n, b + n]]
    bm.free()
    return np.concatenate([top, low]), faces
