"""Reads a finished model of s&box from its own files, for `render`: .vmdl, .vmat, .obj and .dmx, made by Forge sbox or not. Plain Python, no Blender.

Everything comes back in metres, x forward, z up. Only what a player sees up close: the nearest version, the first choice of each body group that draws something.
"""
import json
import re
import struct
from pathlib import Path

import numpy as np

import page

INCH = 39.37
TOKEN = re.compile(r'\s+|//[^\n]*|<!--.*?-->|/\*.*?\*/|(?P<mark>[{}\[\],=])|"(?P<text>(?:[^"\\]|\\.)*)"|(?P<word>[^\s{}\[\],="]+)', re.S)


class AssetError(Exception):
    pass


def kv3(text):
    """A KeyValues3 text, as dictionaries and lists."""
    words = [(m.lastgroup, m[m.lastgroup]) for m in TOKEN.finditer(text) if m.lastgroup]
    at = 0

    def take(mark=None):
        nonlocal at
        if at == len(words) or mark and words[at] != ("mark", mark):
            raise AssetError(f"expected {mark or 'a value'}" + (f", found {words[at][1]}" if at < len(words) else " before the end"))
        at += 1
        return words[at - 1]

    def value():
        kind, said = take()
        if kind == "text":
            return said
        if said == "{":
            made = {}
            while words[at:at + 1] != [("mark", "}")]:
                name = take()[1]
                take("=")
                made[name] = value()
                if words[at:at + 1] == [("mark", ",")]:
                    take()
            take("}")
            return made
        if said == "[":
            made = []
            while words[at:at + 1] != [("mark", "]")]:
                made.append(value())
                if words[at:at + 1] == [("mark", ",")]:
                    take()
            take("]")
            return made
        if said in ("true", "false", "null"):
            return {"true": True, "false": False, "null": None}[said]
        try:
            return float(said)
        except ValueError:                               # resource:"a.vmat" and the like: the text follows
            return value() if said.endswith(":") else said
    return value()


def nodes(tree, kind):
    """Every node of a class, wherever it is."""
    if isinstance(tree, dict):
        if tree.get("_class") == kind:
            yield tree
        tree = list(tree.values())
    if isinstance(tree, list):
        for t in tree:
            yield from nodes(t, kind)


def paint(path, assets):
    """What a .vmat says, for a renderer: (its settings, the pictures that are missing)."""
    said = dict(re.findall(r'^\s*"?([\w.]+)"?\s+"([^"]*)"', Path(path).read_text(encoding="utf-8", errors="replace"), re.M))
    lost = []

    def numbers(name, other):
        got = [float(x) for x in re.findall(r"-?\d+\.?\d*(?:e-?\d+)?", said.get(name, ""))]
        return (got * 3 if len(got) == 1 and other and len(other) == 3 else got) or other

    def picture(name):
        """A file, four numbers, or None."""
        what = said.get(name, "")
        if not what or what.startswith("["):
            return numbers(name, None)
        if (assets / what).is_file():
            return str(assets / what)
        if not what.startswith("materials/default/"):    # those of the engine say nothing
            lost.append(what)
        return None

    def on(name):
        return numbers(name, [0])[0] > 0
    shader = Path(said.get("shader", "")).stem
    made = dict(name=Path(path).stem, glass="glass" in shader, cut=on("F_ALPHA_TEST"), clear=on("F_TRANSLUCENT"), thin=on("F_TRANSMISSIVE"),
                edge=numbers("g_flAlphaTestReference", [.5])[0], tint=(numbers("g_vColorTint", None) or numbers("g_flTintColor", [1, 1, 1]))[:3], metal=numbers("g_flMetalness", [0])[0],
                maps={k: picture(f"Texture{w}") for k, w in (("color", "Color"), ("normal", "Normal"), ("rough", "Roughness"), ("metal", "Metalness"))})
    if made["cut"] or made["clear"]:
        made["maps"]["mask"] = picture("TextureTranslucency")
    if on("F_SELF_ILLUM"):
        made["maps"]["glow"] = picture("TextureSelfIllumMask")
        made.update(shines=numbers("g_flSelfIllumBrightness", [1])[0] * numbers("g_flSelfIllumScale", [1])[0], own=numbers("g_flSelfIllumAlbedoFactor", [0])[0],
                    shine=numbers("g_vSelfIllumTint", [1, 1, 1])[:3])
    return made, lost


def fans(polygons):
    return [(p[0], p[i], p[i + 1]) for p in polygons for i in range(1, len(p) - 1)]


