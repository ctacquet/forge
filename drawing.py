"""A drawing of the model as SVG: front, right side and top, hidden edges dashed, with the overall sizes. Runs in Blender."""
import math
from xml.sax.saxutils import escape

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SHARP = math.radians(28)     # an edge that turns less is part of a round: only its outline shows
LONG = 700                   # units of the picture for the longest side
GAP = 110
# view: (from where, what is to the right in the picture, what is up); front is +x, as in sheet.py
VIEWS = {"front": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "right": ((0, -1, 0), (1, 0, 0), (0, 0, 1)), "top": ((0, 0, 1), (1, 0, 0), (0, 1, 0))}


def runs(a, b, seen, step):
    """(from, to, is it seen) along an edge, cut where that changes, to a tenth of a step."""
    n = max(1, min(60, math.ceil((b - a).length / step)))
    marks = [(i + .5) / n for i in range(n)]
    shown = [seen(a.lerp(b, t)) for t in marks]
    start = 0.0
    for i in range(1, n):
        if shown[i] != shown[i - 1]:
            lo, hi = marks[i - 1], marks[i]
            for _ in range(4):
                mid = (lo + hi) / 2
                lo, hi = (mid, hi) if seen(a.lerp(b, mid)) == shown[i - 1] else (lo, mid)
            yield start, lo, shown[i - 1]
            start = lo
    yield start, 1.0, shown[-1]


def svg(meshes, title):
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    pts = [v.co for v in bm.verts]
    lo, hi = (Vector([pick(p[i] for p in pts) for i in range(3)]) for pick in (min, max))
    size = hi - lo
    k, step, lift = LONG / max(size), max(size) / 150, max(size) * 2e-4
    edges = [(e.verts[0].co, e.verts[1].co, [f.normal for f in e.link_faces]) for e in bm.edges]
    wide, high, deep = size.y * k, size.z * k, size.y * k
    where = {"front": (GAP, GAP), "right": (GAP * 2 + wide, GAP), "top": (GAP * 2 + wide, GAP * 2 + high)}
    out = []
    for view, (way, right, up) in VIEWS.items():
        way, right, up = map(Vector, (way, right, up))
        w, h = (abs(size.dot(a)) * k for a in (right, up))
        x0, y0 = where[view]
        left, top = lo.dot(right), hi.dot(up)

        def flat(p):
            return x0 + (p.dot(right) - left) * k, y0 + (top - p.dot(up)) * k
        lines = {True: [], False: []}
        for a, b, normals in edges:
            facing = [n.dot(way) for n in normals]
            sharp = len(normals) != 2 or normals[0].angle(normals[1], 0) > SHARP
            rim = len(normals) == 2 and (facing[0] > 1e-4) != (facing[1] > 1e-4)
            p, q = flat(a), flat(b)
            if not (sharp or rim) or math.dist(p, q) < .3:
                continue
            out_ = sum(normals, Vector()).normalized() * lift + way * lift
            for s, e, shown in runs(a, b, lambda c: tree.ray_cast(c + out_, way)[0] is None, step):
                (xa, ya), (xb, yb) = flat(a.lerp(b, s)), flat(a.lerp(b, e))
                one, other = sorted((f"{xa:.1f} {ya:.1f}", f"{xb:.1f} {yb:.1f}"))      # one line for the edges behind one another
                lines[shown].append(f"M{one}L{other}")
        lines[False] = set(lines[False]) - set(lines[True])
        for shown, style in ((False, 'stroke="#9aa3ad" stroke-width="0.7" stroke-dasharray="4 3"'), (True, 'stroke="#111" stroke-width="1.4"')):
            out.append(f'<path d="{"".join(sorted(set(lines[shown])))}" {style}/>')
        text = 'fill="#111" stroke="none" text-anchor="middle"'
        out.append(f'<text x="{x0 + w / 2:.0f}" y="{y0 - 22:.0f}" {text}>{view}</text>')
        y, x = y0 + h + 24, x0 - 24
        out.append(f'<path d="M{x0:.1f} {y - 6:.1f}v12M{x0:.1f} {y:.1f}h{w:.1f}M{x0 + w:.1f} {y - 6:.1f}v12" stroke="#1f5fbf"/>'
                   f'<text x="{x0 + w / 2:.0f}" y="{y + 22:.0f}" {text}>{abs(size.dot(right)) * 100:.1f} cm</text>')
        out.append(f'<path d="M{x - 6:.1f} {y0:.1f}h12M{x:.1f} {y0:.1f}v{h:.1f}M{x - 6:.1f} {y0 + h:.1f}h12" stroke="#1f5fbf"/>'
                   f'<text transform="translate({x - 10:.0f} {y0 + h / 2:.0f}) rotate(-90)" {text}>{abs(size.dot(up)) * 100:.1f} cm</text>')
    bm.free()
    w, h = GAP * 3 + wide + size.x * k, GAP * 3 + high + deep
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" font-family="sans-serif" font-size="18" fill="none">'
            f'<rect width="100%" height="100%" fill="#fff"/><text x="{GAP}" y="40" fill="#111" font-size="24">{escape(title)}</text>{"".join(out)}</svg>\n')
