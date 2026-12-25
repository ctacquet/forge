"""Markings of a recipe: stencilled words, a number, a logo, painted into the texture before the wear, so that they chip and rust with the paint.
No triangle is added. Runs in Blender."""
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

TALL = 160           # pixels of a line of letters, before it is baked
GAP, SPACE, LINE = .17, .38, 1.45       # between letters, a blank, from line to line, all in heights of a capital
# a stencil cannot hold the middle of these letters without a bridge: where it goes, across the letter (beside the stem when there is one)
BRIDGED = {**dict.fromkeys("0469AOQ8adegoq", .5), **dict.fromkeys("BDPR", .35), **dict.fromkeys("bp", .45)}
# facing: (what points right on the marking, what points up, the way it looks)
FACES = {"front": ((0, 1, 0), (0, 0, 1)), "back": ((0, -1, 0), (0, 0, 1)), "right": ((1, 0, 0), (0, 0, 1)), "left": ((-1, 0, 0), (0, 0, 1)), "top": ((1, 0, 0), (0, 1, 0))}


def glyph(ch, font, bold):
    """The flat triangles of a letter, in the font's own units."""
    c = bpy.data.curves.new("letter", "FONT")
    if font:
        c.font = font
    c.body, c.size, c.offset = ch, 1, bold
    ob = bpy.data.objects.new("letter", c)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    v = np.array([tuple(p.co)[:2] for p in me.vertices]).reshape(-1, 2)
    t = np.array([tuple(f.vertices) for f in me.loop_triangles], int).reshape(-1, 3)
    bpy.data.objects.remove(ob)
    return v[t]


def fill(mask, tris):
    """Draws triangles, in pixels, x right and y up."""
    h, w = mask.shape
    for a, b, c in tris:
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int) + 1, (w, h))
        area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if (hi <= lo).any() or abs(area) < 1e-9:
            continue
        x, y = np.meshgrid(np.arange(lo[0], hi[0]) + .5, np.arange(lo[1], hi[1]) + .5)
        inside = np.ones(x.shape, bool)
        for p, q in ((a, b), (b, c), (c, a)):
            inside &= ((q[0] - p[0]) * (y - p[1]) - (q[1] - p[1]) * (x - p[0])) * area >= -1e-9
        mask[lo[1]:hi[1], lo[0]:hi[0]] |= inside


def letters(text, stencil, font=None, bold=.02):
    """(mask, from the bottom up; its width and its height, a capital being 1)."""
    cap = np.ptp(glyph("H", font, bold)[..., 1])
    foot = glyph("H", font, bold)[..., 1].min()
    lines = []
    for line in text.split("\n"):
        x, row = 0.0, []
        for ch in line:
            if ch == " ":
                x += SPACE
                continue
            t = glyph(ch, font, bold)
            if not len(t):
                raise ValueError(f"the font has no {ch!r}")
            t = (t - (t[..., 0].min(), foot)) / cap
            wide = t[..., 0].max()
            row.append((ch, x, wide, t))
            x += wide + GAP
        lines.append((row, max(0, x - GAP)))
    width, low = max(w for _, w in lines), .3              # room for the tail of a g or a comma
    height = 1.15 + low + LINE * (len(lines) - 1)
    pad = .2                                              # room for the mist of the spray
    mask = np.zeros((round((height + pad) * TALL), max(1, round((width + 2 * pad) * TALL))), bool)
    for k, (row, long) in enumerate(lines):
        y0 = low + LINE * (len(lines) - 1 - k)
        for ch, x, wide, t in row:
            left = pad + (width - long) / 2 + x
            fill(mask, (t + (left, y0)) * TALL)
            if stencil and ch in BRIDGED:
                mid = (left + wide * BRIDGED[ch]) * TALL
                start = .42 if ch == "A" else -low         # the bar of an A stays whole
                band = slice(max(0, round((y0 + start) * TALL)), round((y0 + 1.15) * TALL))
                mask[band, round(mid - .05 * TALL):round(mid + .05 * TALL)] = False
    return mask, width + 2 * pad, height + pad, (low + (1 + LINE * (len(lines) - 1)) / 2) / (height + pad)