def obj(path, scale):
    """dict(v, faces, uv, normals, wears): the last three for each triangle, uv and normals None when the file has none."""
    rows, faces, wears, names, now = {"v": [], "vt": [], "vn": []}, [], [], [], 0
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        kind, *w = line.split() or [""]
        if kind in rows:
            rows[kind].append([float(x) for x in w[:3]])
        elif kind == "usemtl":
            name = " ".join(w)
            if name not in names:
                names.append(name)
            now = names.index(name)
        elif kind == "f":
            corners = []
            for c in w:
                c = (c.split("/") + ["", ""])[:3]
                corners.append([-1 if not x else int(x) - 1 if int(x) > 0 else len(rows[k]) + int(x) for x, k in zip(c, rows)])
            new = fans([corners])
            faces += new
            wears += [now] * len(new)
    v, faces = np.array(rows["v"], float).reshape(-1, 3), np.array(faces, int).reshape(-1, 3, 3)
    turn = [2, 0, 1]                                     # ModelDoc turns (a, b, c) into (c, a, b)
    uv = np.array([r[:2] for r in rows["vt"]], float)[faces[:, :, 1]] if rows["vt"] and len(faces) and faces[:, :, 1].min() >= 0 else None
    out = np.array(rows["vn"], float)[faces[:, :, 2]][:, :, turn] if rows["vn"] and len(faces) and faces[:, :, 2].min() >= 0 else None
    return dict(v=v[:, turn] * scale / INCH, faces=faces[:, :, 0], uv=uv, normals=out, wears=np.array(wears, int), names=names or [""])


def turned(q):
    """The rotation of each quaternion (x, y, z, w)."""
    x, y, z, w = np.moveaxis(np.asarray(q, float) / np.linalg.norm(q, axis=-1, keepdims=True), -1, 0)
    return np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w), 2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1).reshape(*x.shape, 3, 3)


def joints(all_):
    """[(name, index of the parent or -1, place in the parent, turn in the parent)], parents first or not."""
    many = [i for i, e in enumerate(all_) if e["kind"] == "DmeJoint"]
    up = {c: many.index(i) for i in many for c in all_[i].get("children", ())}
    return [(all_[i]["name"], up.get(i, -1), all_[all_[i]["transform"]]["position"], all_[all_[i]["transform"]]["orientation"]) for i in many], many


def dmx(path, scale):
    """As `obj`, one for each mesh of the file, with `bones`, and `who` and `much`: the bones that pull each point."""
    try:
        all_ = page.elements(path)
        bones, many = joints(all_)
        listed = next((e["jointList"] for e in all_ if e["kind"] == "DmeModel" and "jointList" in e), many)
        number = np.array([many.index(i) if i in many else -1 for i in listed] or [-1])
        made = []
        for shape in (e for e in all_ if e["kind"] == "DmeMesh"):
            data = all_[shape["currentState"] if shape.get("currentState", -1) >= 0 else shape["bindState"]]

            def stream(word):
                name = next((n for n in (word + "$0", word) if n in data), None)
                return (np.array(data[name], float), np.array(data[name + "Indices"], int)) if name and data[name] else (None, None)
            (v, vi), (uv, ui), (out, ni) = (stream(w) for w in ("position", "texcoord", "normal"))
            if v is None:
                continue
            faces, wears, names = [], [], []
            for one in (all_[i] for i in shape["faceSets"]):
                corners, polygon = [], []
                for i in one["faces"]:
                    if i >= 0:
                        polygon.append(i)
                    else:
                        corners.append(polygon)
                        polygon = []
                new = fans(corners)
                faces += new
                wears += [len(names)] * len(new)
                names.append(all_[one["material"]].get("mtlName") or all_[one["material"]]["name"])
            faces = np.array(faces, int).reshape(-1, 3)
            if uv is not None and not data.get("flipVCoordinates", True):
                uv = np.c_[uv[:, 0], 1 - uv[:, 1]]
            piece = dict(v=v * scale / INCH, faces=vi[faces], uv=None if uv is None else uv[ui[faces]], normals=None if out is None else out[ni[faces]],
                         wears=np.array(wears, int), names=names, bones=[])
            pulls = next((n for n in ("blendweights$0", "blendweights") if data.get(n)), None)
            if pulls and bones:
                much = np.array(data[pulls], float).reshape(len(v), -1)
                who = number[np.array(data[pulls.replace("weights", "indices")], int).reshape(len(v), -1)]
                piece.update(bones=[(n, p, (np.array(at) * scale / INCH).tolist(), list(q)) for n, p, at, q in bones], who=np.where(much > 0, who, -1), much=much)
            made.append(piece)
        return made
    except (KeyError, IndexError, ValueError, TypeError, StopIteration, UnicodeDecodeError, struct.error) as e:
        raise AssetError(f"{path} could not be read ({type(e).__name__}: {e}): only .dmx files in binary form are known") from None


