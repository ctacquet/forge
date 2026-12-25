"""Hair for s&box's own fur shader (shaders/fur.shader): copies of the skin, one above the other, where only the hairs are drawn. No Blender needed.

The red of each copy says how high it is; the shader keeps a point of it where the hair, a picture of heights, is at least that long.
"""
import struct
import zlib

import numpy as np

HAIRS = 40                      # across the picture
WIDE = 512


def noise(seed=0):
    """A picture of hairs seen from above that repeats without a seam: each one highest in its middle, and no two of one length."""
    r = np.random.default_rng(seed)
    cell = WIDE / HAIRS
    y, x = np.mgrid[:WIDE, :WIDE] + .5
    middle = (np.stack(np.mgrid[:HAIRS, :HAIRS], -1) + r.uniform(.1, .9, (HAIRS, HAIRS, 2))) * cell
    tall, wide = r.uniform(.45, 1, (HAIRS, HAIRS)), r.uniform(.45, .7, (HAIRS, HAIRS)) * cell
    out = np.zeros((WIDE, WIDE))
    i, j = (y / cell).astype(int), (x / cell).astype(int)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            p, q = (i + a) % HAIRS, (j + b) % HAIRS
            dy, dx = (np.abs(d) for d in (y - middle[p, q, 0], x - middle[p, q, 1]))
            far = np.hypot(np.minimum(dy, WIDE - dy), np.minimum(dx, WIDE - dx))
            out = np.maximum(out, tall[p, q] * np.clip(1.15 - far / wide[p, q], 0, 1))
    return (out / out.max() * 255).round().astype(np.uint8)


def png(grey):
    """A picture, grey or in colour, as the bytes of a .png file (Blender comes without Pillow)."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    h, w = grey.shape[:2]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2 if grey.ndim == 3 else 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(np.c_[np.zeros((h, 1), np.uint8), grey.reshape(h, -1)].tobytes(), 6)) + chunk(b"IEND", b""))


def shells(points, uv, normals, triangles, long, layers, lie):
    """(points, uv, normals, red, triangles, which point each one was). lie: which way the hair lies, and how much, for 1 of its length."""
    lie = np.array(lie, float)
    flat = lie - (normals @ lie)[:, None] * normals
    used, back = np.unique(triangles, return_inverse=True)
    back, n = back.reshape(-1, 3), len(used)
    out = []
    for k in range(1, layers + 1):
        h = k / layers
        out.append(points[used] + long[used, None] * (h * normals[used] * (1 - .25 * h) + h ** 1.6 * flat[used]))
    red = np.repeat(np.arange(1, layers + 1) / layers, n)
    return (np.concatenate(out), np.tile(uv[used], (layers, 1)), np.tile(normals[used], (layers, 1)), red,
            np.concatenate([back + n * k for k in range(layers)]), np.tile(used, layers))
