"""A picture (png or jpg) that a part wears, laid by its own texture places or repeated every few centimetres, and the holes that its transparency cuts.
Runs in Blender. `part(..., photo="brick.jpg", tile=.6)` asks for it; looks.py wears, dirties and rusts it like any other colour."""
import bpy
import numpy as np

EDGE = .4                       # less solid than this, there is a hole: as the game cuts it (templates/cut.vmat)
FINE = .45                      # with less than this share of the picture filled, wire or net: far away the game would close its holes, so it draws it half seen instead
SURFACES = {"stone": 1.2, "leather": .3, "brushed": .25, "wood": .9}         # those that come with Forge, in surfaces/, and the metres across one copy; the colour of the part is their mean
EVEN = .34                      # the mean of each of them, in linear light
OWN = "own"                     # the texture places that a recipe gives: plane, sheet, mesh


def values(image):
    """The numbers of a picture, (rows, columns, 4), its first row at the bottom."""
    out = np.empty(len(image.pixels), np.float32)
    image.pixels.foreach_get(out)
    return out.reshape(image.size[1], image.size[0], -1)


def pierced(image):
    """Is something of this picture see-through?"""
    return image.channels == 4 and bool((values(image)[..., 3] < EDGE).any())


def load(path, tile):
    """What a part keeps of its picture. tile: metres from one copy to the next, laid from each side; None: by the places of the recipe."""
    image = bpy.data.images.load(str(path), check_existing=True)
    if not image.size[0]:
        raise ValueError(f"{path.name} is not a picture that can be read")
    image.alpha_mode = "CHANNEL_PACKED"                      # colours stay whole under the holes
    a = values(image)
    solid = a[..., 3] >= EDGE if image.channels == 4 else np.ones(a.shape[:2], bool)
    mean = a[solid][:, :3].mean(0) if solid.any() else np.full(3, .5)
    return dict(image=image, tile=tile, holes=not solid.all(), share=float(solid.mean()), mean="".join(f"{round(255 * float(v)):02x}" for v in np.resize(mean, 3)))


def tone(tree, photo, place, shift=0.0):
    """(its colour, how solid it is), as sockets. place: the points at rest, for a picture that repeats; shift: the same, moved by a part of a copy."""
    N, L = tree.nodes, tree.links
    t = N.new("ShaderNodeTexImage")
    t.image, t.extension = photo["image"], "REPEAT"
    if photo["tile"]:
        wide, high = photo["image"].size
        size = N.new("ShaderNodeVectorMath")
        size.operation = "DIVIDE"
        size.inputs[1].default_value = (photo["tile"],) * 3
        L.new(place, size.inputs[0])
        t.projection, t.projection_blend = "BOX", .15
        L.new(size.outputs[0], t.inputs[0])
        if wide != high:                                     # as wide as asked, as high as it is: each side is stretched along its own height
            t.projection, across = "FLAT", N.new("ShaderNodeSeparateXYZ")
            L.new(size.outputs[0], across.inputs[0])
            out = N.new("ShaderNodeNewGeometry").outputs["True Normal"]
            side = N.new("ShaderNodeSeparateXYZ")
            L.new(out, side.inputs[0])

            def maths(op, *v):
                n = N.new("ShaderNodeMath")
                n.operation = op
                for s, x in zip(n.inputs, v):
                    if hasattr(x, "node"):
                        L.new(x, s)
                    else:
                        s.default_value = x
                return n.outputs[0]
            x, y, z = (maths("ABSOLUTE", side.outputs[i]) for i in range(3))
            level = maths("MULTIPLY", maths("GREATER_THAN", z, x), maths("GREATER_THAN", z, y))            # floor or roof
            ahead = maths("MULTIPLY", maths("GREATER_THAN", x, y), maths("SUBTRACT", 1.0, level))          # looks along x
            pick = lambda k, a, b: maths("ADD", maths("MULTIPLY", k, a), maths("MULTIPLY", maths("SUBTRACT", 1.0, k), b))
            u, v = pick(ahead, across.outputs[1], across.outputs[0]), pick(level, across.outputs[1], across.outputs[2])
            both = N.new("ShaderNodeCombineXYZ")
            L.new(u, both.inputs[0])
            L.new(maths("MULTIPLY", v, wide / high), both.inputs[1])
            L.new(both.outputs[0], t.inputs[0])
    else:
        where = N.new("ShaderNodeUVMap")
        where.uv_map = OWN
        L.new(where.outputs[0], t.inputs[0])
    if shift:
        moved = N.new("ShaderNodeVectorMath")
        L.new(t.inputs[0].links[0].from_socket, moved.inputs[0])
        moved.inputs[1].default_value = (shift, shift * 1.37, shift * .71)
        L.new(moved.outputs[0], t.inputs[0])
    return t.outputs[0], t.outputs[1]


