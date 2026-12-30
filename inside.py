"""Inside the outline: the folds, recesses and pieces of a model against the lines of a picture of the real thing. No Blender here.

The model's lines come from its shape (a step in depth, a fold), never from its colours; the picture's from its light. So a scratch, a word or a
reflection is a line of the picture only: what is said here is to be checked by eye, unlike the outline."""
import numpy as np
from PIL import Image
from scipy import ndimage

RIM = 9              # pixels left out along the outline: compare.py measures it already
FAR = 12             # past this many pixels, a line has nothing to do with another
REACH = 24           # how far a group of lines is looked for
BIG = .08            # a group says something when it is this large, in share of the picture, both ways: a lone straight line slides along others


def seen(mesh, view, shape, scale, lo):
    """What a view shows of a model, at the scale of `compare.outline`: (the way each pixel faces, how near it is, in pixels)."""
    i, sign, j = view
    h, w = shape
    axes = np.zeros((3, 3))
    axes[0, i], axes[1, j] = sign, 1
    axes[2] = np.cross(axes[0], axes[1])
    p = mesh.p @ axes.T
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    p[..., 0], p[..., 1], p[..., 2] = (p[..., 0] - lo[0]) * scale, h - 1 - (p[..., 1] - lo[1]) * scale, p[..., 2] * scale
    near, faces = np.full((h, w), -np.inf), np.zeros((h, w, 3))
    for t in np.flatnonzero(n[:, 2] > 1e-3):
        a, b, c = p[t]
        x0, y0 = np.floor(p[t, :, :2].min(0)).astype(int).clip(0)
        x1, y1 = np.ceil(p[t, :, :2].max(0)).astype(int) + 1
        x, y = np.meshgrid(np.arange(x0, min(x1, w)), np.arange(y0, min(y1, h)))
        d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if not x.size or abs(d) < 1e-9:
            continue
        u = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d
        v = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d
        z = a[2] + u * (b[2] - a[2]) + v * (c[2] - a[2])
        spot = np.s_[y0:y1, x0:x1]
        on = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (z > near[spot])
        near[spot][on], faces[spot][on] = z[on], n[t]
    return faces, near


def edges(a, within, soft, low, high):
    """The lines where `a` changes fast, one pixel thin: those over `high`, and what goes on from them over `low` (Canny's way)."""
    gx, gy = (ndimage.gaussian_filter(a, soft, order=o) for o in ((0, 1), (1, 0)))
    much = np.hypot(gx, gy)
    way = np.round(np.arctan2(gy, gx) / (np.pi / 4)).astype(int) % 4
    top = np.zeros(a.shape, bool)
    for k, step in enumerate(((0, 1), (1, 1), (1, 0), (1, -1))):
        top |= (way == k) & (much >= np.roll(much, step, (0, 1))) & (much > np.roll(much, (-step[0], -step[1]), (0, 1)))
    label, _ = ndimage.label(top & within & (much > low), np.ones((3, 3)))
    good = np.unique(label[top & within & (much > high)])
    return np.isin(label, good[good > 0])


def long(lines, least=25):
    label, _ = ndimage.label(lines, np.ones((3, 3)))
    size = np.bincount(label.ravel())
    size[0] = 0
    return (size >= least)[label]


def of_model(mesh, view, mask, scale, lo):
    faces, near = seen(mesh, view, mask.shape, scale, lo)
    empty = ~np.isfinite(near)
    if empty.all():
        return np.zeros(mask.shape, bool)
    near = near[tuple(ndimage.distance_transform_edt(empty, return_distances=False, return_indices=True))]
    within = ndimage.binary_erosion(mask, iterations=RIM)
    lines = edges(near, within, 1.5, .3, .7)                       # a step of 2 pixels: 3 mm on a thing 50 cm tall
    for k in (0, 1):
        lines |= edges(faces[..., k] * 100, within, 2, 2.5, 6)
    return long(lines)


def of_picture(picture, mask):
    return long(edges(np.array(picture.convert("L")).astype(float), ndimage.binary_erosion(mask, iterations=RIM), 2, 1.2, 3))


def groups(lines):
    """The lines that belong together, large enough to say something: [(ys, xs)]."""
    label, n = ndimage.label(ndimage.binary_dilation(lines, iterations=3))
    found = [np.nonzero((label == k) & lines) for k in range(1, n + 1)]
    return [(ys, xs) for ys, xs in found if min(np.ptp(ys), np.ptp(xs)) > BIG * max(lines.shape)]


def moved(ys, xs, far):
    """(how far these lines are from the others as they stand, then once moved, the move: down, right), in pixels."""
    h, w = far.shape

    def off(down, right):
        y, x = ys + down, xs + right
        on = (y >= 0) & (y < h) & (x >= 0) & (x < w)
        return (far[y[on], x[on]].sum() + FAR * (~on).sum()) / len(ys)
    steps = [(a, b) for a in range(-REACH, REACH + 1, 2) for b in range(-REACH, REACH + 1, 2)]
    a, b = min(steps, key=lambda s: off(*s) + .01 * np.hypot(*s))
    a, b = min(((a + i, b + j) for i in (-1, 0, 1) for j in (-1, 0, 1)), key=lambda s: off(*s) + .01 * np.hypot(*s))
    return off(0, 0), off(a, b), (a, b)


def against(ours, theirs):
    """(how alike the lines are, 0 to 1, or None without any; [(ys, xs, move)] the model's groups found elsewhere in the picture; [(ys, xs)] the picture's groups the model lacks)."""
    if not ours.any() or not theirs.any():
        return None, [], groups(theirs)
    to_theirs, to_ours = (np.minimum(ndimage.distance_transform_edt(~m), FAR) for m in (theirs, ours))
    alike = (np.exp(-to_theirs[ours] / 3).mean() + np.exp(-to_ours[theirs] / 3).mean()) / 2
    shifted, settled = [], ours.copy()
    for ys, xs in groups(ours):
        now, then, (a, b) = moved(ys, xs, to_theirs)
        if now > 2 and then < 1.6 and np.hypot(a, b) >= 3:
            shifted.append((ys, xs, (a, b)))
            y, x = (ys + a).clip(0, ours.shape[0] - 1), (xs + b).clip(0, ours.shape[1] - 1)
            settled[y, x] = True
    to_settled = np.minimum(ndimage.distance_transform_edt(~settled), FAR)
    lacking = [(ys, xs) for ys, xs in groups(long(theirs & (to_settled > 8)))]
    return float(alike), shifted, lacking


def drawn(picture, ours, theirs):
    """The picture, pale, with its lines in red and the model's in blue."""
    a = np.array(picture.convert("L").convert("RGB")) // 3 + 170
    a[theirs], a[ours] = (214, 60, 50), (50, 100, 210)
    return Image.fromarray(a.astype(np.uint8))
