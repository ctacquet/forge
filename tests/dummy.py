"""A stand-in for the human that ships with s&box, which is not ours to put here: same bone names and about the same joints, a crude body, as an FBX."""
import math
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


if __name__ == "__main__":
    import person
    out = Path(sys.argv[1]) / person.BODY
    out.parent.mkdir(parents=True, exist_ok=True)
    write(out)
