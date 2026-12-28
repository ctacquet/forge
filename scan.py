"""A finished model from elsewhere (Tripo or another generator, a scan, a download): brought to the size and the triangles of a prop, its own
textures and its fine relief painted again on the light shape. Runs in Blender. `Kit.scan` calls it; the look "scan" wears it."""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import looks
import slivers
import unfold
from blend import tree

SOCKETS = {"color": "Base Color", "rough": "Roughness", "metal": "Metallic"}


def one(objects):
    """All the meshes in a single one, in place, with their materials and the way their points shine."""
    made = []
    for o in objects:
        me = o.data.copy()
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            me.flip_normals()
        if me.uv_layers:                       # one name for all, or each keeps its own layer and the others read zeros in it
            me.uv_layers.active.name = "source"
        made.append(bpy.data.objects.new("source", me))
        bpy.context.scene.collection.objects.link(made[-1])
    bpy.ops.object.select_all(action="DESELECT")
    for o in made:
        o.select_set(True)
    bpy.context.view_layer.objects.active = made[0]
    if len(made) > 1:
        bpy.ops.object.join()
    me = made[0].data
    bpy.data.objects.remove(made[0])
    return me


def placed(me, size, turn, at):
    """Turned, brought to its size (a number: its longest side; three: exactly those), its foot on `at`."""
    me.transform(Matrix.Rotation(math.radians(turn), 4, "Z"))
    lo, hi = bounds(me)
    was = hi - lo
    k = [s / max(w, 1e-9) for s, w in zip(size, was)] if isinstance(size, (tuple, list)) else [size / max(was)] * 3
    foot = Vector(((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]))
    me.transform(Matrix.Translation(at) @ Matrix.Diagonal((*k, 1)) @ Matrix.Translation(-foot))


def bounds(me):
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    return v.min(0), v.max(0)


