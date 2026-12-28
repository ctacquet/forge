"""A model against pictures of the real thing: where its outline differs, in centimetres, and the brief for a fresh reviewer. No Blender here.

Pictures stand in `ref/` beside the recipe: <recipe>.<view>.png, view being front, back, left, right or top (seen flat, without perspective,
cut out or on a plain background). Any other word (jerrycan.photo.jpg) is only shown to the reviewer: nothing is measured on it.
"""
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage

import audit

# view: (what points right in the picture, its sign, what points up). The front of a model is +x, its left is +y.
VIEWS = {"front": (1, 1, 2), "back": (1, -1, 2), "right": (0, 1, 2), "left": (0, -1, 2), "top": (0, 1, 1)}
KINDS = {".png", ".jpg", ".jpeg", ".webp"}
TRIES = 3            # past that, small corrections go round in circles: show the person
TALL = 600           # pixels of the model's height in the measured outlines
CELL = 640
AXES = "xyz"


class Unusable(Exception):
    """A reference that cannot be measured, said in words."""


def references(folders, stem):
    """[(view, file)] of a recipe, the measured ones first. folders: where recipes are, the project's last: its picture of a view wins."""
    files = {p.name.split(".")[1]: p for f in folders for p in sorted((Path(f) / "ref").glob(f"{stem}.*.*"))
             if p.suffix.lower() in KINDS and p.name.count(".") == 2}.values()
    return sorted(((p.name.split(".")[1], p) for p in files), key=lambda r: (r[0] not in VIEWS, r[0]))


def outline(mesh, view):
    """(what a model covers in a view, pixels per metre, the metres of its left edge and of its foot)."""
    i, sign, j = VIEWS[view]
    p = np.stack([mesh.p[..., i] * sign, mesh.p[..., j]], -1)
    lo, hi = p.reshape(-1, 2).min(0), p.reshape(-1, 2).max(0)
    scale = TALL / (hi - lo).max()
    w, h = (np.ceil((hi - lo) * scale)).astype(int) + 1
    im = Image.new("1", (int(w), int(h)))
    draw = ImageDraw.Draw(im)
    q = (p - lo) * scale
    q[..., 1] = h - 1 - q[..., 1]
    for t in q.round().astype(int):
        draw.polygon([tuple(map(int, c)) for c in t], fill=1)
    return np.array(im), scale, lo


