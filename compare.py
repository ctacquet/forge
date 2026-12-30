"""A model against pictures of the real thing: where its outline differs, in centimetres, and the brief for a fresh reviewer. No Blender here.

Pictures stand in `ref/` beside the recipe: <recipe>.<view>.png, view being front, back, left, right or top (seen flat, without perspective,
cut out or on a plain background). Any other word (jerrycan.photo.jpg) is only shown to the reviewer: nothing is measured on it.
"""
import hashlib
import json
import shutil
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps
from scipy import ndimage

import audit
import inside
import tint

# view: (what points right in the picture, its sign, what points up). The front of a model is +x, its left is +y.
VIEWS = {"front": (1, 1, 2), "back": (1, -1, 2), "right": (0, 1, 2), "left": (0, -1, 2), "top": (0, 1, 1)}
KINDS = {".png", ".jpg", ".jpeg", ".webp"}
STUCK = 3            # tries in a row without a better one: small corrections go round in circles, show the person
MOST = 20            # tries in all, better or not
GAIN = .001          # a better try gains at least this much on the whole...
LOSS = .003          # ...and no view falls this far under the best it has been: a hair is only the pixels
TALL = 600           # pixels of the model's height in the measured outlines
TINTS = .25           # what the colours count for, between two tries that both have some
WITHIN = .25          # what the lines inside count for beside the outline: a picture has some of its own (reflections, words)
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


def against(mesh, view, picture, even=None):
    """(match from 0 to 1, what differs in words, the drawing of both outlines, the reference at the model's scale,
    how alike the lines inside are or None, what differs there in words, their drawing,
    and for the colours: None, or (how alike, what differs in words, their drawing)).

    even: the finished model seen from the same side in an even light (RGBA), for its colours.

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
    lines = np.zeros_like(theirs)
    lines[:, left + shift:left + shift + w] = inside.of_model(mesh, VIEWS[view], ours, scale, lo)
    others = inside.of_picture(shown, theirs)
    alike, elsewhere, lacking = inside.against(lines, others)

    def place_of(ys, xs):
        (x0, z1), (x1, z0) = where(xs.min(), ys.min()), where(xs.max(), ys.max())
        return f"{AXES[i]} {min(x0, x1):.3f} to {max(x0, x1):.3f}, {AXES[j]} {z0:.3f} to {z1:.3f}"
    within = [f"what is at {place_of(ys, xs)} would fall on the reference if moved by {AXES[i]} {sign * right / scale:+.3f}, {AXES[j]} {-down / scale:+.3f}"
              for ys, xs, (down, right) in sorted(elsewhere, key=lambda g: -len(g[0]))[:3]]
    within += [f"the reference has lines that the model lacks: {place_of(ys, xs)}" for ys, xs in sorted(lacking, key=lambda g: -len(g[0]))[:3]]
    tints, own = None, tint.fitted(even, ours.shape) if even else None
    if own is not None:
        placed = np.zeros((*a.shape, 3), np.uint8)
        placed[:, left + shift:left + shift + w] = own
        near, lamp, places, size = tint.against(placed, np.array(shown), a & theirs)
        if near is not None:
            places = places[:4]
            told = [f"at {place_of(ys, xs)} the model is {mine}, the reference {real}: {how}" for ys, xs, mine, real, how in places]
            if abs(np.log(lamp)) > tint.LAMP:
                told.append(f"the whole reference is {'lighter' if lamp > 1 else 'darker'} than the model: its lamp perhaps, not counted")
            tints = near, told, tint.drawn(np.array(shown), size, places)
    return float(match), said, Image.fromarray(drawn), shown, alike, within, inside.drawn(shown, lines, others), tints


def cell(im, words):
    out = Image.new("RGB", (CELL, CELL), (255, 255, 255))
    im = ImageOps.contain(im, (CELL - 20, CELL - 40))
    out.paste(im, ((CELL - im.width) // 2, 30 + (CELL - 40 - im.height) // 2))
    ImageDraw.Draw(out).text((10, 8), words, fill=(0, 0, 0))
    return out


BRIEF = """# Review of {key}, try {n}

For a reviewer who has not worked on it. Look only at these pictures:

- `{board}`: each row is the reference, the model in the same view, both outlines (grey: the same, red: missing, blue: too much),
  then the lines inside (red: the reference's, blue: the model's; a reflection, a scratch or a word is a red line too),
  then, for a finished model, the colours (the redder, the further from the reference; a shadow or a reflection of it is red too)
- `{sheet}`: the model from several sides and close up
{photos}
Say what is worst, not whether it looks good. At most five defects, the worst first. For each: where it is, what the reference shows,
what the model shows, and the correction in numbers (centimetres, degrees, a colour). Shape before surface: {stage}

