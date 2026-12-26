"""A stand-in for the human that ships with s&box, which is not ours to put here: same bone names and about the same joints, a crude body, as an FBX."""
import math
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import flesh  # noqa: E402
import rig  # noqa: E402

MIDDLE = [("root_IK", None, (0, 0, 0)), ("pelvis", None, (.005, 0, .93)), ("spine_0", "pelvis", (0, 0, 1.01)), ("spine_1", "spine_0", (0, 0, 1.122)), ("spine_2", "spine_1", (0, 0, 1.235)),
          ("neck_0", "spine_2", (-.012, 0, 1.452)), ("head", "neck_0", (.023, 0, 1.535))]
SIDE = [("clavicle", "spine_2", (0, .03, 1.40)), ("arm_upper", "clavicle", (-.028, .186, 1.366)), ("arm_lower", "arm_upper", (-.05, .347, 1.153)), ("hand", "arm_lower", (.029, .512, .986)),
        ("finger_index_0", "hand", (.075, .56, .915)), ("finger_index_1", "finger_index_0", (.09, .58, .885)), ("finger_pinky_0", "hand", (.0, .585, .905)),
        ("leg_upper", "pelvis", (-.007, .10, .886)), ("leg_lower", "leg_upper", (-.015, .146, .481)), ("ankle", "leg_lower", (-.049, .189, .092)), ("ball", "ankle", (.056, .208, .009)),
        ("arm_upper_twist0", "arm_upper", (-.03, .20, 1.35)), ("arm_lower_twist1", "arm_lower", (0, .45, 1.05)), ("hand_IK_target", "root_IK", (.029, .512, .986))]


def named(n, s):
    return f"hand_{s}_IK_target" if n == "hand_IK_target" else n.replace("_twist", f"_{s}_twist") if "twist" in n else f"{n}_{s}"


def bones():
    out = [(n, p, np.array(at, float)) for n, p, at in MIDDLE]
    for s, k in (("L", 1), ("R", -1)):
        middle = {n for n, *_ in MIDDLE}
        out += [(named(n, s), p if p in middle else named(p, s), np.array([at[0], k * at[1], at[2]])) for n, p, at in SIDE]
    return out


def turn(i):
    """Bones of others are never straight."""
    return Matrix.Rotation(.7 * i + .3, 3, Vector((math.sin(i), math.cos(2 * i), .5)).normalized())


