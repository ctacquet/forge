"""Pieces that meet: is the end of a wall where it should be, and the same as the end of the next one (Kit.joint)? No Blender needed.

A joint is a plane where a piece stops. Its section, just inside the plane, is drawn on squares of 5 mm, and kept in .forge/joints:
each piece made later is compared with the ones made before.
"""
import json
from pathlib import Path

import numpy as np

STEP = .005            # metres: a square of the drawing
INSIDE = .008          # where it is cut: past the bevels of the end
SLACK = 2              # squares: a gap between two boards is not a defect


def section(solids, at, way):
    """The solids (lists of triangles) cut across `way` at a place: {(across, up)} in squares counted from `at`; across: to the left when one looks back at the piece."""
    way = np.array(way, float) / np.linalg.norm(way)
    across, at = np.cross((0, 0, 1), way), np.array(at, float)
    filled = set()
    for t in solids:
        q = np.asarray(t, float).reshape(-1, 3, 3) - at
        deep = q @ way + INSIDE + 1.7e-6                      # never exactly on a corner
        q = q[(deep.min(1) < 0) & (deep.max(1) > 0)]
        if not len(q):
            continue
        deep = q @ way + INSIDE + 1.7e-6
        flat = np.stack([q @ across, q[..., 2]], -1)
        cuts = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = deep[:, i], deep[:, j]
            k = np.divide(a, a - b, out=np.zeros(len(a)), where=a != b)
            cuts.append((a * b < 0, flat[:, i] + (flat[:, j] - flat[:, i]) * k[:, None]))
        hit, place = np.stack([c[0] for c in cuts], 1), np.stack([c[1] for c in cuts], 1)
        ends = place[hit].reshape(-1, 2, 2)                    # two of the three sides of each triangle
        for row in range(int(np.floor(ends[..., 1].min() / STEP)), int(np.ceil(ends[..., 1].max() / STEP))):
            up = (row + .5) * STEP + 1.3e-7
            a, b = ends[:, 0], ends[:, 1]
            over = (a[:, 1] - up) * (b[:, 1] - up) < 0
            a, b = a[over], b[over]
            xs = np.sort(a[:, 0] + (b[:, 0] - a[:, 0]) * (up - a[:, 1]) / (b[:, 1] - a[:, 1])) / STEP - .5
            for lo, hi in zip(xs[::2], xs[1::2]):
                filled.update((c, row) for c in range(int(np.ceil(lo)), int(np.floor(hi)) + 1))
    return filled


def grown(squares):
    r = range(-SLACK, SLACK + 1)
    return {(a + i, b + j) for a, b in squares for i in r for j in r}


def missing(a, b):
    """The squares of a that b does not cover, less than SLACK away: how many, and the middle of them in metres (across, up)."""
    left = a - grown(b)
    return len(left), tuple(np.mean([*left], axis=0) * STEP) if left else None


def unlike(a, b):
    """What differs between two joints of the same name (dict(squares, wider)): None, or a sentence. The other end may be seen from the other side."""
    found = []
    for other in (b["squares"], {(-1 - x, y) for x, y in b["squares"]}):
        gaps = [] if b["wider"] and a["wider"] else [missing(a["squares"], other)] if b["wider"] else [missing(other, a["squares"])] if a["wider"] else \
               [missing(a["squares"], other), missing(other, a["squares"])]
        worst = max(gaps, default=(0, None))
        if worst[0] < 5:
            return None
        found.append(worst)
    many, where = min(found)
    return f"{many * STEP * STEP * 1e4:.0f} cm2 do not meet, near {abs(where[0]) * 100:.0f} cm from its middle and {where[1] * 100:.0f} cm up"


def forget(folder, keys, whole=()):
    """Drops the kept ends of the pieces about to be made again, and all those of the recipes made whole: a variant renamed since would stay for ever."""
    for p in list(Path(folder).glob("*.json")):
        try:
            if p.stem in keys or json.loads(p.read_text(encoding="utf-8"))["recipe"] in whole:
                p.unlink(missing_ok=True)
        except FileNotFoundError:                            # another command, run at the same time, has just dropped it
            pass


def review(folder, key, recipe, joints, solids, known):
    """(errors, warnings) of the joints of a piece, which are then kept in the folder. joints: [dict(name, at, way, wider)]; known: the recipes that exist."""
    folder, errors, warnings = Path(folder), [], []
    file = folder / f"{key}.json"
    if not joints:
        file.unlink(missing_ok=True)
        return errors, warnings
    points, mine = np.concatenate([np.asarray(t, float).reshape(-1, 3) for t in solids]), []
    for j in joints:
        way = np.array(j["way"], float) / np.linalg.norm(j["way"])
        past = float(((points - j["at"]) @ way).max())
        side = " ".join(f"{v:g}" for v in j["way"])
        if abs(past) > .001:
            errors.append(f"joint {j['name']} ({side}): the piece {'goes' if past > 0 else 'stops'} {abs(past) * 1000:.1f} mm {'past' if past > 0 else 'short of'} its plane")
        mine.append(dict(name=j["name"], side=side, wider=j["wider"], squares=section(solids, j["at"], way)))
        if not mine[-1]["squares"]:
            errors.append(f"joint {j['name']} ({side}): nothing of the piece is there")
    others = [(key, m) for m in mine]
    for p in sorted(folder.glob("*.json")):
        said = json.loads(p.read_text(encoding="utf-8"))
        if p != file and said["recipe"] in known:
            others += [(p.stem, dict(m, squares=set(map(tuple, m["squares"])))) for m in said["joints"]]
    if not errors:
        told = set()                                         # one line for each piece it does not fit, not one for each pair of ends
        for i, m in enumerate(mine):
            for j, (who, o) in enumerate(others):
                differs = m["name"] == o["name"] and (m["name"], who) not in told and (who != key or j > i) and unlike(m, o)
                if differs:
                    told.add((m["name"], who))
                    warnings.append(f"joint {m['name']} ({m['side']}) does not fit {'its own other end' if who == key else who} ({o['side']}): {differs}")
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(dict(recipe=recipe, joints=[dict(m, squares=sorted(map(list, m["squares"]))) for m in mine])), encoding="utf-8")
    return errors, warnings