def soft(mask, r):
    """A blur of about r pixels: three passes of a box are close to a bell."""
    for _ in range(3):
        for axis in (0, 1):
            pad = [(r + 1, r) if a == axis else (0, 0) for a in (0, 1)]
            c = np.cumsum(np.pad(mask, pad), axis=axis)
            mask = (np.take(c, range(2 * r + 1, c.shape[axis]), axis) - np.take(c, range(c.shape[axis] - 2 * r - 1), axis)) / (2 * r + 1)
    return mask


def picture(mask):
    """A mask as an image of Blender, as a spray can leaves it: a soft edge and a faint mist around. White, see-through elsewhere."""
    h, w = mask.shape
    solid = mask.astype(np.float32)
    mask = np.maximum(soft(solid, 1), .16 * soft(solid, TALL // 16))
    im = bpy.data.images.new("mark", w, h, alpha=True)
    im.colorspace_settings.name = "sRGB"
    px = np.ones((h, w, 4), np.float32)
    px[..., 3] = mask
    im.pixels.foreach_set(px.ravel())
    im.update()
    im.pack()
    return im


def make(text, image, at, facing, height, width, colour, wear, on, rot, stencil, font, depth, folder):
    """One marking, ready for looks.py. Raises ValueError with what is wrong, in words."""
    if facing not in FACES:
        raise ValueError(f"facing {facing}: {', '.join(FACES)}")
    if bool(text) == bool(image):
        raise ValueError("give either words or image=")
    if not height and not width:
        raise ValueError("give its height or its width, in metres")
    middle = .5
    if text:
        f = bpy.data.fonts.load(str(found(font, folder))) if font else None
        mask, w, h, middle = letters(text, stencil, f)
        name, im = text.replace("\n", " / "), picture(mask)
        scale = height or width / w                         # height: that of a capital
        size, tall = (w * scale, h * scale), scale
    else:
        im = bpy.data.images.load(str(found(image, folder)))
        name, ratio = Path(image).name, im.size[0] / im.size[1]
        size = (width, height or width / ratio) if width else (height * ratio, height)
        tall = size[1]
    right, up = (Vector(v) for v in FACES[facing])
    out = right.cross(up)
    if rot:
        turn = Matrix.Rotation(math.radians(rot), 3, out)
        right, up = turn @ right, turn @ up
    return dict(name=name, image=im, colour=colour or ("beb696" if text else None), at=Vector(at) + up * (.5 - middle) * size[1], right=right, up=up, out=out,
                size=size, tall=tall, wear=wear, depth=depth, on=on, words=bool(text))


def found(name, folder):
    path = Path(folder) / name
    if not path.exists():
        raise ValueError(f"no file {path}")
    return path


def landing(ob, m, names, n=24):
    """Of what is painted: the share that meets the model, facing it, and the share of that which another piece hides from in front.
    names: those of the parts, in the order of the faces' "part" attribute."""
    w, h = m["image"].size
    px = np.empty(w * h * 4, np.float32)
    m["image"].pixels.foreach_get(px)
    alpha = px.reshape(h, w, 4)[..., 3]
    part = ob.data.attributes["part"].data
    seen = hit = hidden = 0
    for i in range(n):
        for j in range(n):
            u, v = (i + .5) / n, (j + .5) / n
            if alpha[int(v * h), int(u * w)] < .5:
                continue
            seen += 1
            p = m["at"] + m["right"] * (u - .5) * m["size"][0] + m["up"] * (v - .5) * m["size"][1]
            ok, _, normal, face = ob.ray_cast(p + m["out"] * m["depth"], -m["out"], distance=2 * m["depth"])
            if ok and normal.dot(m["out"]) > .5 and (not m["on"] or names[part[face].value] in m["on"]):
                hit += 1
                hidden += ob.ray_cast(p + m["out"] * m["depth"], m["out"])[0]
    return hit / max(1, seen), hidden / max(1, hit)