def clip(path):
    """dict(times, bones={name: {"position": metres, "orientation": x y z w}}) of an animation."""
    try:
        all_ = page.elements(path)
        tracks, times = {}, np.zeros(1)
        for c in (all_[i] for i in next(e for e in all_ if e["kind"] == "DmeChannelsClip")["channels"]):
            layer = all_[all_[c["log"]]["layers"][0]]
            if c["toAttribute"] not in ("position", "orientation") or not layer["times"]:
                continue
            values, when = np.array(layer["values"], float), np.array(layer["times"]) / 10000
            times = when if len(when) > len(times) else times
            tracks.setdefault(all_[c["toElement"]]["name"], {})[c["toAttribute"]] = when, values / INCH if c["toAttribute"] == "position" else values
    except (KeyError, IndexError, ValueError, TypeError, StopIteration, UnicodeDecodeError, struct.error) as e:
        raise AssetError(f"{path} could not be read ({type(e).__name__}: {e})") from None
    for t in tracks.values():                            # all on the same instants
        for what, (when, values) in t.items():
            if what == "orientation":                    # the short way round from one to the next
                flip = np.cumprod(np.r_[1, np.where((values[1:] * values[:-1]).sum(1) < 0, -1, 1)])
                values = values * flip[:, None]
            t[what] = np.stack([np.interp(times, when, values[:, i]) for i in range(values.shape[1])], 1)
    return dict(times=times - times[0], bones=tracks)


def lamps(path):
    """[(place in metres, colour)] of the lights in the prefab that Forge sbox writes beside a model that shines."""
    try:
        root = json.loads(Path(path).with_suffix(".prefab").read_text(encoding="utf-8"))["RootObject"]
        return [([float(v) / INCH for v in child["Position"].split(",")], [float(v) for v in c["LightColor"].split(",")[:3]])
                for child in root.get("Children") or [] for c in child.get("Components") or [] if c.get("__type") == "Sandbox.PointLight"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return []


def model(path, assets, skin=None):
    """dict(pieces, clips={name: (file of the animation, whether it loops or None)}, skins, lost) of a .vmdl. Each piece has `paints`, one for each of its `names`, or None."""
    path = Path(path)
    try:
        tree = kv3(path.read_text(encoding="utf-8", errors="replace"))
    except AssetError as e:
        raise AssetError(f"{path}: {e}") from None
    files = list(nodes(tree, "RenderMeshFile"))
    if not files:
        raise AssetError(f"{path} has no mesh of its own")
    groups = sorted(nodes(tree, "LODGroup"), key=lambda g: g.get("switch_threshold", 0))
    if groups and groups[0].get("meshes"):
        files = [f for f in files if f.get("name") in groups[0]["meshes"] or not any(f.get("name") in g.get("meshes", ()) for g in groups)]
    hidden = set()
    for group in nodes(tree, "BodyGroup"):
        choices = [set(c.get("meshes", ())) for c in nodes(group.get("children", []), "BodyGroupChoice")]
        shown = next((c for c in choices if c), set())   # hair and beards begin with "off"
        hidden |= set().union(*choices) - shown
    files = [f for f in files if f.get("name") not in hidden]
    skins = {g.get("name", ""): g for g in nodes(tree, "MaterialGroup")}
    if skin and skin not in skins:
        raise AssetError(f"{path.stem} has no skin {skin}: {', '.join(skins) or 'it has only one'}")

    def bare(name):
        return Path(name.replace("\\", "/")).name.lower().removesuffix(".vmat")
    first = next(nodes(tree, "DefaultMaterialGroup"), {})
    swaps = {bare(r["from"]): r["to"] for r in first.get("remaps", [])}
    more = {bare(r["from"]): r["to"] for r in skins[skin].get("remaps", [])} if skin else {}
    every = first.get("global_default_material") if first.get("use_global_default") else None
    pieces, lost, known = [], [], {}
    for f in files:
        source, scale = assets / f["filename"], f.get("import_scale", 1.0)
        if not source.is_file():
            raise AssetError(f"{path.stem}: {source} is missing")
        kind = source.suffix.lower()
        if kind not in (".obj", ".dmx"):
            raise AssetError(f"{path.stem} is drawn from a {kind} file: give that file itself to `render`")
        new = [obj(source, scale)] if kind == ".obj" else dmx(source, scale)
        for p in new:
            p["paints"] = []
            for name in p["names"]:
                to = swaps.get(bare(name), every or name)
                to = more.get(bare(to), more.get(bare(name), to))
                if to not in known:
                    known[to], gone = paint(assets / to, assets) if (assets / to).is_file() else (None, [to] if to else [])
                    lost += gone
                p["paints"].append(known[to])
        pieces += [p for p in new if len(p["faces"])]
    clips = {}
    for a in nodes(tree, "AnimFile"):
        clips[a["name"]] = assets / a["source_filename"], a.get("looping")
    for file in sorted(path.parent.glob(f"{path.stem}_*.anim")):      # AnimGraph 2: beside the model
        if file.with_suffix(".dmx").is_file():
            clips.setdefault(file.stem[len(path.stem) + 1:], (file.with_suffix(".dmx"), None))
    return dict(pieces=pieces, clips=clips, skins=list(skins), lost=list(dict.fromkeys(lost)))
