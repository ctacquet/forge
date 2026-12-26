"""Turns what `make` wrote into the light files of the site: public/m (models and maps), public/img (pictures), public/m/faits.json.

  python site/data.py <s&box project> jerrycan jerrycan_rusty barrel ...     models already made there with `make`
  python site/data.py --light <s&box project> cabin_wall ...                  the same with smaller pictures, for models shown together or from afar
  python site/data.py --rig <s&box project> chest ...                        the bones, clips and moving collision of models that have some (after the line above)
  python site/data.py --steps                                                the ammo box after each line of its recipe (needs bpy)
  python site/data.py --pump <s&box project>                                 the water pump cut into its parts, and its shapes before they are joined (needs bpy)
"""
import base64
import json
import re
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FORGE = HERE.parent
INCH = 39.37                    # .dmx files are in inches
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


def worn(path, key):
    """Which material each triangle of an .obj wears: "" the main one, else "glass" or "leaves"."""
    said, now = [], ""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        kind, *w = line.split() or [""]
        if kind == "usemtl":
            now = next((k for k in ("glass", "leaves") if w[0] == f"{key}_{k}"), "")
        elif kind == "f":
            said += [now] * (len(w) - 2)
    return np.array(said)


def shining(folder, key):
    """How strongly the lit parts shine, as its .vmat says; nothing for a model without any."""
    if not (folder / f"{key}_glow.png").exists():
        return {}
    return dict(shines=float(re.search(r'"g_flSelfIllumBrightness"\s+"([\d.]+)"', (folder / f"{key}.vmat").read_text(encoding="utf-8"))[1]))


def pack(name, v, vt, vn, faces, hull=None, **more):
    """The format viewer.js reads: a head of 32 bytes, 16 bytes per point, the triangles, then the collision as bare points. more: said beside it, in clear."""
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
    (MODELS / f"{name}.json").write_text(json.dumps(dict(**more, data=data)), encoding="utf-8")


def model(project, key, light=False):
    """Writes a model, its maps and its picture; returns the figures shown on the site."""
    folder = next((project / "Assets").rglob(f"{key}.obj")).parent
    v, vt, vn, faces = read(folder / f"{key}.obj")
    hull = read(folder / f"{key}_col.obj")
    wear = worn(folder / f"{key}.obj", key)
    kinds = [k for k in ("", "leaves", "glass") if (wear == k).any()]
    more = shining(folder, key)
    if kinds != [""]:                                    # the triangles of each material together, and how many corners each has
        faces = np.concatenate([faces[wear == k] for k in kinds])
        more["wears"] = [[k, int((wear == k).sum()) * 3] for k in kinds]
    pack(key, v, vt, vn, faces, (hull[0], hull[3]), **more)

    def save(im, which, quality, most=1024):
        most = most // 2 if light else most
        (im if im.width <= most else im.resize((most, most), Image.LANCZOS)).save(MODELS / f"{key}_{which}.webp", quality=quality, method=6)
    maps = {w: Image.open(folder / f"{key}_{w}.png").convert("RGB") for w in ("color", "normal", "ao", "rough", "metal")}
    save(maps["color"], "color", 84, 2048)               # finer: words are painted there
    save(maps["normal"], "normal", 88)
    save(Image.merge("RGB", [maps[w].getchannel(0) for w in ("ao", "rough", "metal")]), "orm", 86)
    if "shines" in more:
        save(Image.open(folder / f"{key}_glow.png").convert("RGB"), "glow", 86)
    if "leaves" in kinds:
        cards = Image.open(folder / f"{key}_leaves_color.png").convert("RGB")
        cards.putalpha(Image.open(folder / f"{key}_leaves_mask.png").convert("L"))
        cards.resize((1024, 1024), Image.LANCZOS).save(MODELS / f"{key}_leaves.webp", quality=84, method=6, exact=True)
    if (PICTURES / f"{key}.webp").exists():              # the ones shown before the 3D; newer models show their picture without background (cutouts.mjs)
        sheet = Image.open(project / ".forge" / f"{key}.png").convert("RGB")
        cell = sheet.width // 3
        sheet.crop((0, 0, cell, cell)).save(PICTURES / f"{key}.webp", quality=84)
    recipes = [p for folder in (HERE / "recipes", FORGE / "recipes") for p in folder.glob("*.py") if key == p.stem or key.startswith(p.stem + "_")]
    lines = sum(bool(x.strip()) for x in max(recipes, key=lambda p: len(p.stem)).read_text(encoding="utf-8").splitlines())
    y, z, x = (int(d * 100 + .5) for d in np.ptp(v, 0))
    return dict(tris=len(faces), size=f"{x} × {y} × {z}", lines=lines)


