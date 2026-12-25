"""From the parts of a recipe to what the game loads: one mesh, its maps, its collision, its .vmat and .vmdl. Runs in Blender."""
import math
import random
from pathlib import Path
from string import Template

import bpy
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import dmx
import fur
import graph
import looks
import person
from kit import RecipeError, link
from rig import INCH

TEMPLATES = Path(__file__).resolve().parent / "templates"


def hidden(parts, rig):
    """Drops the faces buried in another part: nobody sees them, and they would take triangles and texture. Not those that a movement uncovers."""
    groups = [rig.group(p["bone"] if isinstance(p["bone"], str) else p["bone"][0]) for p in parts]
    trees = []      # one per closed piece, not per part: a face across the gap between two planks of a part is seen
    for owner, p in enumerate(parts):
        for points, faces in pieces(p["solid"].me):
            lo, hi = (Vector([pick(v[i] for v in points) for i in range(3)]) for pick in (min, max))
            trees.append((BVHTree.FromPolygons(points, faces), lo, hi, owner))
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


def pieces(me):
    """The separate shells of a mesh: (points, faces) of each."""
    root = list(range(len(me.vertices)))

    def top(i):
        while root[i] != i:
            root[i] = i = root[root[i]]
        return i
    for e in me.edges:
        a, b = e.vertices
        root[top(a)] = top(b)
    shells = {}
    for f in me.polygons:
        points, faces, index = shells.setdefault(top(f.vertices[0]), ([], [], {}))
        for i in f.vertices:
            if i not in index:
                index[i] = len(points)
                points.append(me.vertices[i].co.copy())
        faces.append([index[i] for i in f.vertices])
    return [(points, faces) for points, faces, _ in shells.values()]


def assemble(kit, key, width, baked, metal=True, seed=0):
    """One object from the parts, its materials ready to bake (or plain colours for a quick look)."""
    rnd, made, obs = random.Random(3 + seed), {}, []
    boxes = [p["solid"].box() for p in kit.parts if len(p["solid"].me.polygons)]      # a piece wholly buried has nothing left
    size = max(max(hi[i] for _, hi in boxes) - min(lo[i] for lo, _ in boxes) for i in range(3))
    for i, p in enumerate(kit.parts):
        me = p["solid"].me
        if not len(me.polygons):
            continue
        ob = link(me, p["name"])
        look = (p["look"], p["colour"], p["wear"], p["dirt"], p["rust"])
        mine = [m for m in kit.marks if not m["on"] or p["name"] in m["on"]]
        kind = (look, tuple(id(m) for m in mine))
        if p["look"] not in looks.LOOKS:
            raise RecipeError(f"unknown look {p['look']}: {', '.join(looks.LOOKS)}")
        if kind not in made:
            made[kind] = looks.material(key, *look, width, len(made) * 3.7 + seed * 11.3, metal, min(.3, max(.03, size * .15)), mine) if baked else plain(key, *look, marks=mine)
        me.materials.clear()
        me.materials.append(made[kind])
        while me.uv_layers:
            me.uv_layers.remove(me.uv_layers[0])
        me.uv_layers.new(name="UVMap")
        # wood: the grain runs along the piece's own long side, and no two boards are the same
        v = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3)
        c = v - v.mean(0)
        axes = np.linalg.svd(c - 0, full_matrices=False)[2]
        g = c @ axes.T / (.45, .022, .022) + [rnd.uniform(0, 90) for _ in range(3)]
        me.attributes.new("grain", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", g.ravel())
        me.attributes.new("rest", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", v.ravel())
        me.attributes.new("owner", "INT", "POINT").data.foreach_set("value", np.full(len(v), i))
        me.attributes.new("part", "INT", "FACE").data.foreach_set("value", np.full(len(me.polygons), i))
        me.attributes.new("piece", "FLOAT", "POINT").data.foreach_set("value", np.full(len(v), rnd.random()))
        select(ob)
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(p["smooth"]))
        obs.append(ob)
    select(*obs)
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = key
    m = ob.modifiers.new("flat", "WEIGHTED_NORMAL")     # broad faces stay flat beside their bevels
    m.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier="flat")
    m = ob.modifiers.new("tri", "TRIANGULATE")
    bpy.ops.object.modifier_apply(modifier="tri")
    return ob, set(made.values())


def plain(name, look, colour, *_, marks=()):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = looks.rgb(colour or looks.LOOKS[look][0])
    b.inputs["Roughness"].default_value = looks.LOOKS[look][3]
    if marks:
        m.node_tree.links.new(looks.stamp(m.node_tree, tuple(b.inputs["Base Color"].default_value), marks)[0], b.inputs["Base Color"])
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
        uv[island, :, 0] += 10 * k                          # apart, or two that share an edge would join
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())


