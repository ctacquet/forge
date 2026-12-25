"""Turns what `make` wrote into the light files of the site: public/m (models and maps), public/img (pictures), public/m/faits.json.

  python site/data.py <s&box project> jerrycan jerrycan_rusty barrel ...     models already made there with `make`
  python site/data.py --steps                                                the ammo box after each line of its recipe (needs bpy)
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
    elif len(sys.argv) < 3:
        sys.exit(__doc__)
    else:
        path = MODELS / "faits.json"
        facts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        for key in sys.argv[2:]:
            facts[key] = model(Path(sys.argv[1]), key)
            print(key, facts[key])
        path.write_text(json.dumps(facts, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