def welded(me, crumb=.02):
    """The bare shape: points doubled along the seams of its texture joined again, and crumbs smaller than `crumb` of the whole dropped."""
    lo, hi = bounds(me)
    long = float(max(hi - lo))
    bm = bmesh.new()
    bm.from_mesh(me)
    for layer in list(bm.loops.layers.uv):
        bm.loops.layers.uv.remove(layer)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=long * 1e-5)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=long * 1e-6)
    left, crumbs = set(bm.verts), []
    while left:
        shell, todo = [], [left.pop()]
        while todo:
            v = todo.pop()
            shell.append(v)
            for e in v.link_edges:
                o = e.other_vert(v)
                if o in left:
                    left.discard(o)
                    todo.append(o)
        if max(max(v.co[i] for v in shell) - min(v.co[i] for v in shell) for i in range(3)) < crumb * long:
            crumbs += shell
    if len(crumbs) < len(bm.verts):
        bmesh.ops.delete(bm, geom=crumbs, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    return bm


def calmed(me, fine):
    """The same shape without what is finer than `fine`: tufts and scales melt into one closed skin, which the relief of the source is painted on."""
    ob = bpy.data.objects.new("calm", me)
    bpy.context.scene.collection.objects.link(ob)
    skin = ob.modifiers.new("skin", "REMESH")
    skin.mode, skin.voxel_size = "VOXEL", fine
    soft = ob.modifiers.new("soft", "SMOOTH")
    soft.factor, soft.iterations = .5, 4
    made = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(ob)
    return made


def astray(solid):
    """Whether the light shape left its source behind: it was moved or bent after `scan`, and its textures would land beside it."""
    t = tree(solid.source)
    lo, hi = bounds(solid.source)
    v = solid.me.vertices
    points = [v[i] for i in range(0, len(v), max(1, len(v) // 300))]
    return bool(np.median([t.find_nearest(v.co)[3] for v in points]) > .02 * max(hi - lo))


def emit(m, which):
    """Makes a source material shine with one of its values, so that it can be baked as it is."""
    t = m.node_tree
    shader = next((n for n in t.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in t.nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None) or t.nodes.new("ShaderNodeOutputMaterial")
    if shader is None:                         # unlit: what it shines is its colour, never its roughness or its metal
        mix = t.nodes.get("forge_mix")
        if mix is None:                        # its own shader stays behind the mix, for the colour and the relief
            mix = t.nodes.new("ShaderNodeMixShader")
            mix.name = "forge_mix"
            if out.inputs[0].links:
                t.links.new(out.inputs[0].links[0].from_socket, mix.inputs[1])
            t.links.new(t.nodes.new("ShaderNodeEmission").outputs[0], mix.inputs[2])
            t.links.new(mix.outputs[0], out.inputs[0])
        flat = 0 if which == "metal" else .8
        mix.inputs[2].links[0].from_node.inputs[0].default_value = (flat, flat, flat, 1)
        mix.inputs[0].default_value = 1 if which in ("rough", "metal") else 0
        return
    if which == "normal":
        t.links.new(shader.outputs[0], out.inputs[0])
        return
    e = t.nodes.get("forge_emit") or t.nodes.new("ShaderNodeEmission")
    e.name = "forge_emit"
    for link in list(e.inputs[0].links):
        t.links.remove(link)
    s = shader.inputs[SOCKETS[which]]
    if s.links:
        t.links.new(s.links[0].from_socket, e.inputs[0])
    else:
        v = s.default_value
        e.inputs[0].default_value = (v, v, v, 1) if isinstance(v, float) else tuple(v)
    t.links.new(e.outputs[0], out.inputs[0])


def repaint(ob, solid, pixels, maps):
    """The values of the source painted on a layout of the light shape, "scan": map -> picture. The relief is kept in the axes of the model."""
    me = ob.data
    layer = me.uv_layers.new(name="scan")
    me.uv_layers.active = layer
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=4 / pixels)
    bpy.ops.object.mode_set(mode="OBJECT")
    if unfold.apart(me):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(margin=4 / pixels, rotate=True, rotate_method="CARDINAL")
        bpy.ops.object.mode_set(mode="OBJECT")
    thin = unfold.thin(me, pixels)
    source = bpy.data.objects.new("source", solid.source)
    bpy.context.scene.collection.objects.link(source)
    source.select_set(True)
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.use_denoising = "CYCLES", "CPU", False
    lo, hi = bounds(solid.source)
    long = float(max(hi - lo))
    grey = bpy.data.materials.new("grey")
    grey.use_nodes = True
    for i, m in enumerate(solid.source.materials):
        if m is None:
            solid.source.materials[i] = grey
        else:
            m.use_nodes = True
    if not solid.source.materials:
        solid.source.materials.append(grey)
    target = bpy.data.materials.new("target")
    target.use_nodes = True
    me.materials.clear()
    me.materials.append(target)
    got = {}
    for which in maps:
        im = bpy.data.images.new(f"scan_{which}", pixels, pixels, alpha=False, float_buffer=which == "normal")
        im.colorspace_settings.name = "sRGB" if which == "color" else "Non-Color"
        n = target.node_tree.nodes.new("ShaderNodeTexImage")
        n.image = im
        target.node_tree.nodes.active = n
        for m in {m.name: m for m in solid.source.materials}.values():
            emit(m, which)
        sc.cycles.samples = 4
        how = dict(normal_space="OBJECT") if which == "normal" else {}
        for reach in (.02 * long, .006 * long):              # from far, so that nothing stays black; then from near, or a fold takes the colour of the one beside it
            bpy.ops.object.bake(type="NORMAL" if which == "normal" else "EMIT", use_selected_to_active=True, cage_extrusion=reach,
                                max_ray_distance=reach * 2, margin=max(4, pixels // 128), use_clear=reach > .01 * long, **how)
        slivers.fill(im, thin)
        got[which] = im
    bpy.data.objects.remove(source)
    me.uv_layers.active = me.uv_layers["UVMap"]
    return got


def material(name, pictures, reach=.1, marks=()):
    """What pack.bake expects of a material (see looks.material), from the pictures of `repaint`."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    N, L = t.nodes, t.links
    where = N.new("ShaderNodeUVMap")
    where.uv_map = "scan"

    def seen(which):
        n = N.new("ShaderNodeTexImage")
        n.image = pictures[which]
        L.new(where.outputs[0], n.inputs[0])
        return n.outputs[0]
    tone, painted = seen("color"), None
    if marks:
        tone, painted = looks.stamp(t, tone, marks)
    shade = N.new("ShaderNodeAmbientOcclusion")
    shade.samples = 12
    shade.inputs["Distance"].default_value = reach
    values = dict(color=tone, rough=seen("rough"), metal=seen("metal") if "metal" in pictures else None, ao=shade.outputs["AO"], glow=None)
    if painted is not None:                     # paint is neither polished nor metal
        for which, flat in (("rough", .68), ("metal", 0)):
            if values[which] is not None:
                n = N.new("ShaderNodeMix")
                n.data_type = "RGBA"
                L.new(painted, n.inputs[0])
                L.new(values[which], n.inputs[6])
                n.inputs[7].default_value = (flat, flat, flat, 1)
                values[which] = n.outputs[2]
    for which, value in values.items():
        e = N.new("ShaderNodeEmission")
        if value is None:
            e.inputs[0].default_value = (0, 0, 0, 1)
        else:
            L.new(value, e.inputs[0])
        m[which] = e.name
    relief, d = N.new("ShaderNodeNormalMap"), N.new("ShaderNodeBsdfDiffuse")
    relief.space = "OBJECT"
    L.new(seen("normal"), relief.inputs["Color"])
    L.new(relief.outputs[0], d.inputs["Normal"])
    m["normal"] = d.name
    out = N.new("ShaderNodeOutputMaterial")
    L.new(N[m["color"]].outputs[0], out.inputs[0])
    return m


def quick(name, picture, marks=()):
    """For `look`: its colours only."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    where, im = N.new("ShaderNodeUVMap"), N.new("ShaderNodeTexImage")
    where.uv_map, im.image = "scan", picture
    L.new(where.outputs[0], im.inputs[0])
    tone = looks.stamp(m.node_tree, im.outputs[0], marks)[0] if marks else im.outputs[0]
    L.new(tone, N["Principled BSDF"].inputs["Base Color"])
    N["Principled BSDF"].inputs["Roughness"].default_value = .7
    return m


def wear(ob, solid, name, baked, metal, reach, marks):
    """The material of a part in the look "scan"."""
    if baked:
        return material(name, repaint(ob, solid, 2048, ["color", "rough", "normal"] + ["metal"] * bool(metal)), reach, marks)
    return quick(name, repaint(ob, solid, 1024, ["color"])["color"], marks)
