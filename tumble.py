"""Solids that fall, hit each other, bounce, stack and roll, worked out by the rigid bodies of Blender (Bullet). `Kit.drop` calls it. Runs in Blender.

Each solid that falls is the convex hull of its points; what stands still keeps its true shape, so a bowl holds things. Inside, everything is brought to
about one metre, where Bullet is at its best: a coin and a wall fall equally well."""
import hashlib
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

from rig import RATE

LEAD = 3                        # frames that give each body its speed before anything is let go
STILL = .002, .4                # metres (of a body about 1 m wide) and degrees per frame: under both, it does not move
SLOWS = .04, .30                # the share of its speed, going and turning, that a body loses in a second
TIRES = .3                      # the part of the time after which it loses more and more
FINE = 4096                     # places and speeds at the start are rounded to 1 / FINE: with STEPS, a power of two, Bullet then finds the same fall each time
STEPS = 32                      # times that the engine works out in a frame
CALM = 8                        # frames of stillness that end it
NEARLY = 3                      # when the time is up, so many times that is still enough: a ball that rocks a little longer is no reason to refuse


class TumbleError(Exception):
    pass


def middle(points, faces):
    """(the middle of the mass, the volume) of a closed solid; the middle of its box when it has no inside. faces: triangles."""
    foot = points.mean(0)
    a, b, c = (points[faces[:, i]] - foot for i in range(3))
    own = (a * np.cross(b, c)).sum(1) / 6
    whole = own.sum()
    box = np.ptp(points, axis=0)
    if abs(whole) < 1e-4 * max(box) ** 3 * .01:
        return (points.min(0) + points.max(0)) / 2, float(np.prod(np.maximum(box, .02 * max(box))))
    return foot + ((a + b + c) / 4 * own[:, None]).sum(0) / whole, abs(float(whole))


def numbers(me):
    me.calc_loop_triangles()
    v, t = np.empty(len(me.vertices) * 3), np.empty(len(me.loop_triangles) * 3, int)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def round_out(me):
    """Is this shape its own convex hull? The engine lays things flatter on a hull than on triangles."""
    bm = bmesh.new()
    bm.from_mesh(me)
    if any(not e.is_manifold for e in bm.edges):
        bm.free()
        return False
    own = abs(bm.calc_volume())
    hull = bmesh.ops.convex_hull(bm, input=bm.verts)
    inner = {g for g in hull["geom_interior"] + hull["geom_unused"] if isinstance(g, bmesh.types.BMVert)}
    points = [v.co.copy() for v in bm.verts if v not in inner]
    bm.clear()
    bmesh.ops.convex_hull(bm, input=[bm.verts.new(p) for p in points])
    whole = abs(bm.calc_volume())
    bm.free()
    return own > .995 * whole > 0


def body(points, faces, at, kind, grip, spring, name):
    """An object of the simulation, its origin at `at`."""
    me = bpy.data.meshes.new(name)
    me.from_pydata((points - at).tolist(), [], faces.tolist())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    bpy.context.view_layer.objects.active = ob
    bpy.ops.rigidbody.object_add(type=kind)
    r = ob.rigid_body
    r.collision_shape = "CONVEX_HULL" if kind == "ACTIVE" or round_out(me) else "MESH"
    # the engine multiplies the two values of a pair: with roots, two alike give their own
    r.friction, r.restitution = math.sqrt(grip), math.sqrt(spring)
    if kind == "PASSIVE":
        r.use_margin, r.collision_margin = True, 0
    return ob


