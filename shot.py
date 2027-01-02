"""The Blender side of `render`: puts models in a set, lights them, frames them and draws one picture or the frames of a film. See render.py."""
import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import looks  # noqa: E402

LENS = 85                       # of a 36 mm picture: a longer one than the eye, as for objects in a catalogue
MARGIN = .84                    # of the picture that the models fill, at most


class ShotError(Exception):
    pass


def link(name, data, parent=None):
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = parent
    return ob


# ---------------------------------------------------------------- materials

def grey():
    return dict(name="plain", glass=False, cut=False, clear=False, thin=False, edge=.5, tint=[1, 1, 1], metal=0, maps={"color": [.35, .35, .35]})


def material(said):
    """A .vmat as read by asset.py, for Cycles. The shaded recesses are left out: here the light finds them by itself."""
    m = bpy.data.materials.new(said["name"])
    m.use_nodes = True
    t = m.node_tree
    N, L = t.nodes, t.links
    b, maps = N["Principled BSDF"], said["maps"]

    def node(kind, op=None, *plugs):
        n = N.new("ShaderNode" + kind)
        if op:
            n.operation = op
        for i, v in enumerate(plugs):
            if hasattr(v, "node"):
                L.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n

    def image(which, data=True):
        n = node("TexImage")
        n.image = bpy.data.images.load(maps[which], check_existing=True)
        n.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        n.image.alpha_mode = "CHANNEL_PACKED"            # colours stay whole under the holes
        return n

    def single(which, other):
        v = maps.get(which)
        return image(which).outputs[0] if isinstance(v, str) else v[0] if v else other
    colour, alpha = maps.get("color"), None
    if isinstance(colour, str):
        n = image("color", False)
        tone, alpha = n.outputs[0], n.outputs[1]
        if said["tint"] != [1, 1, 1]:
            tone = node("VectorMath", "MULTIPLY", tone, said["tint"]).outputs[0]
    else:
        tone = node("RGB").outputs[0]
        tone.default_value = (*(c * t for c, t in zip((colour or [.35] * 3)[:3], said["tint"])), 1)
    rough = single("rough", .8)
    if said["glass"]:
        r = rough if hasattr(rough, "node") else node("Value").outputs[0]
        if r is not rough:
            r.default_value = rough
        L.new(looks.seen_through(tone, r, t), N["Material Output"].inputs[0])
        return m

    def put(name, v):
        if hasattr(v, "node"):
            L.new(v, b.inputs[name])
        else:
            b.inputs[name].default_value = v
    put("Base Color", tone)
    put("Roughness", rough)
    put("Metallic", single("metal", said["metal"]))
    if isinstance(maps.get("normal"), str):
        put("Normal", node("NormalMap", None, None, image("normal").outputs[0]).outputs[0])
    mask = image("mask").outputs[0] if isinstance(maps.get("mask"), str) else maps["mask"][0] if maps.get("mask") else alpha if said["cut"] or said["clear"] else None
    if mask is not None:
        put("Alpha", node("Math", "GREATER_THAN", mask, said["edge"]).outputs[0] if said["cut"] else mask)
    if maps.get("glow"):
        glow = image("glow", False).outputs[0] if isinstance(maps["glow"], str) else tuple((maps["glow"] + [1] * 3)[:3])
        tint = node("Mix", None, said["own"])
        tint.data_type = "RGBA"
        tint.inputs[6].default_value = (1, 1, 1, 1)
        L.new(tone, tint.inputs[7])
        lit = node("VectorMath", "MULTIPLY", glow, node("VectorMath", "MULTIPLY", tint.outputs[2], said["shine"]).outputs[0]).outputs[0]
        put("Emission Color", lit)
        put("Emission Strength", said["shines"])
        off = node("Math", "MULTIPLY", node("LightPath").outputs["Is Shadow Ray"], node("Math", "GREATER_THAN", node("RGBToBW", None, glow if hasattr(glow, "node") else (*glow, 1)).outputs[0], .05).outputs[0]).outputs[0]
        L.new(node("MixShader", None, off, b.outputs[0], node("BsdfTransparent").outputs[0]).outputs[0], N["Material Output"].inputs[0])      # a flame does not hide the lamp inside it
    if said["thin"]:                                     # leaves: the light goes through
        through = node("BsdfTranslucent", None, tone).outputs[0]
        both = node("MixShader", None, .35, b.outputs[0], through).outputs[0]
        if mask is not None:
            both = node("MixShader", None, b.inputs["Alpha"].links[0].from_socket if b.inputs["Alpha"].links else mask, node("BsdfTransparent").outputs[0], both).outputs[0]
        L.new(both, N["Material Output"].inputs[0])
    return m


