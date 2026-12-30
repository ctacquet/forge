"""The colours of a finished model against those of a picture, place by place. No Blender here: sheet.py draws the model in an even light, its own colours.

How light or dark the whole picture is says more about its lamp than about the object: that part is told apart and never counted. A shadow, a
reflection or a word is a colour of the picture too, so what is said here is to be checked by eye."""
import numpy as np
from PIL import Image
from scipy import ndimage

RIM = 9              # pixels left out along the outline: background and shadow bleed there
SOFT = .015          # what is averaged together, in share of the height: a scratch is not a colour
FAR = 40             # past this, two colours have nothing in common
SEEN = 9             # under this, the eye forgives it
LEAST = .01          # a place smaller than this share of the object is a detail
LAMP = .35           # so much more or less light over the whole object deserves a word


def light(rgb):
    """The amount of light of sRGB colours, 0 to 255."""
    v = np.asarray(rgb, float) / 255
    return np.where(v > .04045, ((v + .055) / 1.055) ** 2.4, v / 12.92)


def lab(v):
    """CIE Lab of amounts of light: a distance in it is a distance for the eye."""
    v = v @ np.array([[.4124, .2126, .0193], [.3576, .7152, .1192], [.1805, .0722, .9505]]) / (.9505, 1, 1.089)
    v = np.where(v > .008856, np.cbrt(v), 7.787 * v + 16 / 116)
    return np.stack([116 * v[..., 1] - 16, 500 * (v[..., 0] - v[..., 1]), 200 * (v[..., 1] - v[..., 2])], -1)


def code(rgb):
    return "".join(f"{int(v):02x}" for v in np.round(rgb))


def fitted(render, shape):
    """The model's picture cut to what it covers, at the size of its measured outline: RGB, or None when it shows something else too."""
    box = render.getchannel("A").point(lambda v: 255 * (v > 127)).getbbox()
    h, w = shape
    if not box or abs((box[2] - box[0]) / (box[3] - box[1]) * h / w - 1) > .04:
        return None
    return np.array(render.convert("RGB").crop(box).resize((w, h), Image.LANCZOS))


def words(d):
    """How the reference differs from the model, from the gap in Lab, the strongest first."""
    names = (("darker", "lighter"), ("greener", "redder"), ("bluer", "yellower"))
    return " and ".join(names[k][int(d[k] > 0)] for k in np.argsort(-np.abs(d)) if abs(d[k]) > max(4, .4 * np.abs(d).max()))


def against(ours, theirs, shared):
    """ours, theirs: RGB, the same size and place; shared: what both cover.
    (how alike, 0 to 1, or None; how many times more light the picture has; [(ys, xs, the model's colour, the reference's, in words)], the worst first; a map of the gaps)."""
    on = ndimage.binary_erosion(shared, iterations=RIM)
    if on.sum() < 400:
        return None, 1, [], None
    soft = max(2, SOFT * shared.shape[0])
    much = np.maximum(ndimage.gaussian_filter(on.astype(float), soft), 1e-6)
    a, b = (np.stack([ndimage.gaussian_filter(np.where(on, c, 0), soft) / much for c in np.moveaxis(light(im), -1, 0)], -1) for im in (ours, theirs))
    lamp = float(np.median((b[on].mean(1) + .002) / (a[on].mean(1) + .002)))
    gap = lab(b / lamp) - lab(a)
    size = np.where(on, np.linalg.norm(gap, axis=-1), 0)
    label, _ = ndimage.label(ndimage.binary_opening(size > SEEN, iterations=3))
    places = []
    for k, s in enumerate(ndimage.find_objects(label), 1):
        here = label == k
        if here.sum() < LEAST * on.sum():
            continue
        ys, xs = np.nonzero(here)
        places.append((size[here].sum(), (ys, xs, code(np.median(ours[here], 0)), code(np.median(theirs[here], 0)), words(np.median(gap[here], 0)))))
    alike = 1 - np.minimum(size[on], FAR).mean() / FAR
    return float(alike), lamp, [p for _, p in sorted(places, key=lambda p: -p[0])], size


def drawn(theirs, size, places):
    """The picture, pale, redder where its colour is further from the model's, with the places told framed."""
    pale = np.array(Image.fromarray(theirs).convert("L").convert("RGB")) / 3 + 170
    much = np.clip(size / FAR * 1.5, 0, 1)[..., None] if size is not None else 0
    im = (pale * (1 - much) + np.array((214, 60, 50)) * much).astype(np.uint8)
    for ys, xs, *_ in places:
        y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
        for box in (np.s_[y0:y0 + 2, x0:x1], np.s_[y1 - 2:y1, x0:x1], np.s_[y0:y1, x0:x0 + 2], np.s_[y0:y1, x1 - 2:x1]):
            im[box] = (30, 30, 30)
    return Image.fromarray(im)
