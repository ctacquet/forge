"""A skin painted by pictures of the real thing: each view is laid on the model from where it was seen, and they melt into each other. Runs in Blender.

The pictures are flat views of one animal at a known scale (ANIMAUX.md): the model is sculpted on them first, so they fall in place."""
import hashlib

import bpy
import numpy as np

# view: (what goes right in the picture, what goes up, where it is seen from)
WAYS = {"left": ((-1, 0, 0), (0, 0, 1), (0, 1, 0)), "right": ((1, 0, 0), (0, 0, 1), (0, -1, 0)), "front": ((0, 1, 0), (0, 0, 1), (1, 0, 0)),
        "back": ((0, -1, 0), (0, 0, 1), (-1, 0, 0)), "top": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "bottom": ((1, 0, 0), (0, -1, 0), (0, 0, -1))}


class View:
    """at: the pixel that shows `place`, a point of the model; scale: pixels per metre; where(x, y, z): how much it is trusted there, 0 to 1;
    both: seen from the other side too, as its mirror (a left view alone paints both flanks); clear: (x0, y0, x1, y1) boxes of the picture that are not skin;
    shade, rich: a photo holds its own light, and looks pale and grey once lit again: darker, and more colour."""

    def __init__(self, file, way, at, place, scale, where=None, both=True, clear=(), power=3.0, shade=.8, rich=1.2):
        if way not in WAYS:
            raise ValueError(f"view {way}: {', '.join(WAYS)}")
        self.file, self.way, self.at, self.place, self.scale, self.where, self.power = str(file), way, at, np.array(place, float), scale, where, power
        self.shade, self.rich = shade, rich
        self.both, self.clear, self.picture = both and way in ("left", "right"), clear, None

    def load(self):
        """The picture in light (h, w, 3), its background filled with the nearest colours: a small misfit never leaves a grey edge."""
        if self.picture is None:
            im = bpy.data.images.load(self.file, check_existing=True)
            w, h = im.size
            a = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a)
            a = a.reshape(h, w, 4)[::-1, :, :3]
            ground = np.median(np.concatenate([a[0], a[:, 0], a[:, -1]]), 0)
            skin = np.abs(a - ground).max(2) > .10
            skin &= ~((np.ptp(a, axis=2) < .035) & (np.abs(a - ground).max(2) < .22))        # the soft shadow on the ground
            skin = ~outside(~skin)
            for x0, y0, x1, y1 in self.clear:
                skin[y0:y1, x0:x1] = False
            for _ in range(4):                                       # past the fringe of loose hairs
                skin[1:-1, 1:-1] = skin[1:-1, 1:-1] & skin[:-2, 1:-1] & skin[2:, 1:-1] & skin[1:-1, :-2] & skin[1:-1, 2:]
            a = filled(np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4), skin)
            grey = (a @ np.array([.2126, .7152, .0722], np.float32))[..., None]
            self.picture = np.clip((grey + (a - grey) * self.rich) * self.shade, 0, 1).astype(np.float32)
        return self.picture

    def pixels(self, points):
        right, up, _ = (np.array(v, float) for v in WAYS[self.way])
        d = points - self.place
        return np.stack([self.at[0] + d @ right * self.scale, self.at[1] - d @ up * self.scale], 1)

    def weight(self, points, normals):
        face = normals @ np.array(WAYS[self.way][2], float)
        w = np.maximum(np.abs(face) if self.both else face, 0) ** self.power
        if self.where:
            w = w * np.array([self.where(*p) for p in points.tolist()])
        return w