# ---------------------------------------------------------------- models

def shaped(name, a, j, paints, known, parent):
    """One mesh of a model."""
    v, faces = a[f"{j}_v"], a[f"{j}_faces"]
    me = bpy.data.meshes.new(name)
    kept = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    faces = faces[kept]
    me.from_pydata(v.tolist(), [], faces.tolist())
    if len(me.polygons) != len(faces):
        raise ShotError(f"{name}: its triangles could not be read")
    if f"{j}_uv" in a:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", a[f"{j}_uv"][kept].astype(np.float32).ravel())
    for p in paints:
        key = json.dumps(p, sort_keys=True)
        if key not in known:
            known[key] = material(p or grey())
        me.materials.append(known[key])
    me.polygons.foreach_set("material_index", a[f"{j}_wears"][kept].astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    if f"{j}_normals" in a:
        me.normals_split_custom_set(a[f"{j}_normals"][kept].reshape(-1, 3).tolist())
    else:
        me.set_sharp_from_angle(angle=math.radians(35))
    me.update()
    return link(name, me, parent)


def placed(at, turn):
    return Matrix.LocRotScale(Vector(at), Quaternion((turn[3], *turn[:3])), None)


def skeleton(name, bones, parent):
    """An armature whose bones rest exactly as in the file: (the object, {bone: its place in its parent at rest})."""
    data = bpy.data.armatures.new(name)
    ob = link(name, data, parent)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    local = {n: placed(at, turn) for n, _, at, turn in bones}
    whole, up = {}, {n: bones[p][0] if p >= 0 else None for n, p, *_ in bones}

    def rest(n):
        if n not in whole:
            whole[n] = rest(up[n]) @ local[n] if up[n] else local[n]
        return whole[n]
    for n in local:
        b = data.edit_bones.new(n)
        b.head, b.tail = (0, 0, 0), (0, .05, 0)
        b.matrix = rest(n)
    for n, p in up.items():
        if p:
            data.edit_bones[n].parent = data.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, local


def curves(ob, path, frames, values):
    """Straight lines between the values of a property, one curve for each of its numbers."""
    for i in range(values.shape[1]):
        c = ob.animation_data.action.fcurve_ensure_for_datablock(ob, path, index=i)
        c.keyframe_points.add(len(frames))
        c.keyframe_points.foreach_set("co", np.c_[frames, values[:, i]].astype(np.float32).ravel())
        c.keyframe_points.foreach_set("interpolation", np.ones(len(frames), np.int32))      # LINEAR
        c.update()


def animated(ob):
    ob.animation_data_create()
    ob.animation_data.action = bpy.data.actions.new(ob.name)


def played(rig, local, a, fps):
    """Gives a skeleton the movement of the file."""
    animated(rig)
    frames = a["times"] * fps
    for name, rest in local.items():
        at, turn = a.get(f"move/position/{name}"), a.get(f"move/orientation/{name}")
        if at is None and turn is None:
            continue
        loc, q, back = np.empty((len(frames), 3)), np.empty((len(frames), 4)), rest.inverted()
        for i in range(len(frames)):
            m = back @ placed(rest.translation if at is None else at[i], (rest.to_quaternion()[1:] + rest.to_quaternion()[:1]) if turn is None else turn[i])
            loc[i], q[i] = m.translation, m.to_quaternion()
        q *= np.cumprod(np.r_[1, np.where((q[1:] * q[:-1]).sum(1) < 0, -1, 1)])[:, None]
        rig.pose.bones[name].rotation_mode = "QUATERNION"
        curves(rig, f'pose.bones["{name}"].location', frames, loc)
        curves(rig, f'pose.bones["{name}"].rotation_quaternion', frames, q)


def stood(name, pose, more=0.0):
    """(a pivot, what the model hangs on: turned by `pose`, degrees about x, y and z, before anything else)."""
    pivot = link(name + "_pivot", None)
    hold = link("hold", None, pivot)
    hold.rotation_mode = "QUATERNION"
    hold.rotation_quaternion = Matrix.Rotation(math.radians(pose[2]), 3, "Z").to_quaternion() @ Matrix.Rotation(math.radians(pose[1]), 3, "Y").to_quaternion() \
        @ Matrix.Rotation(math.radians(pose[0]), 3, "X").to_quaternion() @ Matrix.Rotation(math.radians(more), 3, "Z").to_quaternion()
    return pivot, hold


def built(said, known, fps, pose):
    """One model under a pivot of its own."""
    pivot, hold = stood(said["name"], pose)
    with np.load(said["arrays"]) as z:
        a = {k: z[k] for k in z.files}
    bones = {}
    for p in said["pieces"]:                             # one skeleton for all its meshes
        have = {b[0] for b in bones.get("all", [])}
        if not have:
            bones["all"] = p["bones"]
        elif {b[0] for b in p["bones"]} - have:          # the bones another mesh adds, under the ones they share
            names = [b[0] for b in bones["all"]]
            for n, up, at, turn in p["bones"]:
                if n not in names:
                    parent = p["bones"][up][0] if up >= 0 else None
                    bones["all"].append((n, names.index(parent) if parent in names else -1, at, turn))
                    names.append(n)
    rig = None
    if said["moves"] and bones.get("all"):
        rig, local = skeleton(said["name"], bones["all"], hold)
        played(rig, local, a, fps)
    for j, p in enumerate(said["pieces"]):
        ob = shaped(f"{said['name']}_{j}", a, j, p["paints"], known, rig or hold)
        if rig and f"{j}_who" in a:
            who, much = a[f"{j}_who"], a[f"{j}_much"]
            for i, (n, *_) in enumerate(p["bones"]):
                pulls = np.where(who == i, much, 0).sum(1)
                hit = np.flatnonzero(pulls > 1e-4)
                if len(hit):
                    g = ob.vertex_groups.new(name=n)
                    for w in np.unique(pulls[hit].round(4)):
                        g.add(hit[pulls[hit].round(4) == w].tolist(), float(w), "REPLACE")
            ob.modifiers.new("bones", "ARMATURE").object = rig
    for at, colour in said["lamps"]:
        lamp = bpy.data.lights.new("lamp", "POINT")
        lamp.color, lamp.shadow_soft_size = colour, .012
        link("lamp", lamp, hold).location = at
    return pivot


def opened(said, pose):
    """A file drawn as it is."""
    path, before = said["file"], set(bpy.data.objects)
    kind = Path(path).suffix.lower()
    if kind == ".obj":
        bpy.ops.wm.obj_import(filepath=path, forward_axis="NEGATIVE_Z", up_axis="Y")
    elif kind == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    shapes = {b.custom_shape for o in new if o.type == "ARMATURE" for b in o.pose.bones if b.custom_shape}      # the glTF importer draws bones with a hidden sphere of 1 m: not the model
    pivot, hold = stood(said["name"], pose, 90)          # their front looks at -y, ours at x
    for o in new:
        if o in shapes or o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o)
        elif not o.parent:
            o.parent = hold
    if not any(o.type == "MESH" for o in family(pivot)):
        raise ShotError(f"{path} holds no mesh")
    return pivot


