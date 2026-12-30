"""`--page`: the model as one .html file, to turn round in any browser, offline: shape, textures, collision and clips (no Blender needed).

It is written from what `look` or `make` just wrote. The viewer is web/page.html, with three.js (MIT) inside: nothing is fetched, nothing is sent.
"""
import base64
import io
import json
import re
import struct
from pathlib import Path

import numpy as np
from PIL import Image

WEB = Path(__file__).resolve().parent / "web"
INCH = 39.37                    # .dmx files are in inches, and the collision of each bone
TURN = [1, 2, 0]                # from x forward, z up to z forward, y up: what an .obj of Forge sbox already is


def text64(data):
    return base64.b64encode(data).decode()


def numbers(values, kind):
    return text64(np.ascontiguousarray(values, kind).tobytes())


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
    """Which material each triangle of an .obj wears: "" the main one, else "glass", "leaves" or "cut" (wood shares the picture of the main one)."""
    said, now = [], ""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        kind, *w = line.split() or [""]
        if kind == "usemtl":
            now = next((k for k in ("glass", "leaves", "cut") if w[0] == f"{key}_{k}"), "")
        elif kind == "f":
            said += [now] * (len(w) - 2)
    return np.array(said)


def elements(path):
    """What a binary .dmx written by dmx.py holds: [{"kind", "name", attribute: value}]; an element inside another is its number."""
    b = Path(path).read_bytes()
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


def mesh(v, vt, vn, faces, **more):
    return dict(at=numbers(v, "<f4"), uv=numbers(vt, "<f4"), out=numbers(vn, "<f4"), faces=numbers(faces, "<u4"), **more)


def pulls(all_):
    """The bones and weights of each point of a .dmx."""
    data = next(e for e in all_ if e["kind"] == "DmeVertexData")
    return dict(who=numbers(np.maximum(np.array(data["blendindices$0"]) - 1, 0), np.uint8), much=numbers(np.array(data["blendweights$0"]), "<f4"))


def picture(im, most, quality):
    im.thumbnail((most, most), Image.LANCZOS)
    f = io.BytesIO()
    im.save(f, "WEBP", quality=quality, method=4)
    return "data:image/webp;base64," + text64(f.getvalue())


def plain(v, faces, solids, paints):
    """Without textures: the colour of each point, that of the piece of the recipe its triangle comes from."""
    from scipy.spatial import cKDTree
    middles = np.concatenate([t.reshape(-1, 3, 3).mean(1) for t in solids])
    owner = np.repeat(np.arange(len(solids)), [len(t.reshape(-1, 3, 3)) for t in solids])
    mine = owner[cKDTree(middles[:, TURN]).query(v[faces].mean(1))[1]]
    colours = np.array([[int(c[i:i + 2], 16) for i in (0, 2, 4)] for c in paints], np.uint8)
    made = np.full((len(v), 3), 150, np.uint8)
    made[faces.ravel()] = np.repeat(colours[mine], 3, 0)
    return made


def bones(folder, key, loops):
    """The skeleton of a model, what each bone pulls and carries, its clips; None when nothing in it moves, or when the body is that of the game."""
    if not (folder / f"{key}.skel").exists():
        return None
    all_ = elements(folder / f"{key}.dmx")
    joints = [e for e in all_ if e["kind"] == "DmeJoint"]
    names = [j["name"] for j in joints]
    up = {names.index(all_[c]["name"]): i for i, j in enumerate(joints) for c in j["children"]}
    rest = {j["name"]: np.array(all_[j["transform"]]["position"], float)[TURN] / INCH for j in joints}
    clips = {}
    for path in sorted(folder.glob(f"{key}_*.anim")):
        moves = elements(path.with_suffix(".dmx"))
        tracks, times = {}, [0]
        for c in (moves[i] for i in next(e for e in moves if e["kind"] == "DmeChannelsClip")["channels"]):
            layer = moves[moves[c["log"]]["layers"][0]]
            what, values, times = c["toAttribute"], np.array(layer["values"], float), layer["times"]
            values = values[:, TURN] / INCH if what == "position" else values[:, [*TURN, 3]]
            bone = moves[c["toElement"]]["name"]
            # left out only at its rest place, where the viewer puts it by itself: a part may be held still elsewhere
            if what == "orientation" or np.abs(values - rest.get(bone, values[0])).max() > 1e-5:
                tracks.setdefault(bone, {})[what] = values.round(5).ravel().tolist()
        clips[path.stem[len(key) + 1:]] = dict(times=[round(t / 10000, 4) for t in times], loop=path.stem[len(key) + 1:] in loops, bones=tracks)
    return dict(bones=[dict(name=n, up=up.get(i, -1), at=[round(all_[j["transform"]]["position"][a] / INCH, 5) for a in TURN]) for i, (n, j) in enumerate(zip(names, joints))],
                pulls=pulls(all_), clips=clips)


