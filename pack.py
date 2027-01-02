"""From the parts of a recipe to what the game loads: one mesh, its maps, its collision, its .vmat and .vmdl. Runs in Blender."""
import json
import math
import random
import re
from pathlib import Path
from string import Template

import bpy
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import dmx
import graph
import hair
import held
import lod
import looks
import person
import photo
import plant
import scan
import slivers
import unfold
import views
from kit import RecipeError, link, pieces
from rig import INCH

TEMPLATES = Path(__file__).resolve().parent / "templates"


def hidden(parts, rig):
    """Drops the faces buried in another part: nobody sees them, and they would take triangles and texture. Not those that a movement uncovers."""
    groups = [rig.group(p["bone"] if isinstance(p["bone"], str) else p["bone"][0]) for p in parts]
    trees = []      # one per closed piece, not per part: a face across the gap between two planks of a part is seen
    for owner, p in enumerate(parts):
        if p["look"] in looks.GLASS or p["holes"]:   # it hides nothing
            continue
        for points, faces in pieces(p["solid"].me):
            lo, hi = (Vector([pick(v[i] for v in points) for i in range(3)]) for pick in (min, max))
            trees.append((BVHTree.FromPolygons(points, faces), lo, hi, owner))
    if len(parts) == 1 and parts[0]["sways"]:                # a tree: hundreds of thin branches, only their ends are hidden
        return 0
    way = Vector((.313, .217, .925)).normalized()

    def buried(q, k):
        tree, lo, hi, _ = trees[k]
        if any(q[i] < lo[i] or q[i] > hi[i] for i in range(3)) or tree.find_nearest(q)[3] < .0004:
            return False
        n, at = 0, q
        while n < 60:
            hit = tree.ray_cast(at, way)
            if hit[0] is None:
                break
            n, at = n + 1, hit[0] + way * 1e-5
        return n % 2 == 1
    gone = 0
    for k, p in enumerate(parts):
        me = p["solid"].me
        lo, hi = map(Vector, p["solid"].box())
        near = [j for j in range(len(trees)) if trees[j][3] != k and groups[trees[j][3]] == groups[k] and all(trees[j][1][i] < hi[i] and trees[j][2][i] > lo[i] for i in range(3))]
        drop = []
        for f in me.polygons:
            c = f.center
            rim = [c.lerp(me.vertices[i].co, .98) for i in f.vertices]
            pts = [c, *rim, *(c.lerp(q, .5) for q in rim), *(a.lerp(b, t) for a, b in zip(rim, rim[1:] + rim[:1]) for t in (.25, .5, .75))]
            if any(all(buried(q, j) for q in pts) for j in near):
                drop.append(f.index)
        if drop:
            import bmesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.faces[i] for i in drop], context="FACES")
            bm.to_mesh(me)
            bm.free()
            gone += len(drop)
    return gone


def assemble(kit, key, width, baked, metal=True, seed=0):
    """One object from the parts, its materials ready to bake (or plain colours for a quick look)."""
    rnd, made, obs = random.Random(3 + seed), {}, []
    most = brightest(kit) or 1
    boxes = [p["solid"].box() for p in kit.parts if len(p["solid"].me.polygons)]      # a piece wholly buried has nothing left
    size = max(max(hi[i] for _, hi in boxes) - min(lo[i] for lo, _ in boxes) for i in range(3))
    for i, p in enumerate(kit.parts):
        me = p["solid"].me
        if not len(me.polygons):
            continue
        ob = link(me, p["name"])
        look = (p["look"], p["colour"], p["wear"] if p["look"] not in looks.GLASS | {"light"} else 0, p["dirt"], p["rust"])
        extra = dict(glow=p["glow"] / most, moss=p["moss"], dust=p["dust"], photo=p["photo"])
        mine = [m for m in kit.marks if not m["on"] or p["name"] in m["on"]]
        kind = (look, *(v if k != "photo" else v and (v["image"].name, v["tile"], v["tint"]) for k, v in extra.items()), tuple(id(m) for m in mine), id(p["views"]))
        if p["look"] not in looks.LOOKS:
            raise RecipeError(f"unknown look {p['look']}: {', '.join(looks.LOOKS)}")
        if p["look"] == "scan":
            if scan.astray(p["solid"]):
                raise RecipeError(f"{p['name']}: moved or bent after f.scan(...), its textures would miss it: place it there, with turn= and at=")
        elif kind not in made:
            made[kind] = looks.material(key, *look, width, len(made) * 3.7 + seed * 11.3, metal, min(.3, max(.03, size * .15)), mine, p["views"], **extra) if baked else plain(key, *look, marks=mine, seen=p["views"], glow=p["glow"], worn=p["photo"])
        for layer in [u.name for u in me.uv_layers if u.name != photo.OWN or not p["photo"]]:
            me.uv_layers.remove(me.uv_layers[layer])
        me.uv_layers.active = me.uv_layers.new(name="UVMap")
        if p["look"] == "scan":                              # each one has its own pictures
            made[i] = scan.wear(ob, p["solid"], key, baked, metal, min(.3, max(.03, size * .15)), mine, p["holes"], p["glow"], p["glow"] / most)
        me.materials.clear()
        me.materials.append(made[i if p["look"] == "scan" else kind])
        # wood: the grain runs along the piece's own long side, and no two boards are the same
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        board = boards(me) if p["look"] == "wood" and "grain" not in me.attributes else np.zeros(len(v), int)
        if p["photo"] and p["photo"].get("along"):
            photo.along(me, boards(me), p["photo"]["along"], random.Random(7 * i + seed))
        g, tone, more = np.empty_like(v), np.empty(len(v)), random.Random(1009 * (i + 1) + seed)
        for n in range(board.max() + 1):
            on, draw = board == n, more if n else rnd        # only the first draws from rnd: the parts that follow keep their look
            c = v[on] - v[on].mean(0)
            axes = np.linalg.svd(c, full_matrices=False)[2]
            g[on] = c @ axes.T / (.45, .022, .022) + [draw.uniform(0, 90) for _ in range(3)]
            tone[on] = draw.random()
        if "grain" not in me.attributes:                     # a plant brings its own, along each branch
            me.attributes.new("grain", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", g.ravel())
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", v.ravel())
        me.attributes.new("owner", "INT", "POINT").data.foreach_set("value", np.full(len(v), i))
        me.attributes.new("part", "INT", "FACE").data.foreach_set("value", np.full(len(me.polygons), i))
        me.attributes.new("piece", "FLOAT", "POINT").data.foreach_set("value", tone)
        if p["views"]:
            views.lay(me, p["views"])
        select(ob)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(p["smooth"]))
        obs.append(ob)
    select(*obs)
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = key
    ob.data.uv_layers.active = ob.data.uv_layers["UVMap"]
    m = ob.modifiers.new("flat", "WEIGHTED_NORMAL")     # broad faces stay flat beside their bevels
    m.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier="flat")
    m = ob.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="tri")
    return ob, set(made.values())