Measured already ({match}):

{said}
"""


def verdict(tries):
    """(which try is the best so far, why the last one is not it). A try is better when its average rises and no view gets worse: a front that
    improves does not pay for a side that is spoilt. One with an error never is. Colours, which only `make` gives, count between two tries that have them.
    Tries: [{"scores": {view: match}, "inside": {view: how alike}, "colours": the same, or none, "bad": bool}]."""
    def worth(t, tints):
        return float(np.mean([*t["scores"].values()]) + WITHIN * np.mean([*t["inside"].values()] or [0]) + (TINTS * np.mean([*t["colours"].values()]) if tints else 0))
    best, peak, why = None, {}, ""
    for i, t in enumerate(tries):
        now, why = t["scores"], ""
        if t["bad"]:
            why = "it has an error"
        elif not now:
            why = "nothing was measured"
        elif best is not None:
            worse = [f"{v} {peak[v]:.1%} -> {now[v]:.1%}" for v in now if now[v] < peak[v] - LOSS]
            if worse:
                why = "worse: " + ", ".join(worse)
            else:
                new, old = bool(t.get("colours")), bool(tries[best].get("colours"))
                # the first one with colours takes the place of one as good without: there is nothing to judge the next ones by otherwise
                if worth(t, new and old) < worth(tries[best], new and old) + (-GAIN if new and not old else GAIN):
                    why = "no real gain"
        if not why:
            best, peak = i, {v: max(m, peak.get(v, 0)) for v, m in now.items()}      # not against the last one: many small losses would add up
    return best, why


class Tries:
    """What each `look` of a recipe scored, and the recipe as it was: .forge/tries/KEY/. The same recipe seen again is the same try."""

    def __init__(self, work, key, pictures=(), fresh=False):
        """pictures: the measured references. When one changes, the old scores mean nothing: it starts again, like with fresh=True."""
        self.folder = Path(work) / "tries" / key
        self.file = self.folder / "tries.json"
        self.measured = hashlib.sha256(b"".join(p.name.encode() + hashlib.sha256(p.read_bytes()).digest() for p in pictures)).hexdigest()[:16]
        self.all, self.restarted = [], False
        try:
            kept = json.loads(self.file.read_text(encoding="utf-8"))
            tries, measured = kept["tries"], kept["measured"]
        except (OSError, ValueError, KeyError, TypeError):
            return
        if pictures and (fresh or measured != self.measured):
            before = self.folder.with_name(key + ".before")       # one step back is kept: a better recipe may be in it
            shutil.rmtree(before, ignore_errors=True)
            self.folder.rename(before)
            self.restarted = True
        else:
            self.all = tries

    def recipe(self, n):
        return self.folder / f"{n}.py"

    def add(self, source, scores, bad, within=None, colours=None):
        """The number of this try, from 1."""
        text = source.read_bytes()
        mark = hashlib.sha256(text).hexdigest()
        n = next((i for i, t in enumerate(self.all, 1) if t["recipe"] == mark), len(self.all) + 1)
        if n > len(self.all):
            self.folder.mkdir(parents=True, exist_ok=True)
            self.recipe(n).write_bytes(text)
            self.all.append({})
        colours = colours or self.all[n - 1].get("colours") or {}               # `look` again after `make`: they are still those of this recipe
        self.all[n - 1] = dict(recipe=mark, scores=scores, inside=within or {}, colours=colours, bad=bool(bad))
        self.file.write_text(json.dumps(dict(measured=self.measured, tries=self.all), indent=1), encoding="utf-8")
        return n

    def said(self, n, name):
        """What to do after try n."""
        best, why = verdict(self.all)
        if best is None:
            return ["no try to keep yet: correct the errors first"]
        kept, since = best + 1, len(self.all) - best - 1
        lines = [f"try {kept} is the best so far"] if kept == n else [f"try {kept} stays the best{f' ({why})' if why and n == len(self.all) else ''}: `back {name}` puts its recipe back"]
        if since >= STUCK or len(self.all) >= MOST:
            lines.append((f"{since} tries without a better one" if since >= STUCK else f"{len(self.all)} tries")
                         + ": stop here, go back to the best and show the person, or start again with --fresh after a change of approach")
        else:
            lines.append("go on" + ("" if kept == n else " from there") + ": correct the worst difference, one at a time")
        return lines


def back(project, name, key, source, n=None):
    """Puts the recipe of the best try back, or of try n. What it replaces is kept beside the tries. Returns what to say."""
    tries = Tries(project.work, key)
    best = verdict(tries.all)[0]
    n = n or (best + 1 if best is not None else None)
    if not n or not 0 < n <= len(tries.all) or not tries.recipe(n).exists():
        return f"FAIL {name}: no try {n} kept" if n else f"FAIL {name}: no try to go back to: `look` keeps one each time it measures it against a reference"
    now, then = source.read_bytes(), tries.recipe(n).read_bytes()
    if now == then:
        return f"ok   {name}: {source} is already try {n}"
    aside = tries.folder / "replaced.py"
    aside.write_bytes(now)
    source.write_bytes(then)
    return f"ok   {name}: {source} is try {n} again (what it was: {aside})"


def opened(path):
    if path is None or not path.exists():
        return None
    with Image.open(path) as im:
        return im.convert("RGBA")


def review(project, name, key, stem, source, mesh_file, renders, sheet, full, fresh=False, bad=False):
    """Measures, draws the board, writes the brief and keeps the try, with its recipe. bad: the model has an error. Returns the lines to print."""
    refs = references(project.sources, stem)
    if not refs:
        return []
    mesh, rows, said, lines, matches, within, colours, photos = audit.Mesh(mesh_file), [], [], [], {}, {}, {}, []
    for view, path in refs:
        with Image.open(path) as im:
            im.load()
            if view not in VIEWS:
                photos.append(f"- `{path}`: the real thing")
                rows.append([cell(ImageOps.exif_transpose(im).convert("RGB"), f"{path.name} (not measured)")])
                continue
            try:
                match, words, drawn, shown, alike, folds, lined, tints = against(mesh, view, im, opened(renders.get(f"even_{view}")))
            except Unusable as e:
                lines.append(f"reference {path.name} is not usable: {e}")
                continue
        matches[view] = round(match, 3)
        if alike is not None:
            within[view] = round(alike, 3)
        said += [f"- {view}: {w}" for w in words] or [f"- {view}: no difference worth a correction"]
        said += [f"- {view}, inside (check on the picture): {w}" for w in folds]
        if tints:
            colours[view] = round(tints[0], 3)
            said += [f"- {view}, colours (check on the picture): {w}" for w in tints[1]]
        ours = []
        if view in renders:
            with Image.open(renders[view]) as im:
                im = im.convert("RGBA")
                paper = Image.new("RGB", im.size, (255, 255, 255))
                paper.paste(im, mask=im)
                ours = [cell(paper, f"model, {view}")]
        rows.append([cell(shown, f"reference, {view}"), *ours, cell(drawn, f"outlines: {match:.1%} the same"),
                     cell(lined, "lines inside" + (f": {alike:.0%} alike" if alike is not None else "")),
                     *([cell(tints[2], f"colours: {tints[0]:.0%} alike")] if tints else [])])
    if not rows:
        return lines
    board = Image.new("RGB", (max(map(len, rows)) * CELL, len(rows) * CELL), (255, 255, 255))
    for y, row in enumerate(rows):
        for x, c in enumerate(row):
            board.paste(c, (x * CELL, y * CELL))
    tries = Tries(project.work, key, [p for v, p in refs if v in VIEWS], fresh)
    many = len(tries.all)
    before = verdict(tries.all)[0]
    if matches:
        n = tries.add(source, matches, bad, within, colours)
    else:
        n = many + 1
    picture = project.work / f"{key}.compare.png"
    board.save(picture)
    shutil.copyfile(picture, project.work / f"{key}.compare.try{n}.png")

    def told(outlines, folds, tints):
        def more(v):
            return ", ".join(f"{name} {of[v]:.1%}" for name, of in (("inside", folds), ("colours", tints)) if v in of)
        return ", ".join(f"{v} {m:.1%}" + (f" ({more(v)})" if more(v) else "") for v, m in outlines.items())
    text = told(matches, within, colours)
    was = told(tries.all[before]["scores"], tries.all[before]["inside"], tries.all[before].get("colours") or {}) if before is not None and before != n - 1 else ""
    brief = project.work / f"{key}.review.md"
    brief.write_text(BRIEF.format(key=key, n=n, board=picture, sheet=sheet, photos="\n".join(photos) + ("\n" if photos else ""),
                                  stage="the textures are judged too." if full else "this is the bare shape, ignore colours.",
                                  match=text or "nothing measurable", said="\n".join(said) or "- nothing"), encoding="utf-8")
    if tries.restarted:
        lines.append(f"the tries start again from one, the earlier ones are in {tries.folder}.before")
    again = " (same recipe as before)" if matches and n <= many else ""
    lines.append(f"try {n}{again} against the reference: {text or 'not measured'}{f' (best before: {was})' if was else ''}")
    lines += [s[2:] for s in said]
    lines += [f"compare: {picture}", f"review: give {brief} to a reviewer who has not worked on it"]
    return lines + (tries.said(n, name) if matches else [])