def holed(folder, name, most):
    """The picture of cards, with its holes."""
    im = Image.open(folder / f"{name}_color.png").convert("RGB")
    im.putalpha(Image.open(folder / f"{name}_mask.png").convert("L"))
    return picture(im, most, 86)


def hair(folder, key):
    """The cut-out strips of an animal, their picture with its holes."""
    all_ = elements(folder / f"{key}_hair.dmx")
    data = next(e for e in all_ if e["kind"] == "DmeVertexData")
    v, n, uv = (np.array(data[w + "$0"], float) for w in ("position", "normal", "texcoord"))
    faces = np.array(next(e for e in all_ if e["kind"] == "DmeFaceSet")["faces"]).reshape(-1, 4)[:, :3]
    return mesh(v[:, TURN] / INCH, uv, n[:, TURN], faces, pulls=pulls(all_), map=holed(folder, f"{key}_hair", 1024))


def write(path, key, about, folder, textured, solids, paints, loops=()):
    """solids, paints: the triangles of each piece of the recipe and its colour, for a model without textures; loops: the clips that never stop. Returns the size of the page in bytes."""
    v, vt, vn, faces = read(folder / f"{key}.obj")
    wear = worn(folder / f"{key}.obj", key)
    kinds = [k for k in ("", "leaves", "cut", "glass") if (wear == k).any()]
    faces = np.concatenate([faces[wear == k] for k in kinds])
    rig = bones(folder, key, loops)
    said = dict(name=key, about=about or "", tris=len(faces), size=[round(float(s), 3) for s in np.ptp(v, 0)[[2, 0, 1]]], mesh=mesh(v, vt, vn, faces), rig=rig, hulls={}, wears=[(k, int((wear == k).sum()) * 3) for k in kinds])
    if "leaves" in kinds:
        said["leaves"] = holed(folder, f"{key}_leaves", 1024)
    if textured:
        if "cut" in kinds:
            said["cut"] = holed(folder, key, 2048)
        maps = {w: Image.open(folder / f"{key}_{w}.png").convert("RGB") for w in ("color", "normal", "ao", "rough", "metal") if (folder / f"{key}_{w}.png").exists()}
        black = Image.new("L", maps["ao"].size)
        orm = Image.merge("RGB", [maps[w].getchannel(0) if w in maps else black for w in ("ao", "rough", "metal")])
        said["maps"] = dict(color=picture(maps["color"], 2048, 84), normal=picture(maps["normal"], 1024, 88), orm=picture(orm, 1024, 86))
        if (folder / f"{key}_glow.png").exists():
            said["maps"]["glow"] = picture(Image.open(folder / f"{key}_glow.png").convert("RGB"), 1024, 88)
            said["shines"] = float(re.search(r'"g_flSelfIllumBrightness"\s+"([\d.]+)"', (folder / f"{key}.vmat").read_text(encoding="utf-8"))[1])
    else:
        said["mesh"]["colour"] = numbers(plain(v, faces, solids, paints), np.uint8)
    if rig and (folder / f"{key}_hair.dmx").exists() and (folder / f"{key}_hair_mask.png").exists():
        said["hair"] = hair(folder, key)
    held = {b["name"]: folder / f"{key}_col_{b['name']}.obj" for b in rig["bones"]} if rig else {"": folder / f"{key}_col.obj"}
    for bone, file in held.items():
        if file.exists():
            p, _, _, f = read(file)
            said["hulls"][bone] = numbers(p[f] / (INCH if rig else 1), "<f4")

    def module(name, *swaps):
        text = (WEB / name).read_text(encoding="utf-8")
        for a, b in swaps:
            text = text.replace(a, b)
        return "data:text/javascript;base64," + text64(text.encode())
    imports = {"three-core": module("three.core.min.js"), "three": module("three.module.min.js", ("./three.core.min.js", "three-core")),
               "orbit": module("OrbitControls.js"), "room": module("RoomEnvironment.js")}
    text = (WEB / "page.html").read_text(encoding="utf-8")
    for blank, value in (("__TITLE__", key), ("__IMPORTS__", json.dumps(dict(imports=imports))), ("__MODEL__", json.dumps(said, separators=(",", ":")).replace("<", "\\u003c"))):
        text = text.replace(blank, value)
    Path(path).write_text(text, encoding="utf-8", newline="\n")
    return len(text.encode())