def boards(me):
    """Which connected piece each point of a mesh belongs to, from 0: a part may hold several boards."""
    ends = np.empty(len(me.edges) * 2, int)
    me.edges.foreach_get("vertices", ends)
    a, b = ends.reshape(-1, 2).T
    label = np.arange(len(me.vertices))
    while True:                                          # the lowest number of a piece spreads along its edges
        low, new = np.minimum(label[a], label[b]), label.copy()
        np.minimum.at(new, a, low)
        np.minimum.at(new, b, low)
        new = new[new]
        if (new == label).all():
            return np.unique(label, return_inverse=True)[1]
        label = new


def plain(name, look, colour, *_, marks=(), seen=None, glow=0, worn=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = looks.rgb(colour or looks.LOOKS[look][0])
    b.inputs["Roughness"].default_value = looks.LOOKS[look][3]
    if seen:
        m.node_tree.links.new(views.tone(m.node_tree, seen), b.inputs["Base Color"])
    if look in looks.GLASS:
        m.node_tree.links.new(looks.seen_through(b.inputs["Base Color"].default_value[:], looks.LOOKS[look][3], m.node_tree), m.node_tree.nodes["Material Output"].inputs[0])
        return m
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = b.inputs["Base Color"].default_value[:], glow
    tone = tuple(b.inputs["Base Color"].default_value)
    if worn:
        tone, solid = photo.tone(m.node_tree, worn, looks.rest(m.node_tree.nodes))
        if worn["holes"]:
            looks.cut(m.node_tree, solid, b)
        if worn["tint"]:
            mix = m.node_tree.nodes.new("ShaderNodeMix")
            mix.data_type, mix.blend_type, mix.inputs[0].default_value, mix.inputs[7].default_value = "RGBA", "MULTIPLY", 1, looks.rgb(worn["tint"])
            m.node_tree.links.new(tone, mix.inputs[6])
            tone = mix.outputs[2]
        m.node_tree.links.new(tone, b.inputs["Base Color"])
        if glow:
            m.node_tree.links.new(tone, b.inputs["Emission Color"])
    if marks:
        m.node_tree.links.new(looks.stamp(m.node_tree, tone, marks)[0], b.inputs["Base Color"])
    return m


def select(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def spread(ob):
    """Share of the texture that the model covers."""
    me = ob.data
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers.active.data.foreach_get("uv", uv)
    a, b, c = uv.reshape(-1, 3, 2).transpose(1, 0, 2)       # every face is a triangle by now
    (ax, ay), (bx, by) = (b - a).T, (c - a).T
    return np.abs(ax * by - ay * bx).sum() / 2


def flatten(ob):
    """Lays each unrolled piece on its own mean plane, at its real size, turned so that it fills its box best."""
    me = ob.data
    co, corner = np.empty(len(me.vertices) * 3), np.empty(len(me.loops), int)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", corner)
    t = co.reshape(-1, 3)[corner].reshape(-1, 3, 3)
    area = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    uv = np.empty((len(t), 3, 2))
    a = np.radians(np.arange(0, 90, 2))
    turns = np.stack((np.cos(a), -np.sin(a), np.sin(a), np.cos(a)), 1).reshape(-1, 2, 2)
    for k, island in enumerate(mesh_linked_uv_islands(me)):
        out = area[island].sum(0)
        out /= max(np.linalg.norm(out), 1e-20)
        side = np.cross(np.eye(3)[np.abs(out).argmin()], out)
        side /= max(np.linalg.norm(side), 1e-20)
        flat = t[island] @ np.stack((side, np.cross(out, side)), 1)
        boxes = np.ptp(flat.reshape(-1, 2) @ turns, axis=1)            # one for each turn
        uv[island] = flat @ turns[boxes.prod(1).argmin()]
        uv[island] += (10 * (k % 64), 10 * (k // 64))       # apart, or two that share an edge would join; in rows: far from 0, Blender's floats round to a millimetre
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())


def unwrap(ob, size, kit=None):
    """Lays the model out in its texture."""
    if kit and len(kit.parts) == 1 and "strip" in ob.data.attributes:       # a plant comes with its layout: a strip for each branch
        at = np.empty(len(ob.data.loops) * 3, np.float32)
        ob.data.attributes["strip"].data.foreach_get("vector", at)
        ob.data.uv_layers["UVMap"].data.foreach_set("uv", at.reshape(-1, 3)[:, :2].ravel())
        return
    def edit(*steps):
        select(ob)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        for step in steps:
            step()
        bpy.ops.object.mode_set(mode="OBJECT")

    def everything():
        bpy.ops.uv.select_all(action="SELECT")
    edit(lambda: bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.002))
    flatten(ob)
    unfold.apart(ob.data)
    # quarter turns only: free ones (Blender 5.2) can stretch one piece over the whole texture, and shrink all the others
    edit(everything, lambda: bpy.ops.uv.pack_islands(margin=3 / size, rotate=True, rotate_method="CARDINAL"))


# map: how it is baked, and how finely
MAPS = {"color": ("EMIT", 6), "normal": ("NORMAL", 3), "rough": ("EMIT", 3), "metal": ("EMIT", 3), "ao": ("EMIT", 8), "glow": ("EMIT", 3), "mask": ("EMIT", 4)}


def bake(ob, materials, folder, key, size, maps):
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.use_denoising = "CYCLES", "CPU", False
    sc.render.bake.margin = max(4, size // 128)
    thin = unfold.thin(ob.data, size)
    for which in maps:
        kind, samples = MAPS[which]
        im = bpy.data.images.new(f"{key}_{which}", size, size, alpha=False)
        im.colorspace_settings.name = "sRGB" if which == "color" else "Non-Color"
        for m in materials:
            looks.show(m, which)
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = im
            m.node_tree.nodes.active = n
        sc.cycles.samples = samples
        bpy.ops.object.bake(type=kind)
        slivers.fill(im, thin)
        im.filepath_raw, im.file_format = str(folder / f"{key}_{which}.png"), "PNG"
        im.save()


def texture_size(ob, density):
    area = sum(p.area for p in ob.data.polygons)
    return min(2048, max(256, 2 ** round(math.log2(math.sqrt(area / .62) * density))))


def finished(ob, kit, key, folder, maps):
    """The model wearing its baked maps, as the game shows it (less the shaded recesses: here the light finds them by itself)."""
    m = bpy.data.materials.new(key + "_baked")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    for which in (w for w in maps if w not in ("ao", "mask")):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(folder / f"{key}_{which}.png"))
        if which == "color":
            L.new(t.outputs[0], b.inputs["Base Color"])
            L.new(t.outputs[0], b.inputs["Emission Color"])
            continue
        t.image.colorspace_settings.name = "Non-Color"
        if which == "glow":
            lit = N.new("ShaderNodeMath")
            lit.operation, lit.inputs[1].default_value = "MULTIPLY", brightest(kit)
            L.new(t.outputs[0], lit.inputs[0])
            L.new(lit.outputs[0], b.inputs["Emission Strength"])
        elif which in ("rough", "metal"):
            L.new(t.outputs[0], b.inputs["Roughness" if which == "rough" else "Metallic"])
        else:
            n = N.new("ShaderNodeNormalMap")
            L.new(t.outputs[0], n.inputs["Color"])
            L.new(n.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    pane = m.copy()                                      # the same maps, seen through
    n = pane.node_tree.nodes
    tone, rough = (n["Principled BSDF"].inputs[i].links[0].from_socket for i in ("Base Color", "Roughness"))
    pane.node_tree.links.new(looks.seen_through(tone, rough, pane.node_tree), n["Material Output"].inputs[0])
    ob.data.materials.append(pane)
    if "mask" in maps:
        wire = m.copy()
        n = wire.node_tree.nodes
        mask = n.new("ShaderNodeTexImage")
        mask.image = bpy.data.images.load(str(folder / f"{key}_mask.png"))
        mask.image.colorspace_settings.name = "Non-Color"
        looks.cut(wire.node_tree, mask.outputs[0], n["Principled BSDF"])
        ob.data.materials.append(wire)
    own = kinds(ob, kit)
    ob.data.polygons.foreach_set("material_index", (own == GLASS) + 2 * (own == CUT))


MAIN, GLASS, WOOD, LEAVES, CUT = range(5)      # what a face is made of in the game: one material each, on the same pictures
NAMES = {MAIN: "", GLASS: "_glass", WOOD: "_wood", LEAVES: "_leaves", CUT: "_cut"}


def kind_of(p):
    return GLASS if p["look"] in looks.GLASS else CUT if p["holes"] else WOOD if p["sways"] else MAIN


def kinds(ob, kit):
    """The material of each face."""
    part = np.empty(len(ob.data.polygons), int)
    ob.data.attributes["part"].data.foreach_get("value", part)
    return np.array([kind_of(p) for p in kit.parts])[part]


def brightest(kit):
    return max([p["glow"] for p in kit.parts], default=0)


def points(ob, name=None):
    """The points of the model, or one of their attributes."""
    me = ob.data
    if name == "owner":                                  # the others are three numbers each
        out = np.empty(len(me.vertices), int)
        me.attributes[name].data.foreach_get("value", out)
        return out
    out = np.empty(len(me.vertices) * 3)
    if name:
        me.attributes[name].data.foreach_get("vector", out)
    else:
        me.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def place(ob, at):
    ob.data.vertices.foreach_set("co", at.ravel())
    ob.data.update()


def spread_out(ob, kit):
    """Moves the pieces that come apart away from the rest, unturned, so that the inside of a box is not painted dark; and glass, which lets the
    light in. Returns the points at rest."""
    at = points(ob)
    groups = np.array([kit.rig.group(p["bone"] if isinstance(p["bone"], str) else p["bone"][0]) for p in kit.parts])[points(ob, "owner")]
    groups = groups + np.array([(p["look"] in looks.GLASS or p["holes"]) * (len(kit.parts) + 1) for p in kit.parts])[points(ob, "owner")]
    groups = np.unique(groups, return_inverse=True)[1].reshape(groups.shape)
    far, side = np.ptp(at, axis=0).max() * 3 + 1, math.ceil(math.sqrt(groups.max() + 1))      # in a square: at the end of a line of a hundred, numbers would lose their tenths of a millimetre
    place(ob, at + np.c_[groups % side * far, groups // side * far, groups * 0])
    return at


def corners(ob):
    """(place, texture place and normal of each different corner; which of them each triangle uses; which point each one is; the triangles kept)."""
    me = ob.data
    n = len(me.loops)
    co, at, no, uv = np.empty(len(me.vertices) * 3), np.empty(n, int), np.empty(n * 3), np.empty(n * 2)
    me.vertices.foreach_get("co", co)
    me.loops.foreach_get("vertex_index", at)
    me.corner_normals.foreach_get("vector", no)
    me.uv_layers["UVMap"].data.foreach_get("uv", uv)
    corner = np.c_[co.reshape(-1, 3)[at].round(5), uv.reshape(-1, 2).round(5), no.reshape(-1, 3).round(3)]
    corner, first, index = np.unique(corner, axis=0, return_index=True, return_inverse=True)
    index = index.reshape(-1, 3)
    kept = (index[:, 0] != index[:, 1]) & (index[:, 1] != index[:, 2]) & (index[:, 0] != index[:, 2])
    return corner, index[kept], at[first], kept


def obj_text(ob, kit, key):
    """The game's axes: ModelDoc turns (a, b, c) into (c, a, b), so (y, z, x) is written."""
    corner, index, _, kept = corners(ob)
    sets = by_material(ob, kit, key, index, kept)
    if kit.leaves:                                       # the game reads the .dmx; here they count for the size, the budget and the page
        l = kit.leaves
        sets.append((key + NAMES[LEAVES], l["triangles"] + len(corner)))
        corner = np.concatenate([corner, np.c_[l["points"], l["uv"], l["normals"]]])
    out = [f"# {key}, made by Forge sbox\n"]
    out += [f"v {y:.5f} {z:.5f} {x:.5f}\n" for x, y, z in corner[:, :3]]
    out += [f"vt {u:.5f} {v:.5f}\n" for u, v in corner[:, 3:5]]
    out += [f"vn {y:.3f} {z:.3f} {x:.3f}\n" for x, y, z in corner[:, 5:]]
    for name, faces in sets:
        out.append(f"usemtl {name}\n")
        out += ["f " + " ".join(f"{i}/{i}/{i}" for i in t) + "\n" for t in faces + 1]
    return "".join(out)


def by_material(ob, kit, key, index, kept):
    """[(name of the material, its triangles)]"""
    kind = kinds(ob, kit)[kept]
    return [(key + NAMES[k], index[kind == k]) for k in np.unique(kind).tolist()]


def solid_text(kit, key, bone=None):
    """The collision, or the part of it that one bone carries."""
    if not kit.hulls:
        box = [p["solid"].box() for p in kit.parts if len(p["solid"].me.polygons)]      # as in assemble: a buried piece is empty
        lo, hi = [min(b[0][i] for b in box) for i in range(3)], [max(b[1][i] for b in box) for i in range(3)]
        kit.hull(kit.box(*(b - a for a, b in zip(lo, hi)), at=((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])), bone="pelvis" if kit.wearer else "root")
    v, f = [], []
    for s, mine in zip(kit.hulls, kit.hull_bones):
        if bone and mine != bone:
            continue
        base = len(v) + 1
        v += [tuple(p.co) for p in s.me.vertices]
        f += [[base + i for i in q.vertices] for q in s.me.polygons]
    k = INCH if bone else 1                              # with a bone, import_scale would move the bone's place too: inches then
    return (f"# collision of {key}\n" + "".join(f"v {y * k:.4f} {z * k:.4f} {x * k:.4f}\n" for x, y, z in v) + "usemtl collision\n"
            + "".join("f " + " ".join(map(str, t)) + "\n" for t in f))


def blocks(name, **said):
    """A template with as many copies of its repeated block as `each` has lines, between two %% lines."""
    text = (TEMPLATES / name).read_text(encoding="utf-8")
    each = said.pop("each", None)
    if each is not None:
        head, block, tail = text.split("%%\n")
        text = head + "".join(Template(block).safe_substitute(e) for e in each) + tail
    return Template(text).substitute(said)


LOD = '''					{
						_class = "LODGroup"
						switch_threshold = 0.0
						meshes = [ "body$n", "hair$n" ]
					},
'''
# with hair, s&box must not simplify by itself: it would cut the locks to crumbs. lod.py says where each starts. (share of the triangles, one lock in how many)
FAR = ((.45, 3), (.16, 9))
HAIR_MESH = '''					{
						_class = "RenderMeshFile"
						name = "$name"
						filename = "$at_$name.dmx"
						import_translation = [ 0.0, 0.0, 0.0 ]
						import_rotation = [ 0.0, 0.0, 0.0 ]
						import_scale = 1.0
						align_origin_x_type = "None"
						align_origin_y_type = "None"
						align_origin_z_type = "None"
						parent_bone = ""
						import_filter =
						{
							exclude_by_default = false
							exception_list = [  ]
						}
					},
'''
HAIR_PAINT = '''							{
								from = "$key_hair.vmat"
								to = "$at_hair.vmat"
							},
'''


def skins(kit):
    """Notes the skins that carry hair, before the parts become one."""
    for h in kit.hairs:
        me = next(p["solid"].me for p in kit.parts if p["name"] == h["on"])
        p, no = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", p)
        me.vertex_normals.foreach_get("vector", no)
        me.calc_loop_triangles()
        h["skin"] = p.reshape(-1, 3), no.reshape(-1, 3), np.array([f.vertices[:] for f in me.loop_triangles])


def hairy(ob, kit, links):
    """The cards of a model and its bones for them, or None: dict(points, uv, normals, triangles, links) and the picture they wear. See hair.py."""
    if not kit.hairs:
        return None
    r, made, inks = np.random.default_rng(5), [], []
    at, owner = points(ob), points(ob, "owner")
    names = [p["name"] for p in kit.parts]
    many = lambda v, q: np.array([v(*p) for p in q.tolist()], float) if callable(v) else np.broadcast_to(np.array(v, float), (len(q), *np.shape(v)))
    for h in kit.hairs:
        k = names.index(h["on"])
        p, no, t = h["skin"]
        tree = BVHTree.FromPolygons(p.tolist(), t.tolist())

        def nearest(q, p=p, no=no, t=t, tree=tree):
            on, _, f, _ = tree.find_nearest(Vector(q))
            a, b, c = p[t[f]]
            n = np.array(corner_weights(np.array(on), a, b, c)) @ no[t[f]]
            return np.array(on), n / max(np.linalg.norm(n), 1e-9)
        roots, out, _ = hair.scattered(p, no, t, h["count"], h["where"], r)
        if not len(roots):
            raise RecipeError(f"hair on {h['on']}: where= leaves no place for it")
        long, wide = many(h["long"], roots) * r.uniform(.75, 1.2, len(roots)), many(h["wide"], roots) * r.uniform(.8, 1.2, len(roots))
        lie = hair.unit(many(h["lie"], roots)) + r.normal(0, .16, (len(roots), 3))
        seen = kit.parts[k]["views"]
        if seen:                                         # the mean of the skin that the lock covers: one pixel says little
            ink = np.mean([views.colours(seen, roots + r.normal(0, .015, roots.shape), out) for _ in range(16)], 0)
        else:
            ink = np.tile(looks.rgb(kit.parts[k]["colour"] or looks.LOOKS[kit.parts[k]["look"]][0])[:3], (len(roots), 1)) * r.uniform(.7, 1.3, (len(roots), 1))
        tone = many(h["tone"], roots)
        made.append((roots, out, lie, long, wide, many(h["lift"], roots) * r.uniform(.5, 1.5, len(roots)), nearest, h["steps"], np.flatnonzero(owner == k)))
        inks.append(ink * tone[:, None])
    tones, which = hair.palette(np.concatenate(inks))
    parts, base, first = [], 0, 0
    for (roots, out, lie, long, wide, lift, nearest, steps, mine) in made:
        c = hair.cards(roots, out, lie, long, wide, lift, which[first:first + len(roots)], nearest, r, steps)
        # every card moves as the point of the skin it grows on
        close = np.array([mine[((at[mine] - q) ** 2).sum(1).argmin()] for q in roots])[c["root"]]
        parts.append((c["points"], c["uv"], c["normals"], c["triangles"] + base, close, c["root"] + first))
        base, first = base + len(c["points"]), first + len(roots)
    co, uv, no, tri, close, root = (np.concatenate(x) for x in zip(*parts))
    return dict(points=co, uv=uv, normals=no, triangles=tri, root=root, links=(links[0][close], links[1][close]) if links else None, picture=hair.picture(tones))


def corner_weights(q, a, b, c):
    """What each corner of a triangle counts for at a point of it."""
    u, v, w = b - a, c - a, q - a
    uu, uv, vv, wu, wv = u @ u, u @ v, v @ v, w @ u, w @ v
    d = uu * vv - uv * uv
    if d < 1e-20:
        return 1.0, 0.0, 0.0
    y, z = (vv * wu - uv * wv) / d, (uu * wv - uv * wu) / d
    return 1 - y - z, y, z


def shown_hair(made, folder, key):
    """The cards as an object, for the pictures; and their two maps in the folder."""
    a = made["picture"]
    (folder / f"{key}_hair_color.png").write_bytes(hair.png(a[..., :3]))
    (folder / f"{key}_hair_mask.png").write_bytes(hair.png(a[..., 3]))
    me = bpy.data.meshes.new("hair")
    one = len(made["triangles"])
    me.from_pydata(made["points"].tolist(), [], made["triangles"].tolist())
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", made["uv"][made["triangles"].ravel()].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * one)
    me.normals_split_custom_set_from_vertices(made["normals"].tolist())
    ob = link(me, "hair")
    m = bpy.data.materials.new("hair")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b, back = N["Principled BSDF"], N.new("ShaderNodeNewGeometry")
    b.inputs["Roughness"].default_value = .95
    ink, mask = N.new("ShaderNodeTexImage"), N.new("ShaderNodeTexImage")
    ink.image, mask.image = (bpy.data.images.load(str(folder / f"{key}_hair_{w}.png"), check_existing=False) for w in ("color", "mask"))
    mask.image.colorspace_settings.name = "Non-Color"
    cut = N.new("ShaderNodeMath")                        # as the game does: there or not; and only the face turned to the eye
    cut.operation, cut.inputs[1].default_value = "GREATER_THAN", .4
    front = N.new("ShaderNodeMath")
    front.operation = "MULTIPLY"
    other = N.new("ShaderNodeMath")
    other.operation, other.inputs[0].default_value = "SUBTRACT", 1.0
    L.new(back.outputs["Backfacing"], other.inputs[1])
    L.new(mask.outputs[0], cut.inputs[0])
    L.new(cut.outputs[0], front.inputs[0])
    L.new(other.outputs[0], front.inputs[1])
    L.new(ink.outputs[0], b.inputs["Base Color"])
    L.new(front.outputs[0], b.inputs["Alpha"])
    me.materials.append(m)
    return ob


def shown_leaves(kit, folder, key):
    """The leaves as an object, for the pictures; and their maps in the folder."""
    l = kit.leaves
    for w, a in l["maps"].items():
        (folder / f"{key}_leaves_{w}.png").write_bytes(hair.png(a))
    me = bpy.data.meshes.new("leaves")
    me.from_pydata(l["points"].tolist(), [], l["triangles"].tolist())
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", l["uv"][l["triangles"].ravel()].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(l["normals"].tolist())
    ob = link(me, "leaves")
    m = bpy.data.materials.new("leaves")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = .7
    ink, mask = N.new("ShaderNodeTexImage"), N.new("ShaderNodeTexImage")
    ink.image, mask.image = (bpy.data.images.load(str(folder / f"{key}_leaves_{w}.png"), check_existing=False) for w in ("color", "mask"))
    lean, relief = N.new("ShaderNodeTexImage"), N.new("ShaderNodeNormalMap")
    lean.image = bpy.data.images.load(str(folder / f"{key}_leaves_normal.png"), check_existing=False)
    mask.image.colorspace_settings.name = lean.image.colorspace_settings.name = "Non-Color"
    L.new(lean.outputs[0], relief.inputs["Color"])
    L.new(relief.outputs[0], b.inputs["Normal"])
    cut = N.new("ShaderNodeMath")
    cut.operation, cut.inputs[1].default_value = "GREATER_THAN", .4
    L.new(mask.outputs[0], cut.inputs[0])
    L.new(ink.outputs[0], b.inputs["Base Color"])
    L.new(cut.outputs[0], b.inputs["Alpha"])
    glow, both = N.new("ShaderNodeBsdfTranslucent"), N.new("ShaderNodeMixShader")       # the sun through a leaf
    L.new(ink.outputs[0], glow.inputs[0])
    gone, whole = N.new("ShaderNodeBsdfTransparent"), N.new("ShaderNodeMixShader")
    both.inputs[0].default_value = .35
    b.inputs["Alpha"].links and L.remove(b.inputs["Alpha"].links[0])
    for plug, v in ((both.inputs[1], b.outputs[0]), (both.inputs[2], glow.outputs[0]), (whole.inputs[0], cut.outputs[0]), (whole.inputs[1], gone.outputs[0]), (whole.inputs[2], both.outputs[0]),
                    (N["Material Output"].inputs[0], whole.outputs[0])):
        L.new(v, plug)
    me.materials.append(m)
    return ob


def growing(ob, kit, key, assets, folder):
    """What a plant has more: its meshes, near and far, with the colours that the wind reads, and its two materials."""
    out, wind = assets / folder, points(ob, "wind")
    blow = kit.leaves["wind"]
    sway = min(25.0, plant.sway(kit.leaves["height"]) * blow ** .5)
    for n, (share, one, larger) in enumerate(((1, 1, 1), *PLANT)):
        if n:
            c, f, near, kept, less = lesser(ob, share)
            sets = by_material(less, kit, key, f, kept)
            bpy.data.objects.remove(less)
        else:
            c, f, near, kept = corners(ob)
            sets = by_material(ob, kit, key, f, kept)
        l = plant.fewer(kit.leaves, one, larger) if n else kit.leaves
        sets.append((key + NAMES[LEAVES], l["triangles"] + len(c)))
        colours = np.concatenate([np.c_[wind[near], np.ones(len(near))], l["colours"]])
        dmx.mesh(out / f"{key}{n or ''}.dmx", key, [], np.concatenate([c[:, :3], l["points"]]) * INCH, np.concatenate([c[:, 5:], l["normals"]]),
                 np.concatenate([c[:, 3:5], l["uv"]]), sets, None, key, colours)
    said = dict(key=key, folder=folder, sway=f"{sway:.3f}", edge=f"{plant.EDGE * blow:.3f}", branch=f"{plant.BRANCH * blow:.3f}", through=" ".join(f"{min(1, v * k):.3f}" for v, k in zip(kit.leaves["mean"] ** (1 / 2.2), (1.35, 1.35, .9))))
    return {f"{key}_{w}.vmat": Template((TEMPLATES / f"{w}.vmat").read_text(encoding="utf-8")).substitute(said) for w in ("wood", "leaves")}


# share of the triangles of the wood, one sprig in how many, how much larger: measured in s&box, so that as much is covered
PLANT = ((.5, 2, 1.41), (.25, 3, 1.6))
PLANT_MESH = HAIR_MESH.replace("$at_$name.dmx", "$at$n.dmx").replace("$name", "lod$n")


def lesser(ob, share):
    """(corner, triangles, which point of the model is nearest to each, the triangles kept, the lighter object: to remove) on the same texture."""
    m = ob.modifiers.new("far", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = share, True
    less = bpy.data.objects.new("far", bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())))
    ob.modifiers.remove(m)
    corner, index, which, kept = corners(less)
    tree = KDTree(len(ob.data.vertices))
    for i, p in enumerate(points(ob)):
        tree.insert(p, i)
    tree.balance()
    near = np.array([tree.find(p)[1] for p in points(less)])[which]
    return corner, index, near, kept, less


def moving(ob, kit, key, assets, folder, links, wears=None, cards=None):
    """What a model with bones has more: its mesh with them, its clips, its graph, and a prefab that plays them."""
    rig, out, at = kit.rig, assets / folder, f"{folder}/{key}"
    corner, index, which, kept = corners(ob)
    dmx.mesh(out / f"{key}.dmx", key, rig.bones(), corner[:, :3] * INCH, corner[:, 5:], corner[:, 3:5], by_material(ob, kit, key, index, kept), (links[0][which], links[1][which]), key)
    if cards:
        dmx.mesh(out / f"{key}_hair.dmx", f"{key}_hair", rig.bones(), cards["points"] * INCH, cards["normals"], cards["uv"], cards["triangles"], cards["links"], f"{key}_hair")
        for n, (share, one) in enumerate(FAR, 1):
            c, f, near, kept, less = lesser(ob, share)
            sets = by_material(less, kit, key, f, kept)      # glass stays glass from afar
            bpy.data.objects.remove(less)
            dmx.mesh(out / f"{key}_body{n}.dmx", key, rig.bones(), c[:, :3] * INCH, c[:, 5:], c[:, 3:5], sets, (links[0][near], links[1][near]), key)
            p, f = hair.fewer(cards, one)
            dmx.mesh(out / f"{key}_hair{n}.dmx", f"{key}_hair", rig.bones(), p * INCH, cards["normals"], cards["uv"], f, cards["links"], f"{key}_hair")
    skel = person.SKEL if kit.wearer else f"{at}.skel"
    files = {} if kit.wearer else {f"{key}.skel": graph.skeleton(f"{at}.dmx", rig.masks, rig.names)}
    clips = {}
    for c in rig.clips.values():
        rig.write_clip(out / f"{key}_{c.name}.dmx", c)
        files[f"{key}_{c.name}.anim"] = graph.animation(f"{at}_{c.name}.dmx", skel)
        clips[c.name] = f"{at}_{c.name}.anim", c.loop
    if kit.wearer:
        if rig.graph:
            files[f"{key}.ag"] = graph.written(rig.graph, person.MODEL, skel, clips)
        files[f"{key}.clothing"] = graph.clothing(key, f"{at}.vmdl", wears or {})
        files[f"{key}.prefab"] = graph.worn(key, f"{at}.vmdl", person.MODEL, f"{at}.ag" if rig.graph else person.GRAPH)
    elif rig.graph:
        files[f"{key}.ag"] = graph.written(rig.graph, f"{at}.vmdl", f"{at}.skel", clips)
        files[f"{key}.prefab"] = graph.prefab(key, f"{at}.vmdl", f"{at}.ag", kit.lights)
        if rig.graph[0] == "creature":                   # and one to play as
            root = json.loads((TEMPLATES / "player.json").read_text(encoding="utf-8"))
            files[f"{key}_player.prefab"] = graph.packed(graph.player(root, f"{key}_player", f"{at}.vmdl", f"{at}.ag", rig.graph[1]["size"], rig.graph[1]["speeds"]))
    return files


def pushed(model):
    """A .vmdl whose collision is one hull per piece instead of a mesh: only hulls have a weight, for what falls and is picked up."""
    mesh = "maxMeshVertices = 0\n\t\t\t\t\t\tqemError = 0.0"
    if model.count(mesh) != 1:
        raise ValueError("this .vmdl has no collision mesh")
    hull = ("faceMergeAngle = 10.0", "maxHullVertices = 0", 'import_mode = "HullPerElement"', 'optimization_algorithm = "QEM"')
    return model.replace('"PhysicsMeshFile"', '"PhysicsHullFile"').replace(mesh, "\n\t\t\t\t\t\t".join(hull))


def in_hands(ob, kit, key, assets, folder, links):
    """What an object for the hands has more: its first person (a second model that has the bones of the arms, its clips, its graph) and three prefabs."""
    hand, out, view = kit.hand, assets / folder, f"{key}_v"
    rig, at = hand.view, f"{folder}/{view}"
    corner, index, which, kept = corners(ob)
    bones, pulls = hand.links(*links)
    dmx.mesh(out / f"{view}.dmx", key, rig.bones(), corner[:, :3] * INCH, corner[:, 5:], corner[:, 3:5], by_material(ob, kit, key, index, kept), (bones[which], pulls[which]), key)
    said = dict(key=view, folder=folder, surface="default", hair_mesh="", lods="", hair_material="", hair_shown="")
    model = blocks("rigged.vmdl", **said, each=[]).replace(f'from = "{view}.vmat"', f'from = "{key}.vmat"').replace(f'to = "{folder}/{view}.vmat"', f'to = "{folder}/{key}.vmat"')
    model = re.sub(r"\t\t\t\{\n\t\t\t\t_class = \"LODGroupList\".*?\n\t\t\t\},\n", "", model, flags=re.S)          # seen from one distance only
    files, clips = {f"{view}.vmdl": model, f"{view}.skel": graph.skeleton(f"{at}.dmx")}, {}
    for c in rig.clips.values():
        rig.write_clip(out / f"{view}_{c.name}.dmx", c)
        files[f"{view}_{c.name}.anim"] = graph.animation(f"{at}_{c.name}.dmx", f"{at}.skel")
        clips[c.name] = f"{at}_{c.name}.anim", c.loop
    files[f"{view}.ag"] = graph.written(("held", hand.actions), f"{at}.vmdl", f"{at}.skel", clips)
    files[f"{key}_vm.prefab"] = graph.view_prefab(f"{key}_vm", f"{at}.vmdl", f"{at}.ag", held.ARMS_MODEL, hand.muzzle, hand.eject)
    files[f"{key}_wm.prefab"] = graph.world_prefab(f"{key}_wm", f"{folder}/{key}.vmdl", hand.grip, hand.muzzle, hand.eject)
    files[f"{key}.prefab"] = graph.weapon_prefab(key, f"{folder}/{key}.vmdl", folder, hand.weapon())
    return files


def remapped(model, folder, names):
    """A .vmdl with more materials, each beside the model under its own name."""
    row = '\t\t\t\t\t\t\t{{\n\t\t\t\t\t\t\t\tfrom = "{0}.vmat"\n\t\t\t\t\t\t\t\tto = "{1}/{0}.vmat"\n\t\t\t\t\t\t\t}},\n'
    end = "\t\t\t\t\t\t]\n\t\t\t\t\t\tuse_global_default"
    if model.count(end) != 1:
        raise ValueError("this .vmdl has no list of materials")
    return model.replace(end, "".join(row.format(n, folder) for n in names) + end)


def switched(model, those):
    """A .vmdl with a second set of materials, "off", where nothing shines."""
    end = '\t\t\t\t\t\tglobal_default_material = "materials/default.vmat"\n\t\t\t\t\t},\n'
    if model.count(end) != 1:
        raise ValueError("this .vmdl has no default set of materials")
    row = '\t\t\t\t\t\t\t{{\n\t\t\t\t\t\t\t\tfrom = "{0}.vmat"\n\t\t\t\t\t\t\t\tto = "{0}_off.vmat"\n\t\t\t\t\t\t\t}},\n'
    return model.replace(end, end + '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "off"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n'
                         + "".join(row.format(at) for at in those) + "\t\t\t\t\t\t]\n\t\t\t\t\t},\n")


def shining(paint, picture, most):
    """A .vmat of complex.shader whose picture `picture` says where it shines, in its own colours."""
    if "shaders/complex.shader" not in paint:
        raise RecipeError("a part glows, and the material of forge.json is not made for shaders/complex.shader: nothing would shine")
    head, _, tail = paint.rpartition("}")
    return head + f"""\t"F_SELF_ILLUM"\t\t"1"
\t"TextureSelfIllumMask"\t\t"{picture}"
\t"g_flSelfIllumAlbedoFactor"\t\t"1.000"
\t"g_flSelfIllumBrightness"\t\t"{most:.3f}"
\t"g_flSelfIllumScale"\t\t"1.000"
\t"g_vSelfIllumTint"\t\t"[1.000000 1.000000 1.000000 0.000000]"
}}""" + tail


def write(ob, kit, key, assets, folder, surface, material, links=None, wears=None, cards=None):
    """Writes the text files; the maps are already there. folder: from Assets; material: the .vmat template; links: the bones of each point."""
    said = dict(key=key, folder=folder, surface=surface)
    solid = solid_text(kit, key)                         # first: it makes the box of a recipe without hull
    if kit.hand:                                         # on the ground and in the hand of others, it is a prop like another
        files = {f"{key}.vmdl": pushed(blocks("model.vmdl", **said, lods=lod.auto())), **in_hands(ob, kit, key, assets, folder, links)}
    elif links:
        solids = list(dict.fromkeys(kit.hull_bones))
        at = f"{folder}/{key}"
        names = ["hair", *(f"{w}{n}" for n in range(1, len(FAR) + 1) for w in ("body", "hair"))]
        said_more = dict(hair_mesh="".join(HAIR_MESH.replace("$at", at).replace("$name", n) for n in names) if cards else "",
                         lods="".join(LOD.replace("$n", str(n)) for n in range(1, len(FAR) + 1)) if cards else lod.auto(), hair_material=HAIR_PAINT.replace("$key", key).replace("$at", at) if cards else "",
                         hair_shown=', "hair"' if cards else "")
        files = {f"{key}.vmdl": blocks("rigged.vmdl", **said, **said_more, each=[dict(bone=b) for b in solids]), **moving(ob, kit, key, assets, folder, links, wears, cards),
                 **{f"{key}_col_{b}.obj": solid_text(kit, key, b) for b in solids}}
        if cards:
            files[f"{key}_hair.vmat"] = Template((TEMPLATES / "hair.vmat").read_text(encoding="utf-8")).substitute(said)
    elif kit.leaves:
        at = f"{folder}/{key}"
        more = dict(meshes="".join(PLANT_MESH.replace("$at", at).replace("$n", str(n or "")).replace('"lod"', '"lod0"') for n in range(len(PLANT) + 1)),
                    lods="".join(LOD.replace('"body$n", "hair$n"', f'"lod{n}"') for n in range(1, len(PLANT) + 1)))
        files = {f"{key}.vmdl": blocks("plant.vmdl", **said, **more), **growing(ob, kit, key, assets, folder)}
    else:
        files = {f"{key}.vmdl": blocks("model.vmdl", **said, lods=lod.auto())}
    paint = Template(Path(material).read_text(encoding="utf-8")).substitute(said)
    made = sorted({kind_of(p) for p in kit.parts} - {MAIN} | ({LEAVES} if kit.leaves else set()))
    if GLASS in made:
        files[f"{key}_glass.vmat"] = Template((TEMPLATES / "glass.vmat").read_text(encoding="utf-8")).substitute(said)
    if CUT in made:
        wire = Template((TEMPLATES / "cut.vmat").read_text(encoding="utf-8")).substitute(said)
        if all(p["photo"] and p["photo"]["share"] < photo.FINE for p in kit.parts if p["holes"]):       # wire: see-through at any distance, but without a shadow
            wire = wire.replace("F_ALPHA_TEST", "F_TRANSLUCENT")
        files[f"{key}_cut.vmat"] = wire if kit.metal else wire.replace('\t"F_METALNESS_TEXTURE"\t\t"1"\n', "").replace(f"{folder}/{key}_metal.png", "[0.000 0.000 0.000 0.000]")
    models = [f"{key}.vmdl", *([f"{key}_v.vmdl"] if kit.hand else [])]
    if brightest(kit):
        files[f"{key}_off.vmat"], paint = paint, shining(paint, f"{folder}/{key}_glow.png", brightest(kit))
        dark = [key]
        if CUT in made and any(p["glow"] for p in kit.parts if p["holes"]):
            dark.append(f"{key}_cut")
            files[f"{key}_cut_off.vmat"], files[f"{key}_cut.vmat"] = files[f"{key}_cut.vmat"], shining(files[f"{key}_cut.vmat"], f"{folder}/{key}_glow.png", brightest(kit))
        files.update({m: switched(files[m], [f"{folder}/{k}" for k in dark]) for m in models})
    files.update({m: remapped(files[m], folder, [key + NAMES[k] for k in made]) for m in models})
    if kit.lights and not links:
        files[f"{key}.prefab"] = graph.lit(key, f"{folder}/{key}.vmdl", kit.lights)
    at = np.concatenate([points(ob), kit.leaves["points"]]) if kit.leaves else points(ob)
    files[f"{key}.vmdl"] = lod.fitted(files[f"{key}.vmdl"], np.ptp(at.round(5), axis=0).tolist())           # rounded as in the .obj, which `check` reads
    files.update({f"{key}.obj": obj_text(ob, kit, key), f"{key}_col.obj": solid, f"{key}.vmat": paint})
    for name, text in files.items():
        (assets / folder / name).write_text(text, encoding="utf-8", newline="\n")
