"""Cloth that falls on things, or hangs from where it is held, worked out by the cloth of Blender. `Kit.drape` calls it. Runs in Blender.

Only its last moment is kept: the model stands still in the game. Everything is brought to a cloth about two metres long, where the numbers of the
engine behave: a napkin and a sail then fall equally well."""
import hashlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from tumble import numbers

FPS = 24
LONG = 2.0


class DrapeError(Exception):
    pass


def kept(folder, rows, held, standing, *more):
    """`fall`, worked out once: `make` then shows the folds that `look` showed."""
    if not folder:
        return fall(rows, held, standing, *more)
    h = hashlib.sha256(Path(__file__).read_bytes() + repr(more).encode() + rows.round(6).tobytes() + held.tobytes())
    for me in standing:
        v, t = numbers(me)
        h.update(v.round(6).tobytes() + t.tobytes())
    file = Path(folder) / f"cloth_{h.hexdigest()[:24]}.npz"
    try:
        with np.load(file) as z:
            return z["rows"]
    except (OSError, ValueError, KeyError, EOFError):
        pass
    made = fall(rows, held, standing, *more)
    file.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(file, rows=made)
    return made


def fall(rows, held, standing, thick, slack, stiff, floor, wind, seconds):
    """rows: (down, across, 3) places of its points; held: which of them do not move; standing: meshes. Returns the places at the end."""
    was = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    scene = bpy.data.scenes.new("drape")
    if bpy.context.window:
        bpy.context.window.scene = scene
    meshes = set(bpy.data.meshes)
    try:
        with bpy.context.temp_override(scene=scene, view_layer=scene.view_layers[0]):
            return worked(scene, rows, held, standing, thick, slack, stiff, floor, wind, seconds)
    finally:
        if bpy.context.window:
            bpy.context.window.scene = was
        for o in list(scene.objects):
            bpy.data.objects.remove(o)
        bpy.data.scenes.remove(scene)
        for me in set(bpy.data.meshes) - meshes:
            bpy.data.meshes.remove(me)


def worked(scene, rows, held, standing, thick, slack, stiff, floor, wind, seconds):
    h, w = rows.shape[:2]
    foot = rows.reshape(-1, 3).mean(0) * (1, 1, 0)
    k = LONG / max(np.linalg.norm(rows[0, -1] - rows[0, 0]), np.linalg.norm(rows[-1, 0] - rows[0, 0]))
    scene.render.fps, scene.gravity = FPS, (0, 0, -9.81)

    def add(name, points, faces):
        me = bpy.data.meshes.new(name)
        me.from_pydata(((points - foot) * k).tolist(), [], faces)
        ob = bpy.data.objects.new(name, me)
        scene.collection.objects.link(ob)
        return ob
    things = [numbers(me) for me in standing]
    if floor is not None:
        reach = 3 * LONG / k
        things.append((np.array([(x, y, floor) for x, y in ((-reach, -reach), (reach, -reach), (reach, reach), (-reach, reach))]) + foot, np.array([(0, 1, 2), (0, 2, 3)])))
    gap = (thick + slack) * k
    for v, t in things:
        ob = add("stands", v, t.tolist())
        ob.modifiers.new("hits", "COLLISION")
        ob.collision.thickness_outer, ob.collision.thickness_inner = .002, .05
        ob.collision.cloth_friction, ob.collision.damping = 12, .5
    grid = np.arange(h * w).reshape(h, w)
    faces = np.stack((grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]), -1).reshape(-1, 4).tolist()
    # a sheet perfectly flat in its own plane would never fold: a hair of unevenness, always the same
    uneven = np.random.default_rng(0).normal(0, .01 * LONG / k / max(h, w), rows.shape)
    ob = add("cloth", np.where(held[..., None], rows, rows + uneven).reshape(-1, 3), faces)
    m = ob.modifiers.new("cloth", "CLOTH")
    s, c = m.settings, m.collision_settings
    step = LONG / max(h, w)
    s.quality, s.mass, s.air_damping = 8, .3 * step * step * 625, 1.5
    s.tension_stiffness = s.compression_stiffness = 15 + 45 * stiff
    s.shear_stiffness, s.bending_stiffness = 5 + 25 * stiff, .05 + 20 * stiff ** 2
    s.tension_damping = s.compression_damping = s.shear_damping = 10
    c.collision_quality, c.distance_min, c.friction = 4, gap, 8
    c.use_self_collision, c.self_distance_min = True, min(gap, step * .4)
    if held.any():
        g = ob.vertex_groups.new(name="held")
        g.add(np.flatnonzero(held.ravel()).tolist(), 1, "REPLACE")
        s.vertex_group_mass = "held"
    if any(wind):
        bpy.ops.object.effector_add(type="WIND")
        blow = bpy.context.object
        blow.field.strength, blow.field.noise = 250 * float(np.linalg.norm(wind)) ** 2, 1
        blow.rotation_euler = Vector(wind).to_track_quat("Z", "Y").to_euler()
    end = max(12, round(seconds * FPS))
    m.point_cache.frame_start, m.point_cache.frame_end = 1, end
    layer = scene.view_layers[0]
    for frame in range(1, end + 1):
        scene.frame_set(frame)
    seen = ob.evaluated_get(layer.depsgraph)
    out = np.empty(h * w * 3)
    seen.data.vertices.foreach_get("co", out)
    out = out.reshape(-1, 3)
    if not np.isfinite(out).all() or np.abs(out).max() > 50:
        raise DrapeError("it flew apart: start it clear of what it falls on, or a smaller step=")
    out = eased((out / k + foot).reshape(h, w, 3), held)
    return clear(out, things, gap / k)