def cut_out(picture):
    """What the object covers in a picture, cropped to it: (mask, the picture cropped alike)."""
    im = ImageOps.exif_transpose(picture)
    alpha = np.array(im.convert("RGBA"))[..., 3]
    clear = alpha < 128
    cut = clear.mean() > .01 or clear[[0, 0, -1, -1], [0, -1, 0, -1]].any()      # trimmed to a boxy object, only its corners are clear
    if cut:
        mask = ~clear
    else:
        a = np.array(im.convert("RGB")).astype(float)
        rim = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
        ground = np.median(rim, 0)
        if (np.abs(rim - ground).max(1) > 40).mean() > .1:
            raise Unusable("its background is not plain: cut the object out (transparent background)")
        mask = np.abs(a - ground).max(2) > 28
        mask = ndimage.binary_opening(mask, iterations=max(1, min(mask.shape) // 500))
    label, n = ndimage.label(mask, np.ones((3, 3)))
    if not n:
        raise Unusable("nothing stands out of its background")
    size = np.bincount(label.ravel())[1:]
    mask = np.isin(label, np.flatnonzero(size > size.max() * .01) + 1)
    ys, xs = np.flatnonzero(mask.any(1)), np.flatnonzero(mask.any(0))
    box = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
    if not cut and mask.mean() > .97:
        raise Unusable("the object fills it to the edges: leave some background round it, or cut it out")
    return mask[box[1]:box[3], box[0]:box[2]], im.convert("RGB").crop(tuple(int(v) for v in box))


def place(mask, picture, height, room):
    """The reference at the model's height, on a canvas as wide as `room` pixels, centred."""
    w = max(1, round(mask.shape[1] * height / mask.shape[0]))
    m = np.array(Image.fromarray(mask).resize((w, height), Image.NEAREST))
    out, shown = np.zeros((height, room), bool), Image.new("RGB", (room, height), (255, 255, 255))
    x = (room - w) // 2
    out[:, x:x + w] = m
    shown.paste(picture.resize((w, height), Image.LANCZOS), (x, 0), Image.fromarray((m * 255).astype(np.uint8)))
    return out, shown, w


def against(mesh, view, picture):
    """(match from 0 to 1, what differs in words, the drawing of both outlines, the reference at the model's scale).

    The reference is taken at the model's height: `SIZE` says how big the thing is, the picture says its shape."""
    ours, scale, lo = outline(mesh, view)
    mask, shown = cut_out(picture)
    h, w = ours.shape
    theirs_w = round(mask.shape[1] * h / mask.shape[0])
    room = max(w, theirs_w) + 80
    theirs, shown, theirs_w = place(mask, shown, h, room)
    left = (room - w) // 2
    best = (-1, 0)
    for shift in range(-30, 31, 2):
        a = np.zeros_like(theirs)
        a[:, left + shift:left + shift + w] = ours
        best = max(best, ((a & theirs).sum() / (a | theirs).sum(), -abs(shift), shift))
    match, _, shift = best
    a = np.zeros_like(theirs)
    a[:, left + shift:left + shift + w] = ours
    i, sign, j = VIEWS[view]

    def where(x, y):
        return sign * ((x - left - shift) / scale + lo[0]), (h - 1 - y) / scale + lo[1]
    said = []
    wide, real = w / scale, theirs_w / scale
    if abs(wide - real) > max(.005, .015 * real):
        said.append(f"{AXES[i]}: the model is {wide * 100:.1f} cm across, the reference {real * 100:.1f} cm for the same {'depth' if view == 'top' else 'height'}")
    thin = max(1, round(.004 * h))          # an edge a hair off is not a defect
    zones = []
    for kind, d in (("missing", theirs & ~a), ("too much", a & ~theirs)):
        label, n = ndimage.label(ndimage.binary_opening(d, iterations=thin))
        for k, s in enumerate(ndimage.find_objects(label), 1):
            zones.append(((label[s] == k).sum() / scale ** 2, kind, s))
    for area, kind, (ys, xs) in sorted(zones, key=lambda z: -z[0])[:5]:
        x0, z1 = where(xs.start, ys.start)
        x1, z0 = where(xs.stop, ys.stop)
        x0, x1 = sorted((x0, x1))
        said.append(f"{kind}: {area * 1e4:.0f} cm2, {AXES[i]} {x0:.3f} to {x1:.3f}, {AXES[j]} {z0:.3f} to {z1:.3f}")
    drawn = np.full((*a.shape, 3), 255, np.uint8)
    drawn[a & theirs], drawn[theirs & ~a], drawn[a & ~theirs] = (190, 190, 190), (214, 60, 50), (50, 100, 210)
    return float(match), said, Image.fromarray(drawn), shown


def cell(im, words):
    out = Image.new("RGB", (CELL, CELL), (255, 255, 255))
    im = ImageOps.contain(im, (CELL - 20, CELL - 40))
    out.paste(im, ((CELL - im.width) // 2, 30 + (CELL - 40 - im.height) // 2))
    ImageDraw.Draw(out).text((10, 8), words, fill=(0, 0, 0))
    return out


BRIEF = """# Review of {key}, try {n}

For a reviewer who has not worked on it. Look only at these pictures:

- `{board}`: each row is the reference, the model in the same view, then both outlines (grey: the same, red: missing, blue: too much)
- `{sheet}`: the model from several sides and close up
{photos}
Say what is worst, not whether it looks good. At most five defects, the worst first. For each: where it is, what the reference shows,
what the model shows, and the correction in numbers (centimetres, degrees, a colour). Shape before surface: {stage}

Measured already ({match}):

{said}
"""


def review(project, key, stem, mesh_file, renders, sheet, full, fresh=False):
    """Measures, draws the board, writes the brief and keeps the try. Returns the lines to print."""
    refs = references(project.sources, stem)
    if not refs:
        return []
    mesh, rows, said, lines, matches, photos = audit.Mesh(mesh_file), [], [], [], {}, []
    for view, path in refs:
        with Image.open(path) as im:
            im.load()
            if view not in VIEWS:
                photos.append(f"- `{path}`: the real thing")
                rows.append([cell(ImageOps.exif_transpose(im).convert("RGB"), f"{path.name} (not measured)")])
                continue
            try:
                match, words, drawn, shown = against(mesh, view, im)
            except Unusable as e:
                lines.append(f"reference {path.name} is not usable: {e}")
                continue
        matches[view] = round(match, 3)
        said += [f"- {view}: {w}" for w in words] or [f"- {view}: no difference worth a correction"]
        ours = []
        if view in renders:
            with Image.open(renders[view]) as im:
                im = im.convert("RGBA")
                paper = Image.new("RGB", im.size, (255, 255, 255))
                paper.paste(im, mask=im)
                ours = [cell(paper, f"model, {view}")]
        rows.append([cell(shown, f"reference, {view}"), *ours, cell(drawn, f"outlines: {match:.1%} the same")])
    if not rows:
        return lines
    board = Image.new("RGB", (max(map(len, rows)) * CELL, len(rows) * CELL), (255, 255, 255))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            board.paste(c, (x * CELL, y * CELL))
    history = project.work / f"{key}.tries.json"
    tries = json.loads(history.read_text(encoding="utf-8")) if history.exists() and not fresh else []
    n = len(tries) + 1
    picture = project.work / f"{key}.compare.png"
    board.save(picture)
    shutil.copyfile(picture, project.work / f"{key}.compare.try{n}.png")
    tries.append(matches)
    history.write_text(json.dumps(tries), encoding="utf-8")
    text = ", ".join(f"{v} {m:.1%}" for v, m in matches.items())
    was = ", ".join(f"{v} {m:.1%}" for v, m in tries[-2].items()) if n > 1 else ""
    brief = project.work / f"{key}.review.md"
    brief.write_text(BRIEF.format(key=key, n=n, board=picture, sheet=sheet, photos="\n".join(photos) + ("\n" if photos else ""),
                                  stage="the textures are judged too." if full else "this is the bare shape, ignore colours.",
                                  match=text or "nothing measurable", said="\n".join(said) or "- nothing"), encoding="utf-8")
    lines.append(f"try {n} against the reference: {text or 'not measured'}{f' (before: {was})' if was else ''}")
    lines += [s[2:] for s in said]
    lines += [f"compare: {picture}", f"review: give {brief} to a reviewer who has not worked on it"]
    if n >= TRIES:
        lines.append(f"{n} tries: stop here and show the person, or start again with --fresh after a change of approach")
    return lines