def dmx(path):
    """The elements of a binary .dmx as dmx.py writes it: [{"kind", "name", attribute: value}]; an element inside another is its number."""
    b, at = Path(path).read_bytes(), 0
    at = b.index(b"\0") + 1

    def take(form):
        nonlocal at
        got = struct.unpack_from("<" + form, b, at)
        at += struct.calcsize("<" + form)
        return got if len(got) > 1 else got[0]

    def text():
        nonlocal at
        end = b.index(b"\0", at)
        got, at = b[at:end].decode(), end + 1
        return got
    forms = {1: "i", 2: "i", 3: "f", 4: "?", 7: "i", 8: "4B", 9: "2f", 10: "3f", 11: "4f", 12: "3f", 13: "4f"}

    def one(kind, listed=False):
        nonlocal at
        if kind == 5:
            return text() if listed else words[take("i")]
        if kind == 6:
            size = take("i")
            at += size
            return b[at - size:at]
        return take(forms[kind])
    take("i")
    words = [text() for _ in range(take("i"))]
    made = []
    for _ in range(take("i")):
        kind, name = take("ii")
        at += 16
        made.append(dict(kind=words[kind], name=words[name]))
    for e in made:
        for _ in range(take("i")):
            word, kind = take("iB")
            e[words[word]] = [one(kind - 32, True) for _ in range(take("i"))] if kind > 32 else one(kind)
    return made


def rigged(project, key):
    """Writes <key>.json again, from the mesh s&box reads, and <key>_rig.json: bones, who pulls each point, clips, the collision of each bone."""
    folder = next((project / "Assets").rglob(f"{key}.skel")).parent
    turn = [1, 2, 0]                                     # from x forward, z up to the site's z forward, y up

    def mesh(name):
        """Packs the mesh of a .dmx; returns its elements, and the bones and weights of each point as text."""
        all_ = dmx(folder / f"{name}.dmx")
        data = next(e for e in all_ if e["kind"] == "DmeVertexData")
        v, n, uv = (np.array(data[w + "$0"], float) for w in ("position", "normal", "texcoord"))
        faces = np.array(next(e for e in all_ if e["kind"] == "DmeFaceSet")["faces"]).reshape(-1, 4)[:, :3]
        pack(name, v[:, turn] / INCH, uv, n[:, turn], faces, **(shining(folder, key) if name == key else {}))
        who = np.maximum(np.array(data["blendindices$0"]) - 1, 0).astype(np.uint8)
        much = np.round(np.array(data["blendweights$0"]) * 255).astype(np.uint8)
        return all_, dict(who=base64.b64encode(who.tobytes()).decode(), much=base64.b64encode(much.tobytes()).decode())
    all_, pulls = mesh(key)
    joints = [e for e in all_ if e["kind"] == "DmeJoint"]
    names = [j["name"] for j in joints]
    up = {names.index(all_[c]["name"]): i for i, j in enumerate(joints) for c in j["children"]}
    bones = [dict(name=n, up=up.get(i, -1), at=[round(all_[j["transform"]]["position"][a] / INCH, 5) for a in turn]) for i, (n, j) in enumerate(zip(names, joints))]
    hair = None
    if (folder / f"{key}_hair.dmx").exists():
        hair = mesh(f"{key}_hair")[1]
        cards = Image.open(folder / f"{key}_hair_color.png").convert("RGB")
        cards.putalpha(Image.open(folder / f"{key}_hair_mask.png").convert("L"))
        cards.save(MODELS / f"{key}_hair.webp", quality=84, method=6, exact=True)
    clips = {}
    for path in sorted(folder.glob(f"{key}_*.anim")):
        if re.search(r"_(walk|run)_(back|front|right)|_(run_left|air)$", path.stem):
            continue                                     # a character steps in eight directions: the site shows forward, and one side
        moves = dmx(path.with_suffix(".dmx"))
        clip = next(e for e in moves if e["kind"] == "DmeChannelsClip")
        tracks = {}
        for c in (moves[i] for i in clip["channels"]):
            layer = moves[moves[c["log"]]["layers"][0]]
            what, values = c["toAttribute"], np.array(layer["values"], float)
            if np.ptp(values, 0).max() < 1e-5 and what == "position":
                continue
            values = values[:, turn] / INCH if what == "position" else values[:, [*turn, 3]]
            tracks.setdefault(moves[c["toElement"]]["name"], {})[what] = values.round(5).ravel().tolist()
        times = layer["times"]
        clips[path.stem[len(key) + 1:]] = dict(times=[round(t / 10000, 4) for t in times], bones=tracks)
    solids = {}
    for b in names:
        if (path := folder / f"{key}_col_{b}.obj").exists():
            hull = read(path)
            solids[b] = (hull[0][hull[3]] / INCH).round(4).ravel().tolist()
    said = dict(bones=bones, **pulls, hair=hair, clips=clips, solids=solids)
    (MODELS / f"{key}_rig.json").write_text(json.dumps(said, separators=(",", ":")), encoding="utf-8")
    print(key, names, {n: c["times"][-1] for n, c in clips.items()})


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
    elif sys.argv[1:2] == ["--rig"] and len(sys.argv) > 3:
        for key in sys.argv[3:]:
            rigged(Path(sys.argv[2]), key)
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        path = MODELS / "faits.json"
        facts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        light = sys.argv[1] == "--light"
        project, *keys = sys.argv[2 if light else 1:]
        for key in keys:
            facts[key] = model(Path(project), key, light)
            print(key, facts[key])
        path.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