def eased(rows, held, times=3):
    """Without the saw teeth of a fold narrower than two squares: each point goes half way to the middle of its neighbours, those of an edge along it."""
    for _ in range(times):
        to = rows.copy()
        to[1:-1, 1:-1] = (rows[:-2, 1:-1] + rows[2:, 1:-1] + rows[1:-1, :-2] + rows[1:-1, 2:]) / 4
        for side in (np.s_[0], np.s_[-1], np.s_[:, 0], np.s_[:, -1]):
            line = rows[side]
            to[side][1:-1] = (line[:-2] + line[2:]) / 2
        rows = np.where(held[..., None], rows, (rows + to) / 2)
    return rows


def clear(rows, things, gap, rounds=8):
    """Out of what it lies on, by `gap` at least: its points first, then its squares where an edge of a thing would come through them."""
    h, w = rows.shape[:2]
    flat = rows.reshape(-1, 3).copy()
    grid = np.arange(h * w).reshape(h, w)
    a, b, c, d = (g.ravel() for g in (grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]))
    tris = np.concatenate((np.stack((a, b, c), 1), np.stack((a, c, d), 1)))
    step = np.linalg.norm(rows[1:] - rows[:-1], axis=2).mean()
    trees = [BVHTree.FromPolygons(v.tolist(), t.tolist()) for v, t in things]
    lo, hi = flat.min(0) - gap, flat.max(0) + gap
    rims = [(q, out) for v, t in things for q, out in rim(v, t, step / 3) if (q > lo).all() and (q < hi).all()]
    for _ in range(rounds):
        for tree in trees:
            for i, q in enumerate(flat):
                near, out, _, far = tree.find_nearest(q)
                way = Vector(q) - near
                if far < gap or way.dot(out) < 0 and far < 10 * gap:
                    flat[i] = near + (way.normalized() if way.dot(out) > 1e-9 else out) * gap
        own, moved = BVHTree.FromPolygons(flat.tolist(), tris.tolist()), False
        push = np.zeros_like(flat)
        for q, out in rims:
            near, _, i, far = own.find_nearest(q)
            over = (near - Vector(q)).dot(Vector(out))
            if far < 10 * gap and over < gap * .8 and far < gap * .8 or -10 * gap < over < 0 and far < 4 * gap:
                for j in tris[i]:
                    if gap - over > np.linalg.norm(push[j]):
                        push[j] = out * (gap - over)
                        moved = True
        flat += push
        if not moved:
            break
    return flat.reshape(rows.shape)


def rim(v, t, step):
    """Points along the sharp edges that stick out of a thing, each with the way out between its two faces."""
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-20)
    seen, out = {}, []
    for i, f in enumerate(t):
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            j = seen.pop((b, a), None)
            if j is None:
                seen[a, b] = i
            elif n[i] @ n[j] < .95 and (v[f].mean(0) - v[t[j]].mean(0)) @ n[j] < 0:
                way = (n[i] + n[j]) / max(np.linalg.norm(n[i] + n[j]), 1e-9)
                m = max(1, int(np.ceil(np.linalg.norm(v[b] - v[a]) / step)))
                out += [(v[a] + (v[b] - v[a]) * s / m, way) for s in range(m + 1)]
    return out