def along(me, board, metres, random):
    """Lays a picture of wood on each board by itself, the grain (upright in the picture) along its long side; round a log, the picture is rolled.
    The ends get no picture but their place round the heart of the tree, where looks.py draws the rings. board: which one each point belongs to."""
    v = np.array([p.co for p in me.vertices])
    at, way = np.empty_like(v), np.empty((board.max() + 1, 3, 3))
    own = np.array([board[f.vertices[0]] for f in me.polygons])
    normal, area = np.array([f.normal for f in me.polygons]), np.array([f.area for f in me.polygons])
    local, off, heart, log = np.empty_like(v), np.empty_like(v[:len(way)]), np.empty((len(way), 2)), {}
    for n in range(len(way)):
        c = v[board == n] - v[board == n].mean(0)
        way[n] = np.linalg.svd(c, full_matrices=False)[2]
        local[board == n], off[n] = c @ way[n].T, [random.random() for _ in range(3)]
        at[board == n] = local[board == n] / metres + off[n]
        out = normal[own == n] @ way[n].T
        flank = abs(out[:, 0]) < .7
        faces = np.bincount((np.degrees(np.arctan2(out[flank, 2], out[flank, 1])) // 15 % 24).astype(int), area[own == n][flank], 24)
        r = np.hypot(*local[board == n][:, 1:].T).max()
        if np.sort(faces)[-4:].sum() < .6 * faces.sum():     # no four sides hold most of it: a log
            turns = 2 * np.pi * r / metres
            log[n], heart[n] = turns if turns < .5 else max(1, round(turns)), [random.uniform(-.12, .12) * r for _ in range(2)]
        else:                                                # sawn or split: the heart is beside it
            a = random.uniform(0, 2 * np.pi)
            heart[n] = np.array((np.cos(a), np.sin(a))) * r * random.uniform(.6, 1.3)
    rings = np.zeros((len(me.loops), 3), np.float32)
    uv = np.empty((len(me.loops), 2), np.float32)
    for f in me.polygons:
        out, loops = abs(way[board[f.vertices[0]]] @ np.array(f.normal)), list(f.loop_indices)
        across, up = (1, 2) if out[0] > max(out[1:]) else (2, 0) if out[1] > out[2] else (1, 0)          # the end of the board, or one of its sides
        n, on = board[f.vertices[0]], list(f.vertices)
        uv[loops] = at[on][:, [across, up]]
        if across == 1 and up == 2:
            rings[loops] = np.c_[local[on][:, 1:] - heart[n], np.ones(len(on))]
        elif n in log:
            mid = local[on][:, 1:].mean(0)
            a = np.arctan2(local[on][:, 2], local[on][:, 1])
            if log[n] < .5:                                  # a thin one: half the way round, and back
                a = abs(a)
            else:
                mid = np.arctan2(mid[1], mid[0])
                a = mid + (a - mid + np.pi) % (2 * np.pi) - np.pi
            uv[loops, 0] = a / (2 * np.pi) * log[n] + off[n][1]
            uv[loops, 1] = at[on][:, 0]
    me.uv_layers.new(name=OWN).data.foreach_set("uv", uv.ravel())
    me.attributes.new("heart", "FLOAT_VECTOR", "CORNER").data.foreach_set("vector", rings.ravel())


def twice(me, apart=.0005):
    """A surface that shows its two faces: the game never draws the back of one. The second is a copy turned over, a hair away."""
    n, faces = len(me.vertices), len(me.polygons)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    old = list(bm.verts)
    half = {v: v.normal * apart / 2 for v in old}
    made = bmesh.ops.duplicate(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:])
    back = made["vert_map"]
    bmesh.ops.reverse_faces(bm, faces=[g for g in made["geom"] if isinstance(g, bmesh.types.BMFace)])
    for v in old:
        back[v].co -= half[v]
        v.co += half[v]
    bm.to_mesh(me)
    bm.free()
    assert len(me.vertices) == 2 * n and len(me.polygons) == 2 * faces
    return me