def unwrap(ob, size):
    """Lays the model out in its texture."""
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
    # quarter turns only: free ones (Blender 5.2) can stretch one piece over the whole texture, and shrink all the others
    edit(everything, lambda: bpy.ops.uv.pack_islands(margin=3 / size, rotate=True, rotate_method="CARDINAL"))


# map: how it is baked, and how finely
MAPS = {"color": ("EMIT", 6), "normal": ("NORMAL", 3), "rough": ("EMIT", 3), "metal": ("EMIT", 3), "ao": ("EMIT", 8)}


def bake(ob, materials, folder, key, size, maps):
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.use_denoising = "CYCLES", "CPU", False
    sc.render.bake.margin = max(4, size // 128)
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
        im.filepath_raw, im.file_format = str(folder / f"{key}_{which}.png"), "PNG"
        im.save()


def texture_size(ob, density):
    area = sum(p.area for p in ob.data.polygons)
    return min(2048, max(256, 2 ** round(math.log2(math.sqrt(area / .62) * density))))


def finished(ob, key, folder, maps):
    """The model wearing its baked maps, as the game shows it (less the shaded recesses: here the light finds them by itself)."""
    m = bpy.data.materials.new(key + "_baked")
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    for which in (w for w in maps if w != "ao"):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(folder / f"{key}_{which}.png"))
        if which == "color":
            L.new(t.outputs[0], b.inputs["Base Color"])
            continue
        t.image.colorspace_settings.name = "Non-Color"
        if which in ("rough", "metal"):
            L.new(t.outputs[0], b.inputs["Roughness" if which == "rough" else "Metallic"])
        else:
            n = N.new("ShaderNodeNormalMap")
            L.new(t.outputs[0], n.inputs["Color"])
            L.new(n.outputs[0], b.inputs["Normal"])
    ob.data.materials.clear()
    ob.data.materials.append(m)
    ob.data.polygons.foreach_set("material_index", [0] * len(ob.data.polygons))


def points(ob, name=None):
    """The points of the model, or one of their attributes."""
    me = ob.data
    if name == "owner":
        out = np.empty(len(me.vertices), int)
        me.attributes[name].data.foreach_get("value", out)
        return out
    out = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", out)
    return out.reshape(-1, 3)


def place(ob, at):
    ob.data.vertices.foreach_set("co", at.ravel())
    ob.data.update()


def spread_out(ob, kit):
    """Moves the pieces that come apart away from the rest, unturned, so that the inside of a box is not painted dark. Returns the points at rest."""
    at = points(ob)
    groups = np.array([kit.rig.group(p["bone"] if isinstance(p["bone"], str) else p["bone"][0]) for p in kit.parts])[points(ob, "owner")]
    far = np.ptp(at, axis=0).max() * 3 + 1
    place(ob, at + np.c_[groups * far, groups * 0, groups * 0])
    return at


def corners(ob):
    """(place, texture place and normal of each different corner; which of them each triangle uses; which point each one is)."""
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
    return corner, index[kept], at[first]


def obj_text(ob, key):
    """The game's axes: ModelDoc turns (a, b, c) into (c, a, b), so (y, z, x) is written."""
    corner, index, _ = corners(ob)
    out = [f"# {key}, made by Forge sbox\n"]
    out += [f"v {y:.5f} {z:.5f} {x:.5f}\n" for x, y, z in corner[:, :3]]
    out += [f"vt {u:.5f} {v:.5f}\n" for u, v in corner[:, 3:5]]
    out += [f"vn {y:.3f} {z:.3f} {x:.3f}\n" for x, y, z in corner[:, 5:]]
    out.append(f"usemtl {key}\n")
    out += ["f " + " ".join(f"{i}/{i}/{i}" for i in t) + "\n" for t in index + 1]
    return "".join(out)


def solid_text(kit, key, bone=None):
    """The collision, or the part of it that one bone carries."""
    if not kit.hulls:
        box = [p["solid"].box() for p in kit.parts]
        lo, hi = [min(b[0][i] for b in box) for i in range(3)], [max(b[1][i] for b in box) for i in range(3)]
        kit.hull(kit.box(*(b - a for a, b in zip(lo, hi)), at=((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2])))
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


HAIR_LAYERS = 8
HAIR_MESH = '''					{
						_class = "RenderMeshFile"
						name = "fur"
						filename = "$at_fur.dmx"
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
								from = "$key_fur.vmat"
								to = "$at_fur.vmat"
							},
'''


