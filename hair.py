"""Hair, as cut-out cards: narrow strips rooted in the skin, wearing a picture of locks. No Blender needed.

A strip follows the skin, a little above it, and its tip leaves it. Its colour is that of the skin where it grows, so that a coat painted from a
picture and the hair over it are one. Both faces are written, with the same normals: s&box turns those of a back face, and it would show black.
"""
import struct
import zlib

import numpy as np

SHAPES, TONES = 4, 4            # locks across the picture, and colours of each
STRIP, LONG = 64, 256           # pixels of one; s&box wants a whole picture that is a power of two both ways


def png(picture):
    """A picture, grey or in colour, as the bytes of a .png file (Blender comes without Pillow)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    h, w = picture.shape[:2]
    kind = {1: 0, 3: 2, 4: 6}[1 if picture.ndim == 2 else picture.shape[2]]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, kind, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(np.c_[np.zeros((h, 1), np.uint8), picture.reshape(h, -1)].tobytes(), 6)) + chunk(b"IEND", b""))


def locks(seed=2):
    """(brightness, cover) of the SHAPES locks, side by side, roots at the top, from 0 to 1: from a thick one to a few loose bristles."""
    r, fine = np.random.default_rng(seed), 3
    h, w = LONG * fine, STRIP * fine
    light, cover = (np.zeros((h, w * SHAPES)) for _ in range(2))
    t = (np.arange(h) + .5) / h
    y = np.arange(h)
    for k, (count, least) in enumerate(((30, .55), (24, .5), (18, .45), (11, .4))):
        tips = r.uniform(.15, .85, 4)
        for _ in range(count):
            root = r.uniform(.08, .92)
            tip = tips[np.abs(tips - root + r.normal(0, .15, 4)).argmin()] + r.normal(0, .05)
            x = np.clip(root + (tip - root) * t ** 1.6 * .8 + r.uniform(-.05, .05) * np.sin(t * r.uniform(2, 6)) * t, .03, .97) * w + k * w
            end, start, thick = r.uniform(least, 1), r.uniform(0, .5), r.uniform(1.5, 2.5) * fine      # no two roots level: a straight edge would show
            half = thick / 2 * np.clip((end - t) / .5, 0, 1) ** .6 * np.clip((t - start) / .12, 0, 1)
            tone = r.choice((.6, .85, 1.0, 1.2, 1.7), p=(.2, .25, .25, .2, .1))
            for d in range(-6, 7):
                c = np.floor(x).astype(int) + d
                on = (np.abs(c + .5 - x) <= half) & (c >= k * w) & (c < (k + 1) * w)
                light[y[on], c[on]] = tone
                cover[y[on], c[on]] = 1
    small = lambda a: a.reshape(LONG, fine, STRIP * SHAPES, fine).mean((1, 3))
    a, b = small(cover), small(light * cover)
    row = b.sum(1) / np.maximum(a.sum(1), 1e-6)
    return np.where(a > .02, b / np.maximum(a, .02), row[:, None]), np.clip(a * 1.5, 0, 1)


def picture(tones, root=.7, tip=1.15):
    """The picture of all the cards, with its cover as a fourth channel. tones: TONES colours, 0 to 1, in light. root, tip: brighter towards the tip."""
    light, cover = locks()
    t = ((np.arange(LONG) + .5) / LONG)[:, None]
    shade = light * (root + (tip - root) * t ** 1.3)
    out = [np.concatenate([np.clip(shade[..., None] * np.asarray(c), 0, 1) ** (1 / 2.2), cover[..., None]], 2) for c in tones]
    return (np.concatenate(out, 1) * 255).round().astype(np.uint8)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def scattered(points, normals, triangles, count, share, r):
    """(places, normals, which triangle) of roots spread evenly on a skin. share(x, y, z): how much of it grows there, 0 to 1."""
    a, b, c = (points[triangles[:, i]] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if share:
        area = area * np.array([share(*q) for q in ((a + b + c) / 3).tolist()])
    if area.sum() <= 0:
        return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0, int)
    # in order along the skin rather than at random: no bald spot
    at = (np.arange(count) + r.uniform(0, 1, count)) / count * area.sum()
    f = np.minimum(np.searchsorted(np.cumsum(area), at), len(area) - 1)
    u, v = r.uniform(0, 1, (2, count))
    over = u + v > 1
    u, v = np.where(over, 1 - u, u), np.where(over, 1 - v, v)
    mix = lambda w: w[triangles[f, 0]] * (1 - u - v)[:, None] + w[triangles[f, 1]] * u[:, None] + w[triangles[f, 2]] * v[:, None]
    return mix(points), unit(mix(normals)), f


def cards(roots, normals, ways, long, wide, lift, tones, nearest, r, steps=3):
    """dict(points, uv, normals, triangles, root) of one card per root. ways: where each lies; long, wide: metres, one each; lift: how much of its length its
    tip leaves the skin by; tones: the colour number of each; nearest(place) -> (place on the skin, its normal)."""
    out, uv, no, tri, root = [], [], [], [], []
    for i, (p, n, way) in enumerate(zip(roots, normals, ways)):
        way = unit(way - n * (way @ n))
        side = unit(np.cross(n, way))
        q, line, up = p - n * .004, [p - n * .004], [n]
        for k in range(1, steps + 1):
            t = k / steps
            q = q + way * long[i] / steps
            on, m = nearest(q)
            q = on + m * (.002 + lift[i] * long[i] * t ** 1.5)
            way = unit(way - m * (way @ m) * .7)
            line.append(q)
            up.append(m)
        base, shape = sum(map(len, out)), int(r.integers(SHAPES))
        u0 = (tones[i] * SHAPES + shape) / (SHAPES * TONES)
        u1 = u0 + 1 / (SHAPES * TONES)
        flip = r.random() < .5
        half = wide[i] / 2
        pts, tex, nor = [], [], []
        for k, (q, m) in enumerate(zip(line, up)):
            t = k / steps
            for s in (-1, 1):
                pts.append(q + side * s * half * (1 - .25 * t))
                tex.append((u0 + (u1 - u0) * (.04 + .92 * ((s > 0) ^ flip)), 1 - (.01 + .98 * t)))
                nor.append(unit(n * .5 + m * .5 + side * s * .3))
        f = [t for k in range(steps) for t in ((2 * k, 2 * k + 1, 2 * k + 2), (2 * k + 1, 2 * k + 3, 2 * k + 2))]
        half_n = len(pts)
        out += [np.array(pts), np.array(pts)]
        uv += [np.array(tex)] * 2
        no += [np.array(nor)] * 2
        tri += [np.array(f) + base, np.array(f)[:, ::-1] + base + half_n]
        root += [np.full(half_n * 2, i)]
    return dict(points=np.concatenate(out), uv=np.concatenate(uv), normals=np.concatenate(no), triangles=np.concatenate(tri), root=np.concatenate(root))


def palette(inks, turns=12):
    """TONES colours that say best those of the locks, from dark to light, and the one that each takes."""
    order = np.argsort(inks.sum(1))
    tones = np.array([inks[part].mean(0) for part in np.array_split(order, TONES)])
    if len(inks) < TONES:
        tones = np.resize(inks, (TONES, 3))
    for _ in range(turns):
        near = ((inks[:, None] - tones[None]) ** 2).sum(2).argmin(1)
        tones = np.array([inks[near == k].mean(0) if (near == k).any() else tones[k] for k in range(TONES)])
    return tones, ((inks[:, None] - tones[None]) ** 2).sum(2).argmin(1)


def fewer(cards, one):
    """(points, triangles) with one lock in so many, wider, for a model seen from afar."""
    p, root = cards["points"].copy(), cards["root"]
    mid = (p[0::2] + p[1::2]).repeat(2, 0) / 2
    p = mid + (p - mid) * one ** .6
    return p, cards["triangles"][root[cards["triangles"][:, 0]] % one == 0]