def outside(like, step=8):
    """Of the pixels like the background, those joined to the edge of the picture: a grey cheek is not a hole."""
    h, w = like.shape
    small = np.pad(like, ((0, -h % step), (0, -w % step)), mode="edge").reshape(-(-h // step), step, -(-w // step), step).mean((1, 3)) > .5
    sea = np.zeros(np.add(small.shape, 2), bool)
    small = np.pad(small, 1, constant_values=True)
    sea[0] = sea[-1] = sea[:, 0] = sea[:, -1] = True
    while True:
        more = sea.copy()
        more[1:] |= sea[:-1]
        more[:-1] |= sea[1:]
        more[:, 1:] |= sea[:, :-1]
        more[:, :-1] |= sea[:, 1:]
        more &= small
        if (more == sea).all():
            break
        sea = more
    near = sea.copy()                                   # one square further, for the fine edge
    for a in (0, 1):
        for d in (-1, 1):
            near |= np.roll(near, d, a)
    return like & near[1:-1, 1:-1].repeat(step, 0).repeat(step, 1)[:h, :w]


def filled(a, known):
    """Unknown pixels take the colour of what is near: averaged over ever larger squares until something is known."""
    levels = [(np.where(known[..., None], a, 0).astype(np.float32), known.astype(np.float32))]
    while min(levels[-1][1].shape) > 1:
        c, w = levels[-1]
        h, k = (n + n % 2 for n in w.shape)
        c, w = np.pad(c, ((0, h - w.shape[0]), (0, k - w.shape[1]), (0, 0))), np.pad(w, ((0, h - w.shape[0]), (0, k - w.shape[1])))
        s = lambda v: v.reshape(h // 2, 2, k // 2, 2, *v.shape[2:]).sum((1, 3))
        levels.append((s(c), s(w)))
    c, w = levels[-1]
    out = c / np.maximum(w, 1e-6)[..., None]
    for c, w in levels[-2::-1]:
        big = np.pad(out.repeat(2, 0).repeat(2, 1), ((1, 1), (1, 1), (0, 0)), mode="edge")       # softly, not in squares
        big = (big[:-2] + 2 * big[1:-1] + big[2:]) / 4
        big = ((big[:, :-2] + 2 * big[:, 1:-1] + big[:, 2:]) / 4)[:w.shape[0], :w.shape[1]]
        out = np.where(w[..., None] > 0, c / np.maximum(w, 1e-6)[..., None], big)
    return out


def shares(views, points, normals):
    """How much each view gives to each point; the first one takes what none sees."""
    w = np.stack([v.weight(points, normals) for v in views], 1)
    w[:, 0] += .02
    return w / w.sum(1, keepdims=True)


def colours(views, points, normals):
    """The colour, in light, of some points of the skin."""
    out = np.zeros((len(points), 3))
    for v, w in zip(views, shares(views, points, normals).T):
        a, q = v.load(), v.pixels(points)
        x, y = (np.clip(q[:, i].astype(int), 0, a.shape[1 - i] - 1) for i in (0, 1))
        out += a[y, x] * w[:, None]
    return out


def lay(me, views):
    """Gives a mesh what the material needs: for each view, the place in its picture (view0...) and its share (share0...)."""
    n = len(me.vertices)
    p, no = np.empty(n * 3), np.empty(n * 3)
    me.vertices.foreach_get("co", p)
    me.vertex_normals.foreach_get("vector", no)
    p, no = p.reshape(-1, 3), no.reshape(-1, 3)
    w = shares(views, p, no)
    for k, v in enumerate(views):
        h, wide = v.load().shape[:2]
        q = v.pixels(p)
        uv = np.c_[q[:, 0] / wide, 1 - q[:, 1] / h, np.zeros(n)]
        me.attributes.new(f"view{k}", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", uv.ravel())
        me.attributes.new(f"share{k}", "FLOAT", "POINT").data.foreach_set("value", w[:, k])


def image(view):
    """Its picture for Blender, once filled."""
    name = f"filled {view.file} {view.clear} {view.shade} {view.rich}"      # all that changes its pixels
    name = "filled " + hashlib.md5(name.encode()).hexdigest()       # Blender cuts long names: a long path would never be found again
    if name not in bpy.data.images:
        a = view.load()
        im = bpy.data.images.new(name, a.shape[1], a.shape[0], float_buffer=True)
        im.colorspace_settings.name = "Linear Rec.709"
        im.pixels.foreach_set(np.concatenate([a, np.ones((*a.shape[:2], 1), np.float32)], 2)[::-1].astype(np.float32).ravel())
        return im
    return bpy.data.images[name]


def tone(tree, views):
    """The colour of the skin, as a socket."""
    total = None
    for k, v in enumerate(views):
        where = tree.nodes.new("ShaderNodeAttribute")
        where.attribute_name = f"view{k}"
        share = tree.nodes.new("ShaderNodeAttribute")
        share.attribute_name = f"share{k}"
        t = tree.nodes.new("ShaderNodeTexImage")
        t.image, t.extension, t.interpolation = image(v), "EXTEND", "Cubic"
        tree.links.new(where.outputs["Vector"], t.inputs[0])
        s = tree.nodes.new("ShaderNodeVectorMath")
        s.operation = "SCALE"
        tree.links.new(t.outputs[0], s.inputs[0])
        tree.links.new(share.outputs["Fac"], s.inputs["Scale"])
        if total is None:
            total = s.outputs[0]
        else:
            a = tree.nodes.new("ShaderNodeVectorMath")
            tree.links.new(total, a.inputs[0])
            tree.links.new(s.outputs[0], a.inputs[1])
            total = a.outputs[0]
    return total