def pushed(ob, at, speed, spin):
    """Held until frame LEAD, then let go at this speed (units per frame) and spin (degrees per frame)."""
    r = ob.rigid_body
    for f, held in ((1, True), (LEAD, True), (LEAD + 1, False)):
        r.kinematic = held
        r.keyframe_insert("kinematic", frame=f)
    ob.rotation_mode = "QUATERNION"
    axis, turn = Vector(spin), Vector(spin).length
    for f in range(1, LEAD + 1):
        ob.location = Vector(at) + Vector(speed) * (f - LEAD)
        ob.rotation_quaternion = Quaternion(axis.normalized(), math.radians(turn) * (f - LEAD)) if turn else Quaternion()
        ob.keyframe_insert("location", frame=f)
        ob.keyframe_insert("rotation_quaternion", frame=f)
    for layer in ob.animation_data.action.layers:
        for bag in layer.strips[0].channelbags:
            for c in bag.fcurves:
                for k in c.keyframe_points:
                    k.interpolation = "CONSTANT" if "kinematic" in c.data_path else "LINEAR"


def kept(folder, moving, standing, *more):
    """`fall`, worked out once: the same solids then fall the same way each time, in `make` as in `look`. Bullet may choose otherwise from one time to the next."""
    if not folder:
        return fall(moving, standing, *more)
    h = hashlib.sha256(Path(__file__).read_bytes() + repr(more).encode())
    for me, *how in [(m["me"], sorted((k, str(v)) for k, v in m.items() if k != "me")) for m in moving] + [tuple(s) for s in standing]:
        v, t = numbers(me)
        h.update(repr(how).encode() + v.round(6).tobytes() + t.tobytes())
    file = Path(folder) / f"{h.hexdigest()[:24]}.npz"
    try:
        with np.load(file) as z:
            return list(zip(z["at"], z["places"], z["turns"], strict=True))
    except (OSError, ValueError, KeyError, EOFError):
        pass
    made = fall(moving, standing, *more)
    file.parent.mkdir(parents=True, exist_ok=True)
    at, places, turns = (np.array(x) for x in zip(*made))
    np.savez_compressed(file, at=at, places=places, turns=turns)
    return made