def hair_tiling(ob, wide=.004):
    """How many times the picture of hairs goes across the texture for a hair to be `wide` metres."""
    corner, index, _ = corners(ob)
    a, b, c = (corner[index[:, i]] for i in range(3))
    real = np.linalg.norm(np.cross(b[:, :3] - a[:, :3], c[:, :3] - a[:, :3]), axis=1).sum()
    e, f = b[:, 3:5] - a[:, 3:5], c[:, 3:5] - a[:, 3:5]
    across = (real / np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]).sum()) ** .5       # metres that the whole texture covers
    return max(1, min(64, across / (fur.HAIRS * wide)))


def hairy(ob, kit, key, out, corner, index, which, links):
    """Writes the hair of a model: its copies of the skin, seen from near only, and its picture."""
    owner = points(ob, "owner")[which]
    made, base = [], 0
    for i, p in enumerate(kit.parts):
        mine = index[(owner[index] == i).all(1)]
        if not p["hair"] or not len(mine):
            continue
        long = np.array([p["hair"](*q) for q in corner[:, :3].tolist()]) if callable(p["hair"]) else np.full(len(corner), p["hair"])
        mine = mine[(long[mine] > .002).any(1)]
        co, uv, no, red, tris, was = fur.shells(corner[:, :3], corner[:, 3:5], corner[:, 5:], mine, long, HAIR_LAYERS, p["lie"])
        made.append((co, uv, no, red, tris + base, was))
        base += len(co)
    co, uv, no, red, tris, was = (np.concatenate(x) for x in zip(*made))
    dmx.mesh(out / f"{key}_fur.dmx", f"{key}_fur", kit.rig.bones(), co * INCH, no, uv, tris, (links[0][which][was], links[1][which][was]), f"{key}_fur",
             np.c_[red, red, red, np.ones(len(red))])
    (out / f"{key}_furnoise.png").write_bytes(fur.png(fur.noise()))


def moving(ob, kit, key, assets, folder, links, wears=None):
    """What a model with bones has more: its mesh with them, its clips, its graph, and a prefab that plays them."""
    rig, out, at = kit.rig, assets / folder, f"{folder}/{key}"
    corner, index, which = corners(ob)
    dmx.mesh(out / f"{key}.dmx", key, rig.bones(), corner[:, :3] * INCH, corner[:, 5:], corner[:, 3:5], index, (links[0][which], links[1][which]), key)
    if any(p["hair"] for p in kit.parts):
        hairy(ob, kit, key, out, corner, index, which, links)
    skel = person.SKEL if kit.wearer else f"{at}.skel"
    files = {} if kit.wearer else {f"{key}.skel": graph.skeleton(f"{at}.dmx")}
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
        files[f"{key}.prefab"] = graph.prefab(key, f"{at}.vmdl", f"{at}.ag")
    return files


def write(ob, kit, key, assets, folder, surface, material, links=None, wears=None):
    """Writes the text files; the maps are already there. folder: from Assets; material: the .vmat template; links: the bones of each point."""
    said = dict(key=key, folder=folder, surface=surface)
    solid = solid_text(kit, key)                         # first: it makes the box of a recipe without hull
    if links:
        held = list(dict.fromkeys(kit.hull_bones))
        hair = any(p["hair"] for p in kit.parts)
        at = f"{folder}/{key}"
        said_more = dict(fur_mesh=HAIR_MESH.replace("$at", at) if hair else "", fur_material=HAIR_PAINT.replace("$key", key).replace("$at", at) if hair else "",
                         fur_shown=', "fur"' if hair else "")
        files = {f"{key}.vmdl": blocks("rigged.vmdl", **said, **said_more, each=[dict(bone=b) for b in held]), **moving(ob, kit, key, assets, folder, links, wears),
                 **{f"{key}_col_{b}.obj": solid_text(kit, key, b) for b in held}}
        if hair:                                         # a hair 4 mm wide, whatever the size of the texture
            files[f"{key}_fur.vmat"] = Template((TEMPLATES / "fur.vmat").read_text(encoding="utf-8")).substitute(said, tiling=f"{hair_tiling(ob):.2f}")
    else:
        files = {f"{key}.vmdl": blocks("model.vmdl", **said)}
    files.update({f"{key}.obj": obj_text(ob, key), f"{key}_col.obj": solid, f"{key}.vmat": Template(Path(material).read_text(encoding="utf-8")).substitute(said)})
    for name, text in files.items():
        (assets / folder / name).write_text(text, encoding="utf-8", newline="\n")
