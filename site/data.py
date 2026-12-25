"""Turns what `make` wrote into the light files of the site: public/m (models and maps), public/img (pictures), public/m/faits.json.

  python site/data.py <s&box project> jerrycan jerrycan_rusty barrel ...     models already made there with `make`
  python site/data.py --steps                                                the ammo box after each line of its recipe (needs bpy)
  python site/data.py --pump <s&box project>                                 the water pump cut into its parts, and its shapes before they are joined (needs bpy)
"""
import base64
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FORGE = HERE.parent
MODELS, PICTURES = HERE / "public" / "m", HERE / "public" / "img"


def read(path):
    """(points, texture places, normals, triangles) of an .obj of Forge sbox."""
    rows, faces = {"v": [], "vt": [], "vn": []}, []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        kind, *w = line.split() or [""]
        if kind in rows:
            rows[kind].append([float(x) for x in w])
        elif kind == "f":
            c = [int(x.split("/")[0]) - 1 for x in w]
            faces += [[c[0], c[i], c[i + 1]] for i in range(1, len(c) - 1)]
    return (*(np.array(r, float) for r in rows.values()), np.array(faces))


def pack(name, v, vt, vn, faces, hull=None):
    """The format viewer.js reads: a head of 32 bytes, 16 bytes per point, the triangles, then the collision as bare points."""
    lo = v.min(0)
    size = np.ptp(v, 0).max()
    q, n = np.zeros((len(v), 8), np.uint16), np.zeros((len(v), 4), np.int8)
    q[:, :3], q[:, 4:6] = np.round((v - lo) / size * 65535), np.round(np.clip(vt, 0, 1) * 65535)
    n[:, :3] = np.round(vn * 127)
    q[:, 6:8] = n.view(np.uint16)
    index = faces.astype(np.uint16 if len(v) < 65536 else np.uint32)
    body = index.tobytes()
    body += b"\0" * (-len(body) % 4)
    solid = hull[0][hull[1]].astype(np.float32) if hull else np.zeros((0, 3, 3), np.float32)
    head = struct.pack("<4I4f", len(v), faces.size, index.itemsize, solid.size // 3, *lo, size)
    data = base64.b64encode(head + q.tobytes() + body + solid.tobytes()).decode()      # as text: some hosts refuse to serve a .bin
    (MODELS / f"{name}.json").write_text(json.dumps(dict(data=data)), encoding="utf-8")


def model(project, key):
    """Writes a model, its maps and its picture; returns the figures shown on the site."""
    folder = next((project / "Assets").rglob(f"{key}.obj")).parent
    v, vt, vn, faces = read(folder / f"{key}.obj")
    hull = read(folder / f"{key}_col.obj")
    pack(key, v, vt, vn, faces, (hull[0], hull[3]))

    def save(im, which, quality, most=1024):
        (im if im.width <= most else im.resize((most, most), Image.LANCZOS)).save(MODELS / f"{key}_{which}.webp", quality=quality, method=6)
    maps = {w: Image.open(folder / f"{key}_{w}.png").convert("RGB") for w in ("color", "normal", "ao", "rough", "metal")}
    save(maps["color"], "color", 84, 2048)               # finer: words are painted there
    save(maps["normal"], "normal", 88)
    save(Image.merge("RGB", [maps[w].getchannel(0) for w in ("ao", "rough", "metal")]), "orm", 86)
    sheet = Image.open(project / ".forge" / f"{key}.png").convert("RGB")
    cell = sheet.width // 3
    sheet.crop((0, 0, cell, cell)).save(PICTURES / f"{key}.webp", quality=84)
    recipes = [p for folder in (HERE / "recipes", FORGE / "recipes") for p in folder.glob("*.py") if key == p.stem or key.startswith(p.stem + "_")]
    lines = sum(bool(x.strip()) for x in max(recipes, key=lambda p: len(p.stem)).read_text(encoding="utf-8").splitlines())
    y, z, x = (int(d * 100 + .5) for d in np.ptp(v, 0))
    return dict(tris=len(faces), size=f"{x} × {y} × {z}", lines=lines)


def corners(v, faces, angle=38):
    """Triangles with their own points, and normals smoothed where the surface turns less than `angle`."""
    t = v[faces]
    flat = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    unit = flat / np.maximum(np.linalg.norm(flat, axis=1), 1e-12)[:, None]
    around = [[] for _ in v]
    for i, f in enumerate(faces):
        for c in f:
            around[c].append(i)
    n = np.array([flat[near := np.array(around[c])][unit[near] @ unit[i] > np.cos(np.radians(angle))].sum(0) for i, f in enumerate(faces) for c in f])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    both, index = np.unique(np.c_[t.reshape(-1, 3).round(6), n.round(3)], axis=0, return_inverse=True)
    return both[:, :3], both[:, 3:], index.reshape(-1, 3)


def pump(project):
    """The parts are found again in the finished model: each separate piece of it lies on one solid of the recipe."""
    import bpy
    from mathutils.bvhtree import BVHTree
    sys.path.insert(0, str(FORGE))
    import common
    import kit
    recipe = common.load(FORGE / "recipes" / "water_pump.py")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    k = kit.Kit(1)
    recipe.make(k)
    trees = [BVHTree.FromPolygons([v.co for v in p["solid"].me.vertices], [tuple(f.vertices) for f in p["solid"].me.polygons]) for p in k.parts]
    folder = next((project / "Assets").rglob("water_pump.obj")).parent
    v, vt, vn, faces = read(folder / "water_pump.obj")
    _, same = np.unique(v.round(4), axis=0, return_inverse=True)
    root = np.arange(same.max() + 1)

    def top(i):
        while root[i] != i:
            i = root[i]
        return i
    for a, b, c in same[faces]:
        root[top(b)] = root[top(c)] = top(a)
    shell = np.array([top(i) for i in same[faces[:, 0]]])
    middle = v[faces].mean(1)[:, [2, 0, 1]]               # back to the recipe's axes
    groups = {}
    for one in np.unique(shell):
        mine = np.flatnonzero(shell == one)
        far = [np.median([t.find_nearest(middle[i])[3] for i in mine[:60]]) for t in trees]
        name = k.parts[int(np.argmin(far))]["name"]
        groups.setdefault((name, one) if name in ("pebbles", "nuts", "fork") else (name, 0), []).append(mine)
    order, said, at = [], [], 0
    for (name, _), mine in sorted(groups.items(), key=lambda g: g[0][0]):
        mine = np.concatenate(mine)
        said.append([name, at * 3, len(mine) * 3])
        order.append(mine)
        at += len(mine)
    hull = read(folder / "water_pump_col.obj")
    pack("water_pump", v, vt, vn, faces[np.concatenate(order)], (hull[0], hull[3]))
    (MODELS / "water_pump_parts.json").write_text(json.dumps(said), encoding="utf-8")
    print(len(said), "pieces:", sorted({s[0] for s in said}))

    def save(name, solid):
        me = solid.me
        me.calc_loop_triangles()
        p, n, f = corners(np.array([[q.co[a] for a in (1, 2, 0)] for q in me.vertices]), np.array([t.vertices[:] for t in me.loop_triangles]))
        pack(name, p, np.zeros((len(p), 2)), n, f)
    save("p_slab", kit.Kit(1).box(.50, .50, .12).bevel(.012, 2).grid(.06).noise(.003, .12, seed=2))      # whole: the finished one has no face under the foot
    # the same shapes as in the recipe, kept apart, then joined with a round that grows
    f = kit.Kit(1)
    foot = f.outline(f.rect2d(.28, .28, r=.05), .03, at=(0, 0, .13), plane="xy")
    column = f.lathe([(.052, .13), (.052, .80), (.075, .83), (.075, 1.045)], 32)
    spout = f.tube([(0, 0, .90), (.20, 0, .90), (.262, 0, .80)], .034, 20, bend=.06)
    for name, solid in (("p_foot", foot), ("p_column", column), ("p_spout", spout),
                        ("p_bore", f.tube([(.12, 0, .90), (.20, 0, .90), (.275, 0, .779)], .026, 16, bend=.06))):
        save(name, solid)
    for i, r in enumerate((.008, .014, .020, .026, .032)):
        save(f"p_blend{i}", column.copy().smooth_add(foot, r=r * 1.1, tris=2600).smooth_add(spout, r=r * .95, tris=3400))


def steps():
    import bpy
    sys.path.insert(0, str(FORGE))
    import kit
    bpy.ops.wm.read_factory_settings(use_empty=True)
    f = kit.Kit(seed=1)

    def save(name, solid):
        me = solid.me
        me.calc_loop_triangles()
        p = np.array([[me.vertices[i].co[a] for a in (1, 2, 0)] for t in me.loop_triangles for i in t.vertices])
        n = np.cross(p[1::3] - p[::3], p[2::3] - p[::3])
        n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
        pack(name, p, np.zeros((len(p), 2)), np.repeat(n, 3, 0), np.arange(len(p)).reshape(-1, 3))
    hole = f.box(.2, .02, .05, at=(0, .075, .06))
    save("s1", f.box(.30, .15, .17))
    body = f.box(.30, .15, .17).bevel(.006, 2)
    save("s2", body)
    save("s3tool", hole)
    save("s3", body.cut(hole))
    save("s4", f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004))


if __name__ == "__main__":
    if sys.argv[1:] == ["--steps"]:
        steps()
    elif sys.argv[1:2] == ["--pump"] and len(sys.argv) == 3:
        pump(Path(sys.argv[2]))
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        path = MODELS / "faits.json"
        facts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        for key in sys.argv[2:]:
            facts[key] = model(Path(sys.argv[1]), key)
            print(key, facts[key])
        path.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