def fall(moving, standing, floor=0.0, gravity=9.81, seconds=12.0):
    """moving: [dict(me, speed (metres per second), spin (degrees per second), friction, bounce, density or mass)]; standing: [(mesh, friction, bounce)];
    floor: the height of the ground, or None. Returns [(middle of its mass at the start, places (frames, 3), turns (frames, 4) as w x y z)] of each, RATE frames
    per second, up to where all lie still."""
    if not moving:
        raise TumbleError("nothing to drop")
    was = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    shapes = [numbers(m["me"]) for m in moving]
    k = 1 / float(np.median([np.linalg.norm(np.ptp(v, axis=0)) for v, _ in shapes]))
    scene = bpy.data.scenes.new("tumble")
    if bpy.context.window:
        bpy.context.window.scene = scene
    meshes = set(bpy.data.meshes)
    try:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            return worked(scene, moving, shapes, standing, floor, gravity, seconds, k)
    finally:
        if bpy.context.window:
            bpy.context.window.scene = was
        for o in list(scene.objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(scene)
        for me in set(bpy.data.meshes) - meshes:
            bpy.data.meshes.remove(me)


def worked(scene, moving, shapes, standing, floor, gravity, seconds, k):
    last = LEAD + max(2, round(seconds * RATE))
    end = LEAD + 2 * (last - LEAD)                            # as long again, more and more tired, for what rolls on
    scene.render.fps, scene.frame_start, scene.frame_end = RATE, 1, end
    scene.use_gravity, scene.gravity = True, (0, 0, -gravity * k)
    bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.substeps_per_frame, world.solver_iterations = STEPS, 40
    world.point_cache.frame_start, world.point_cache.frame_end = 1, end
    bodies, heavy = [], []
    for i, (m, (v, t)) in enumerate(zip(moving, shapes)):
        at, volume = middle(v, t)
        at = np.round(at * k * FINE) / FINE / k
        heavy.append(m["mass"] or max(volume, 1e-9) * m["density"])
        ob = body(v * k, t, at * k, "ACTIVE", m["friction"], m["bounce"], f"falls{i}")
        ob.rigid_body.linear_damping, ob.rigid_body.angular_damping = SLOWS       # else a ball rolls for ever
        pushed(ob, np.round(at * k * FINE) / FINE, np.round(np.array(m["speed"], float) * k / RATE * FINE) / FINE, np.array(m["spin"], float) / RATE)
        bodies.append((ob, at))
    share = float(np.median(heavy))                          # masses round 1 kg: only how they compare counts
    for (ob, _), kg in zip(bodies, heavy):
        ob.rigid_body.mass = max(.001, kg / share)
    for i, (me, grip, spring) in enumerate(standing):
        v, t = numbers(me)
        body(v * k, t, np.zeros(3), "PASSIVE", grip, spring, f"stands{i}")
    if floor is not None:
        v = np.array([(x * 400.0, y * 400.0, z * 10.0) for z in (-1, 1) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        t = np.array([(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)])
        ground = body(v, t, np.zeros(3), "PASSIVE", .6, .2, "floor")
        ground.location, ground.rigid_body.collision_shape = (0, 0, floor * k - 10), "BOX"      # not a mesh: a box that lands flat on two triangles would tip over
    places, turns, calm = [], [], 0
    tires = LEAD + round(TIRES * (last - LEAD))
    for f in range(1, end + 1):
        if f > tires and f % 5 == 0:                         # what still rolls or trembles gets tired, little by little
            more = min(1, (f - tires) / (.5 * (last - tires)))
            late = max(0, (f - last) / (end - last))
            for ob, _ in bodies:
                ob.rigid_body.linear_damping, ob.rigid_body.angular_damping = SLOWS[0] + (.6 - SLOWS[0]) * more + .39 * late, SLOWS[1] + (.98 - SLOWS[1]) * more
        scene.frame_set(f)
        if f < LEAD:
            continue
        now = [ob.matrix_world.decompose()[:2] for ob, _ in bodies]
        places.append([tuple(p / k) for p, _ in now])
        turns.append([tuple(q) for _, q in now])
        if len(places) > 1:
            gone = np.abs(np.subtract(places[-1], places[-2])).max() * k
            spun = 2 * math.degrees(math.acos(min(1, np.abs((np.array(turns[-1]) * turns[-2]).sum(1)).min())))
            calm = calm + 1 if gone < STILL[0] and spun < STILL[1] and f > LEAD + 2 else 0
            if calm == CALM:
                break
    if calm < CALM and (gone > NEARLY * STILL[0] or spun > NEARLY * STILL[1]):
        moved = np.linalg.norm(np.subtract(places[-1], places[-2]), axis=1)
        i = int(moved.argmax())
        raise TumbleError(f"after {2 * seconds:g} s something still moves, near ({', '.join(f'{v:.2f}' for v in places[-1][i])}): "
                          + ("it fell past everything, give a floor or something under it" if floor is None else "more friction, less speed, or more seconds="))
    places, turns = np.array(places), np.array(turns)
    return [(at, places[:, i], turns[:, i]) for i, (_, at) in enumerate(bodies)]


def placed(at, place, turn):
    """The matrix that brings a solid from where it was made to there."""
    return Matrix.Translation(place) @ Quaternion(turn).to_matrix().to_4x4() @ Matrix.Translation(-Vector(at))


def movement(names, made):
    """What `Rig.clip` wants: a function of the time from 0 to 1 -> {bone: (its turn as a matrix, metres from its start)}."""
    last = len(made[0][1]) - 1

    def pose(t):
        f = min(max(t, 0), 1) * last
        i = min(int(f), max(last - 1, 0))
        part, out = f - i, {}
        for name, (at, places, turns) in zip(names, made):
            j = min(i + 1, last)
            a, b = turns[i], turns[j] * (1 if turns[i] @ turns[j] >= 0 else -1)      # a tenth of a turn at most between two frames: a straight line will do
            q = Quaternion(a + (b - a) * part).normalized()
            out[name] = np.array(q.to_matrix()), tuple(places[i] + (places[j] - places[i]) * part - at)
        return out
    return pose, last / RATE