def write(path):
    """x forward, y left, z up here; the file looks along -y, as Facepunch's does once in Blender."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    points, faces = flesh.surface((
        [(0, 0, .88, .10, .16), (0, 0, 1.05, .10, .14), (0, 0, 1.25, .12, .16), (0, 0, 1.38, .10, .16), (-.01, 0, 1.46, .06, .06), (.02, 0, 1.55, .075, .07), (.02, 0, 1.70, .09, .08)],
        [(-.02, .12, 1.38, .06, .06), (-.028, .186, 1.366, .055, .055), (-.05, .347, 1.153, .043, .043), (.029, .512, .986, .032, .032), (.075, .575, .90, .03, .02)],
        [(0, .10, .88, .085, .085), (-.015, .146, .481, .055, .055), (-.049, .189, .10, .042, .042), (.09, .21, .035, .04, .035)]), .05, .02)
    said = bones()
    way = Matrix(((0, 1, 0), (-1, 0, 0), (0, 0, 1)))                      # ours to Blender's
    arm = bpy.data.armatures.new("rig")
    ob = bpy.data.objects.new("rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    for i, (n, p, at) in enumerate(said):
        b = arm.edit_bones.new(n)
        b.tail = (0, .05, 0)
        b.matrix = Matrix.Translation(way @ Vector(at)) @ (way @ turn(i)).to_4x4()
        b.parent = arm.edit_bones[p] if p else None
    bpy.ops.object.mode_set(mode="OBJECT")
    me = bpy.data.meshes.new("body")
    me.from_pydata([way @ Vector(p) for p in points.tolist()], [], faces.tolist())
    body = bpy.data.objects.new("body", me)
    bpy.context.scene.collection.objects.link(body)
    body.parent = ob
    body.modifiers.new("a", "ARMATURE").object = ob
    r = rig.Rig()
    names = [n for n, *_ in said]
    r.adopt(names, [names.index(p) if p else -1 for _, p, _ in said], [at for *_, at in said], [np.eye(3)] * len(said), None, 100)
    pull = [n for n in names if "IK" not in n]
    index, weight = r.weights(points, np.zeros(len(points), int), [pull])
    for i, n in enumerate(names):
        g = body.vertex_groups.new(name=n)
        for v, w in zip(*np.nonzero(index == i)):
            if weight[v, w]:
                g.add([int(v)], float(weight[v, w]), "ADD")
    bpy.ops.export_scene.fbx(filepath=str(path), add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", axis_forward="-Z", axis_up="Y", bake_anim=False)
    return said


# the arms of the first person: the right one, the left mirrors it
HAND = {"index": [(.06, -.53, -.53), (.09, -.575, -.575), (.10, -.592, -.614), (.106, -.594, -.643)], "middle": [(.047, -.537, -.53), (.068, -.582, -.58), (.074, -.598, -.632), (.077, -.596, -.664)],
        "ring": [(.034, -.535, -.532), (.043, -.578, -.587), (.047, -.592, -.631), (.050, -.59, -.662)], "pinky": [(.023, -.53, -.535), (.021, -.566, -.591), (.022, -.573, -.628), (.024, -.573, -.651)],
        "thumb": [(.066, -.512, -.54), (.10, -.524, -.57), (.116, -.537, -.60)]}


def arm_bones():
    """[(name, parent, place, turn)]: x along each bone, y towards the index, and the fingers close about y."""
    out = [("root", None, (0, 0, -.2), np.eye(3))]
    for s, k in (("R", 1), ("L", -1)):
        chain = [("clavicle", "root", (-.036, -.02, -.134), (-.036, -.16, -.134)), ("arm_upper", "clavicle", (-.036, -.16, -.134), (-.049, -.34, -.344)),
                 ("arm_lower", "arm_upper", (-.049, -.34, -.344), (.033, -.517, -.522)), ("hand", "arm_lower", (.033, -.517, -.522), (.068, -.582, -.58)),
                 ("arm_lower_twist1", "arm_lower", (-.021, -.399, -.403), (.033, -.517, -.522)), ("hold", "hand", (.055, -.5, -.609), (.155, -.5, -.609))]
        for f, joints in HAND.items():
            names = [f"finger_{f}_{n}" for n in ("meta", 0, 1, 2)][4 - len(joints):]
            ends = [*joints[1:], 2 * np.array(joints[-1]) - joints[-2]]
            chain += [(n, p, a, b) for n, p, a, b in zip(names, ["hand", *names], joints, ends)]
        for n, p, a, b in chain:
            a, b = (np.array(v, float) * (1, k, 1) for v in (a, b))
            x = (b - a) / np.linalg.norm(b - a)
            y = np.array((1.0, 0, 0)) if n != "hold" else np.array((0, 1.0, 0))
            y = y - x * (x @ y)
            y /= np.linalg.norm(y)
            out.append((named(n, s), p if p == "root" else named(p, s), a, np.stack([x, y, np.cross(x, y)], 1)))
    return [*out, ("camera", None, (0, 0, 0), np.eye(3)), ("weapon_root", None, (-.1, 0, 0), np.eye(3)), ("weapon_root_children", "weapon_root", (-.1, 0, .03), np.eye(3))]


def compiled_tree(said, packed=True):
    """A .vmdl_c with one block, DATA: a KeyValues3 tree in the form s&box writes, by a writer apart from the reader."""
    small, ints, wide, kinds, words = bytearray(), [], [], bytearray(), []

    def word(w):
        if w not in words:
            words.append(w)
        return words.index(w)

    def put(v):
        if v is None or v is True or v is False:
            kinds.append({None: 1, True: 13, False: 14}[v])
        elif isinstance(v, int):
            kinds.append(11)
            ints.append(v)
        elif isinstance(v, float):
            kinds.append(5)
            wide.append(v)
        elif isinstance(v, str):
            kinds.append(6)
            ints.append(word(v))
        elif isinstance(v, dict):
            kinds.append(9)
            ints.append(len(v))
            for name, one in v.items():
                ints.append(word(name))
                put(one)
        elif v and all(isinstance(x, float) for x in v):                 # all of one kind, and few: its length is one byte
            kinds.extend((24, 5))
            small.append(len(v))
            wide.extend(v)
        else:
            kinds.append(8)
            ints.append(len(v))
            for one in v:
                put(one)
    put(said)
    body = bytes(small).ljust(len(small) + 3 & ~3, b"\0") + struct.pack(f"<{len(ints) + 1}i", len(words), *ints)
    body = body.ljust(len(body) + 7 & ~7, b"\0") + struct.pack(f"<{len(wide)}d", *wide)
    last = b"".join(w.encode() + b"\0" for w in words) + bytes(kinds)
    body += last
    held = lz4(body) if packed else body
    data = b"\x023VK" + bytes(16) + struct.pack("<iHHiiiiHHiiii", int(packed), 0, 0, len(small), len(ints) + 1, len(wide), len(last), 0, 0, len(body), len(held), 0, 0) + held
    return struct.pack("<IHHII", 28 + len(data), 12, 1, 8, 1) + b"DATA" + struct.pack("<II", 8, len(data)) + data


def lz4(raw):
    """Packs a little: only what repeats at once or was said less than 64 kB before, by four bytes or more."""
    out, i, start, seen = bytearray(), 0, 0, {}

    def more(n):
        return b"" if n < 15 else bytes([255] * ((n - 15) // 255) + [(n - 15) % 255])
    while i < len(raw) - 12:
        four = raw[i:i + 4]
        was, seen[four] = seen.get(four), i
        if was is None or i - was > 65535:
            i += 1
            continue
        n = 4
        while i + n < len(raw) - 5 and raw[was + n] == raw[i + n]:
            n += 1
        plain = raw[start:i]
        out += bytes([min(len(plain), 15) << 4 | min(n - 4, 15)]) + more(len(plain)) + plain + struct.pack("<H", i - was) + more(n - 4)
        i = start = i + n
    plain = raw[start:]
    return bytes(out + bytes([min(len(plain), 15) << 4]) + more(len(plain)) + plain)


def write_arms(path):
    """The arms of the first person, compiled; places in inches."""
    from mathutils import Matrix as M
    said = arm_bones()
    names = [n for n, *_ in said]
    at, turns = [], []
    for n, p, a, r in said:
        q, b = (said[names.index(p)][3], np.array(said[names.index(p)][2])) if p else (np.eye(3), np.zeros(3))
        w, x, y, z = M((q.T @ r).tolist()).to_quaternion()
        at.append([float(v) for v in q.T @ (np.array(a) - b) * 39.37007874])
        turns.append([x, y, z, w])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(compiled_tree({"m_name": "arms", "m_modelSkeleton": {"m_boneName": names, "m_nParent": [names.index(p) if p else -1 for _, p, *_ in said], "m_bonePosParent": at, "m_boneRotParent": turns}}))
    return said


if __name__ == "__main__":
    import held
    import person
    out = Path(sys.argv[1]) / person.BODY
    out.parent.mkdir(parents=True, exist_ok=True)
    write(out)
    write_arms(Path(sys.argv[1]) / held.ARMS)