def family(ob):
    return [ob] + [c for child in ob.children for c in family(child)]


def cloud(pivots, most=6000):
    """Points of the models as they are at this frame, one array each."""
    deps, made = bpy.context.evaluated_depsgraph_get(), []
    for pivot in pivots:
        some = []
        for o in family(pivot):
            if o.type != "MESH":
                continue
            e = o.evaluated_get(deps)
            me = e.to_mesh()
            if len(me.vertices):
                p = np.empty(len(me.vertices) * 3, np.float32)
                me.vertices.foreach_get("co", p)
                p, m = p.reshape(-1, 3).astype(float), np.array(e.matrix_world)
                p = p @ m[:3, :3].T + m[:3, 3]
                ends = np.r_[p.argmin(0), p.argmax(0)]
                some.append(np.concatenate([p[::max(1, len(p) // most)], p[ends]]))
            e.to_mesh_clear()
        made.append(np.concatenate(some))
    return made


def lined_up(pivots, seen, side, turns=False):
    """On the ground, from left to right in the picture, in the order they were named. side: to the right of the picture; seen: the points of each through the film."""
    x, side = 0.0, np.array(side)
    # models that turn need room for the whole circle they sweep, not only for their width at the start
    wide = [2 * np.linalg.norm((p - (p.min(0) + p.max(0)) / 2)[:, :2], axis=1).max() if turns else np.ptp(p @ side) for p in seen]
    for pivot, p, w in zip(pivots, seen, wide):
        lo, hi = p.min(0), p.max(0)
        middle = (lo + hi) / 2
        pivot.children[0].location += Vector((-middle[0], -middle[1], 0))      # the pivot itself in the middle of the model
        x += w / 2
        pivot.location = Vector(side * x) + Vector((0, 0, -lo[2]))
        x += w / 2 + .15 * float(np.mean(wide))


# ---------------------------------------------------------------- sets

def softbox(name, at, to, wide, high, power, colour):
    lamp = bpy.data.lights.new(name, "AREA")
    lamp.shape, lamp.size, lamp.size_y, lamp.energy, lamp.color = "RECTANGLE", wide, high, power, colour
    ob = link(name, lamp)
    ob.location = at
    ob.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    ob.visible_camera = False
    return ob


def world(colour, strength):
    w = bpy.data.worlds.new("set")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (*colour, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = strength
    bpy.context.scene.world = w
    return w


def plain(name, colour, rough):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (*colour, 1), rough
    return m


def paper(r, way):
    """A sheet that rises behind the models without an edge, square to the camera."""
    bend, back, points = 5 * r, 9 * r, [(-60 * r, 0)]
    points += [(back + bend * math.sin(a), bend - bend * math.cos(a)) for a in np.linspace(0, math.pi / 2, 24)] + [(back + bend, 60 * r)]
    away, side = -Vector((way.x, way.y, 0)).normalized(), Vector((-way.y, way.x, 0)).normalized()
    verts = [away * x + Vector((0, 0, z)) + side * s for x, z in points for s in (-80 * r, 80 * r)]
    me = bpy.data.meshes.new("paper")
    me.from_pydata(verts, [], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(points) - 1)])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return link("paper", me)


def earth(r):
    """Bare ground: patches of two tones, small stones and dips, at the size of what stands on it."""
    m = plain("earth", (.12, .1, .075), .95)
    t = m.node_tree
    N, L = t.nodes, t.links
    at = N.new("ShaderNodeNewGeometry").outputs["Position"]

    def noise(size, detail):
        n = N.new("ShaderNodeTexNoise")
        L.new(at, n.inputs["Vector"])
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = 1 / size, detail, .62
        return n.outputs[0]
    patches, grain = noise(max(.8, r), 6), noise(.035, 8)
    ramp = N.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .36, (.075, .06, .043, 1), .66, (.2, .165, .12, 1)
    mix = N.new("ShaderNodeMix")
    mix.inputs[0].default_value = .45
    L.new(patches, mix.inputs[2])
    L.new(grain, mix.inputs[3])
    L.new(mix.outputs[0], ramp.inputs[0])
    L.new(ramp.outputs[0], N["Principled BSDF"].inputs["Base Color"])
    bump = N.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .6, .02
    L.new(grain, bump.inputs["Height"])
    L.new(bump.outputs[0], N["Principled BSDF"].inputs["Normal"])
    return m


def ground(size, m):
    me = bpy.data.meshes.new("ground")
    me.from_pydata([(-size, -size, 0), (size, -size, 0), (size, size, 0), (-size, size, 0)], [], [(0, 1, 2, 3)])
    me.materials.append(m)
    return link("ground", me)


def sky(high, turn, strength):
    w = world((0, 0, 0), strength)
    t = w.node_tree
    n = t.nodes.new("ShaderNodeTexSky")
    n.sky_type = "MULTIPLE_SCATTERING"
    n.sun_elevation, n.sun_rotation, n.sun_size = math.radians(high), turn, math.radians(1.2)
    t.links.new(n.outputs[0], t.nodes["Background"].inputs[0])


def dressed(place, mid, r, way):
    """Lights and floor. way: from the models to the camera; everything is as large as they are, so a cup and a truck are lit alike."""
    scene = bpy.context.scene
    flat = Vector((way.x, way.y, 0)).normalized() if abs(way.x) + abs(way.y) > 1e-6 else Vector((1, 0, 0))
    side = Vector((-flat.y, flat.x, 0))                  # to the right of the picture
    warm, cool, white = (1, .94, .86), (.8, .9, 1), (1, 1, 1)

    def box(name, right, front, up, wide, high, power, colour):
        return softbox(name, mid + (side * right + flat * front + Vector((0, 0, up))) * r, mid, wide * r, high * r, power * r * r, colour)
    if place in ("studio", "clear"):
        box("key", -3.2, 2.6, 3.2, 2.6, 2.6, 420, warm)
        box("fill", 3.6, 2.4, 1.0, 3, 3, 110, cool)
        box("top", 0, -.6, 4.4, 3.4, 2.4, 200, white)
        box("edge", 2.8, -3.0, 1.8, .8, 3.4, 240, cool)
        world((.8, .86, .95), .32)
        if place == "studio":
            paper(r, way).data.materials.append(plain("paper", (.5, .5, .49), .85))
    elif place == "dark":
        box("key", -2.6, 3.0, 2.7, 1.8, 1.8, 420, warm)
        box("fill", 3.4, 2.4, .8, 2.4, 2.4, 45, cool)
        edges = box("edge left", -2.7, -2.8, 1.5, .6, 3.4, 330, cool)
        edges = edges, box("edge right", 2.7, -2.8, 1.5, .6, 3.4, 360, cool)
        world((.5, .6, .8), .025)
        sheet = paper(r, way)
        sheet.data.materials.append(plain("paper", (.022, .022, .025), .42))
        lit = bpy.data.collections.new("outlined")       # the models only: on the floor these two are glaring patches
        for o in scene.objects:
            if o.type == "MESH" and o != sheet:
                lit.objects.link(o)
        for e in edges:
            e.light_linking.receiver_collection = lit
    else:
        around = math.atan2(flat.x, flat.y)              # the sun of the sky is turned from +y, clockwise; it lights the front of what is seen from the usual side
        high, aside, strength = (36, 48, .11) if place == "day" else (5, 72, .3)
        sky(high, around - math.radians(aside), strength)
        ground(4000, earth(r))
    for o in scene.objects:
        if o.type == "LIGHT" and o.data.type == "POINT":
            own = max(Vector(c).length for q in family(o.parent) if q.type == "MESH" for c in q.bound_box)
            o.data.energy = 9 * r * min(r, own)          # follows the set, like the other lights, and the model that carries it
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0


# ---------------------------------------------------------------- camera

def framed(points, way, wide, high, zoom):
    """The camera that holds every point, as near as possible: (its place, its turn, half its angles)."""
    turn = way.to_track_quat("Z", "Y")
    axes = np.array(turn.to_matrix()).T                  # right, up, towards the camera
    p = points @ axes.T
    half = 18 / LENS
    tan = np.array([half, half * high / wide] if wide >= high else [half * wide / high, half])
    lo, hi = p.min(0), p.max(0)
    middle = (lo + hi) / 2
    far = 0.0
    for _ in range(12):
        q = p - middle
        far = max((np.abs(q[:, i]) / tan[i] / MARGIN + q[:, 2]).max() for i in (0, 1))
        shown = q[:, :2] / (far - q[:, 2:3])
        middle[:2] += (shown.min(0) + shown.max(0)) / 2 * far
    far /= zoom
    at = axes.T @ (middle + np.array([0, 0, far]))
    return Vector(at), turn, far


def camera(points, way, job, r):
    at, turn, far = framed(points, way, job["wide"], job["high"], job["zoom"])
    cam = bpy.data.cameras.new("camera")
    cam.lens, cam.sensor_width, cam.clip_start, cam.clip_end = LENS, 36, far / 500, 20000
    ob = link("camera", cam)
    ob.location, ob.rotation_mode, ob.rotation_quaternion = at, "QUATERNION", turn
    if at.z < .02 * r and job["place"] != "clear":
        ob.location.z = .02 * r                          # never under the floor
    if job["place"] != "clear":                          # what is behind the models softens, they do not
        cam.dof.use_dof, cam.dof.focus_distance = True, max(far - r * .25, far * .3)
        wide = .0016 * 2 * (18 / LENS) * far * (far + r) / r      # a point one radius behind is .16 % of the picture wide
        cam.dof.aperture_fstop = LENS / 1000 / wide
        cam.dof.aperture_blades = 0
    bpy.context.scene.camera = ob
    return ob


# ---------------------------------------------------------------- drawing

def engine(job):
    """Cycles, on the graphics card if one answers. Returns its name."""
    scene, c = bpy.context.scene, bpy.context.scene.cycles
    scene.render.engine = "CYCLES"
    c.device, name = "CPU", "processor"
    if not job["cpu"]:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = kind
                prefs.refresh_devices()
            except (TypeError, RuntimeError):
                continue
            cards = [d for d in prefs.devices if d.type == kind]
            if cards:
                for d in prefs.devices:
                    d.use = d.type == kind
                c.device, name = "GPU", f"{cards[0].name} ({kind})"
                break
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = job["samples"], True, job["noise"]
    c.use_denoising, c.denoiser, c.denoising_input_passes, c.denoising_prefilter = True, "OPENIMAGEDENOISE", "RGB_ALBEDO_NORMAL", "ACCURATE"
    c.denoising_use_gpu = c.device == "GPU"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = job["bounces"], 4, job["bounces"], job["bounces"], 32
    c.sample_clamp_indirect, c.blur_glossy = 8, .5
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = job["wide"], job["high"], 100
    r.film_transparent = job["place"] == "clear"
    r.image_settings.file_format, r.image_settings.color_mode, r.image_settings.color_depth = "PNG", "RGBA" if job["place"] == "clear" else "RGB", "8"
    r.image_settings.compression = 15
    return name


def say(*words):
    print("SHOT", *words, flush=True)


def film(job, stem):
    """The frames as one file."""
    scene = bpy.data.scenes.new("film")
    bpy.context.window.scene = scene
    names = [f"{i:05}.png" for i in range(job["first"] - 1, job["until"])]
    scene.sequence_editor_create()
    strip = scene.sequence_editor.strips.new_image("frames", str(stem / names[0]), 1, 1)
    for n in names[1:]:
        strip.elements.append(n)
    scene.frame_start, scene.frame_end = 1, len(names)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = job["wide"], job["high"], 100
    r.fps, r.fps_base = max(1, round(job["fps"])), max(1, round(job["fps"])) / job["fps"]
    scene.view_settings.view_transform = "Standard"
    clear = job["place"] == "clear"
    s = r.image_settings
    s.media_type = "VIDEO"
    s.file_format = "FFMPEG"
    r.ffmpeg.format, r.ffmpeg.codec = ("WEBM", "WEBM") if clear else ("MPEG4", "H264")
    s.color_mode = "RGBA" if clear else "RGB"
    r.film_transparent = clear
    r.ffmpeg.constant_rate_factor, r.ffmpeg.ffmpeg_preset, r.ffmpeg.gopsize = "PERC_LOSSLESS", "GOOD", max(1, round(job["fps"]))
    r.ffmpeg.audio_codec = "NONE"
    r.use_file_extension = False
    r.filepath = job["out"]
    bpy.ops.render.render(animation=True, scene=scene.name)


def shoot(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene, fps, last = bpy.context.scene, job["fps"], job["frames"]
    scene.frame_start, scene.frame_end = 0, last
    scene.render.fps = max(1, round(fps))
    known = {}
    pivots = [opened(m, job["pose"]) if "file" in m else built(m, known, fps, job["pose"]) for m in job["models"]]
    moves = any(m.get("moves") for m in job["models"])
    instants = sorted({round(i * last / 24) for i in range(25)}) if moves else [0]

    def through():
        every = []
        for f in instants:
            scene.frame_set(f)
            every.append(cloud(pivots))
        return [np.concatenate([e[i] for e in every]) for i in range(len(pivots))]
    a, b = math.radians(job["turn"]), math.radians(job["rise"])
    way = Vector((math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)))
    lined_up(pivots, through(), (-math.sin(a), math.cos(a), 0), job["film"] == "turn")
    bpy.context.view_layer.update()
    clouds = through()
    if job["film"] == "turn":
        for i, pivot in enumerate(pivots):
            animated(pivot)
            curves(pivot, "rotation_euler", np.array([-1.0, last + 1]), np.array([[0, 0, -2 * math.pi / last], [0, 0, 2 * math.pi * (last + 1) / last]]))
            p, around = clouds[i] - np.array(pivot.location), []
            for a in np.linspace(0, 2 * math.pi, 49)[:-1]:
                c, s = math.cos(a), math.sin(a)
                around.append(np.c_[p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c, p[:, 2]] + np.array(pivot.location))
            clouds[i] = np.concatenate(around)
    points = np.concatenate(clouds)
    lo, hi = points.min(0), points.max(0)
    mid, r = Vector((lo + hi) / 2), float(np.linalg.norm(hi - lo)) / 2
    dressed(job["place"], mid, r, way)
    camera(points, way, job, r)
    say("device", engine(job))
    if not job["film"]:
        scene.frame_set(0)
        scene.render.filepath = job["out"]
        bpy.ops.render.render(write_still=True)
        return
    scene.render.use_motion_blur, scene.render.motion_blur_shutter = True, .5
    scene.render.use_persistent_data = True
    folder = Path(job["folder"])
    for f in range(job["first"] - 1, job["until"]):
        file = folder / f"{f:05}.png"
        new = not file.exists()
        if new:
            scene.frame_set(f)
            scene.render.filepath = str(folder / "part.png")
            bpy.ops.render.render(write_still=True)
            os.replace(folder / "part.png", file)        # never half a picture under its final name
        say("frame", f + 2 - job["first"], int(new))
    film(job, folder)


if __name__ == "__main__":
    try:
        shoot(json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8")))
    except ShotError as e:
        say("failed", e)
