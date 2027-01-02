"""Scenes: from a short recipe (scenes/*.py) to a .scene s&box opens and plays, with its ground, its grass and its weather. No Blender needed.

`scene(s)` gets a Scene: metres, x forward, y left, z up, degrees. Heights are above the ground, so nothing floats or sinks on a slope.
The models have to be made first (`make`): a scene only names them.
"""
import datetime
import itertools
import json
import math
import re
import shutil
import struct
import tempfile
import uuid
import zlib
from pathlib import Path

import numpy as np

import audit
import common
import dmx
import hair
import lod
import wild
from common import HERE
from rig import INCH

SPACE = uuid.UUID("3f0c5f0e-7a53-4b0c-8a4e-0f6b7f0c2d19")
SKIES = {"day": "materials/skybox/skybox_day_01.vmat", "overcast": "materials/skybox/skybox_overcast_01.vmat", "sunrise": "materials/skybox/skybox_sunrise_01.vmat",
         "night": "materials/skybox/skybox_dark_01.vmat"}
# sky: (the sun's colour and strength, its height, its way, the light from the sky, how far one sees in metres, how much the camera opens)
# sunrise was set by eye in s&box (its sun is where the sky paints it); the three others are not seen there yet
LIGHTS = {"day": ("fff1dc", 1.0, 48, 140, 400, 0), "overcast": ("c9d3dc", .35, 60, 120, 160, 0), "sunrise": ("ffc793", 2.25, 14, 140, 220, 1),
          "night": ("8fa7d6", .12, 40, 200, 90, 0)}


class SceneError(Exception):
    pass


SKY = 1.5               # how bright the blue of a photographed sky is shown: they come at any exposure
LEAN = .20              # metres: how far a tuft beside a thing reaches into it


def lin(hexa):
    """0 to 1, as s&box writes colours: it takes them as sRGB."""
    return [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def spin(yaw=0.0, pitch=0.0, roll=0.0):
    """The quaternion (x, y, z, w) of s&box angles: roll about x, then pitch about y (nose down), then yaw about z."""
    (sr, cr), (sp, cp), (sy, cy) = ((math.sin(math.radians(a) / 2), math.cos(math.radians(a) / 2)) for a in (roll, pitch, yaw))
    return sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy


def said(v):
    return ",".join(f"{x + 0:.6g}" for x in v)


def sown(lots, name):
    """What the brush of s&box writes beside a scene for thousands of plants drawn in batches, without an object each: (the bytes of the .scene_d, the name of its only part).
    lots: {model: rows of place in inches, quaternion, size}."""
    body = struct.pack("<2i", 2, len(lots))
    row = np.dtype([("v", "<f4", 8), ("solid", "u1")])
    for model, some in lots.items():
        rows = np.zeros(len(some), row)
        rows["v"] = some
        body += struct.pack("<i", len(model.encode())) + model.encode() + struct.pack("<i", len(rows)) + rows.tobytes()
    part = uuid.uuid5(uuid.NAMESPACE_URL, f"{name}/{zlib.crc32(body)}")
    return struct.pack("<2i", 1, 1) + part.bytes_le + struct.pack("<iqi", 2, 40, len(body)) + body, str(part)


def clouds(n, waves, seed, fall=1.6):
    """n x n noise that repeats without a seam, from 0 to 1. waves: (fewest, most) of them across it."""
    r = np.random.default_rng(seed)
    f = np.hypot(*np.meshgrid(np.fft.fftfreq(n) * n, np.fft.rfftfreq(n) * n, indexing="ij"))
    keep = np.where((f >= waves[0]) & (f <= waves[1]), 1 / np.maximum(f, 1) ** fall, 0)
    out = np.fft.irfft2(np.fft.rfft2(r.normal(size=(n, n))) * keep, s=(n, n))
    order = out.std()
    return np.clip(out / (4 * order) + .5, 0, 1)


class Ground:
    """Hills made of long waves, flattened where asked, rising at the edge so that the end of the world is not seen."""

    def __init__(self, size, hills, rim, flat, seed, paths=(), path_wide=1.6):
        self.size, self.hills, self.rim, self.flat = size, hills, rim, list(flat)
        self.paths, self.path_wide = [wild.rounded(p) for p in paths], path_wide
        if paths:                                            # how far the nearest path is, every 20 cm: it is asked for thousands of times
            at = np.linspace(-size / 2, size / 2, round(size / .2) + 1)
            self.far = wild.away(*np.meshgrid(at, at, indexing="ij"), self.paths)
        r = np.random.default_rng(seed)
        self.waves = [(r.uniform(.6, 1) / k, *(np.array([math.cos(a), math.sin(a)]) * 2 * math.pi * k / 26), r.uniform(0, 6.3))
                      for k in (1, 1.6, 2.7, 4.1) for a in r.uniform(0, 2 * math.pi, 2)]

    def rough(self, x, y):
        z = sum(a * np.sin(kx * x + ky * y + p) for a, kx, ky, p in self.waves)
        return self.hills * z / 2.4

    def edge(self, x, y):
        """Metres to the edge of a path, whose width changes as one goes: below 0 on it."""
        return self.off(x, y) - self.path_wide * .6 * (.55 + .9 * wild.noise(x, y, 8, 76))

    def off(self, x, y):
        """Metres to the nearest path."""
        return wild.between(self.far, self.size, x, y) if self.paths else np.full(np.shape(x), 1e9)

    def lived(self, x, y, rough):
        """How much the ground is worn by those who stay there, 0 to 1."""
        return np.max([np.zeros(np.shape(x)), *(wild.smooth(1.1 - np.hypot(x - fx, y - fy) / max(radius, 1) + rough * .6) for fx, fy, radius in self.flat)], axis=0)

    def height(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        z = self.rough(x, y)
        for i, (fx, fy, radius) in enumerate(self.flat):
            away, band = np.maximum(np.hypot(x - fx, y - fy) - radius, 0), max(radius, 3)
            for ox, oy, other in self.flat[:i]:              # its slope stops at the edge of those already level, unless they overlap
                if math.hypot(fx - ox, fy - oy) >= radius + other:
                    band = np.minimum(band, np.maximum(away + np.maximum(np.hypot(x - ox, y - oy) - other, 0), 1e-9))
            k = np.clip(away / band, 0, 1)
            z = self.rough(fx, fy) + (z - self.rough(fx, fy)) * k * k * (3 - 2 * k)
        out = np.clip((np.hypot(x, y) / (self.size / 2) - .62) / .38, 0, 1)
        z = z + self.rim * out * out * (3 - 2 * out)
        if self.paths:                                       # feet have worn it a little below the rest
            z = z - .09 * wild.smooth(1.25 - self.off(x, y) / (self.path_wide * .7))
        return z


class Scene:
    def __init__(self, project, name):
        self.project, self.name = project, name
        self.base = f"models/scenes/{name}"
        self.objects, self.files, self.count, self.land = [], {}, 0, None
        self.missing, self.sky_said, self.seen, self.wet = [], None, False, 0.0
        self.placed, self.cleared, self.stood, self.trodden = [], [], {}, []
        self.country, self.photos, self.lots, self.turf = None, {}, {}, None
        self.kept = None                                     # the copy of a scene changed by hand, when `write` replaces one

    # ---- the pieces of the file
    def id(self, what=""):
        self.count += 1
        return str(uuid.uuid5(SPACE, f"{self.name} {self.count} {what}"))

    def part(self, kind, **values):
        return {"__type": f"Sandbox.{kind}", "__guid": self.id(kind), "__enabled": True, **values}

    def add(self, name, at, *parts, turn=(0, 0, 0, 1), scale=1.0, tags="", children=()):
        """at: metres, already with the height of the ground."""
        self.objects.append({"__guid": self.id(name), "__version": 2, "Flags": 0, "Name": name, "Position": said(np.array(at, float) * INCH), "Rotation": said(turn),
                             "Scale": said([scale] * 3), "Tags": tags, "Enabled": True, "NetworkMode": 2, "Components": list(parts), "Children": list(children)})
        return self.objects[-1]

    def trod(self, x, y, rough):
        """How bare feet have left the ground round what is put with `worn`, 0 to 1."""
        return np.max([np.zeros(np.shape(x)), *(wild.smooth((radius - np.hypot(x - px, y - py)) / (.45 * radius) + .5 + rough * .9) for px, py, radius in self.trodden)], axis=0)

    def height(self, x, y):
        return float(self.land.height(x, y)) if self.land else 0.0

    # ---- what a recipe says
    def ground(self, size=60, hills=.8, rim=5.0, flat=(), grass="575c36", dirt="5d4c37", bare=.35, seed=1, photos=None, paths=(), path_wide=1.6):
        """A piece of country, `size` metres across. hills: how high; rim: how much it rises at the edge; flat: [(x, y, radius)] kept level;
        bare: how much of it is earth, from 0 to 1.
        photos: surfaces brought by `fetch`, instead of the painted one: dict(open="leafy_grass", shade=, path=, rock=), for the open ground, under the trees, on the paths and on what is steep; (name, "9a8f7c") darkens one;
        paths: [[(x, y), ...]], worn into the ground, where nothing grows; path_wide: metres."""
        if self.land:
            raise SceneError("one ground per scene")
        self.land = Ground(size, hills, rim, flat, seed, paths, path_wide)
        self.photos = dict(photos or {})
        n = max(24, min(220, round(size / (.4 if photos or paths else .5))))
        xs = np.linspace(-size / 2, size / 2, n + 1)
        x, y = (a.ravel() for a in np.meshgrid(xs, xs, indexing="ij"))
        z = self.land.height(x, y)
        d = .05
        up = np.stack([self.land.height(x - d, y) - self.land.height(x + d, y), self.land.height(x, y - d) - self.land.height(x, y + d), np.full(len(x), 2 * d)], 1)
        up /= np.linalg.norm(up, axis=1)[:, None]
        i = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel()
        faces = np.concatenate([np.stack([i, i + n + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + 1], 1)]) + 1
        text = [f"# ground of {self.name}, made by Forge sbox\n"]
        text += [f"v {b:.4f} {c:.4f} {a:.4f}\n" for a, b, c in zip(x, y, z)]
        solid = "".join(text) + "usemtl collision\n" + "".join(f"f {a} {b} {c}\n" for a, b, c in faces)
        text += [f"vt {a / 8:.4f} {b / 8:.4f}\n" for a, b in zip(x, y)] + [f"vn {b:.4f} {c:.4f} {a:.4f}\n" for a, b, c in up]
        text += ["usemtl ground\n"] + [f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}\n" for a, b, c in faces]
        self.files["ground.obj"], self.files["ground_col.obj"] = "".join(text), solid
        if photos:
            self.layers(x, y, z, up, faces - 1)
        self.painted = grass, dirt, bare, seed                    # at the end: rain may still come, and wet it
        # as any fixed model of Forge, but always whole: fewer triangles far away would leave things in the air
        model = (HERE / "templates" / "model.vmdl").read_text(encoding="utf-8")
        if photos:
            model = model.replace("${key}.obj", "${key}.dmx").replace("import_scale = 39.37", "import_scale = 1.0", 1)            # the collision stays an .obj, in metres
        self.fill("ground.vmdl", model, key="ground", surface="grass", lods="")
        if not photos:
            self.fill("ground.vmat", (HERE / "templates" / "complex.vmat").read_text(encoding="utf-8"), key="ground")
        model = f"{self.base}/ground.vmdl"
        self.add("Ground", (0, 0, 0), self.part("ModelRenderer", Model=model), self.part("ModelCollider", Model=model, Static=True), tags="solid")

    def photographed(self, name):
        """The folder of something that `fetch` brought, and what its source.json says."""
        folder = self.project.ref / name
        if not (folder / "source.json").exists():
            raise SceneError(f"{name} is not in {self.project.ref}: `fetch {name}` brings it")
        return folder, json.loads((folder / "source.json").read_text(encoding="utf-8"))

    def layers(self, x, y, z, up, faces):
        """What the ground wears when it is photographed. How much of each is known at the end, once the trees are planted."""
        said, order = [], [w for w in ("open", "shade", "path", "rock") if w in self.photos]
        if set(self.photos) - {"open", "shade", "path", "rock"} or "open" not in self.photos:
            raise SceneError("photos of a ground: open, and if wanted shade, path, rock")
        first = None
        for letter, what in zip("ABCD", order):
            name, tint = (self.photos[what], "") if isinstance(self.photos[what], str) else self.photos[what]
            folder, source = self.photographed(name)
            wide = source.get("metres") or 2.0
            wide = wide if .5 <= wide <= 8 else 2.0
            if not first:
                from PIL import Image
                with Image.open(folder / next(f for f in source["files"] if f.startswith("color"))) as im:
                    self.tone = np.asarray(im.convert("RGB").resize((64, 64)), float).mean((0, 1))
                if tint:
                    self.tone = self.tone * [int(tint[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            first = first or wide
            files = {Path(f).stem: f for f in source["files"]}
            for w in ("color", "normal", "rough", "ao", "height"):
                if w in files:
                    if w == "rough":                          # seen from near: at a low angle, with the sun in front, such a ground would shine white to the horizon
                        from PIL import Image
                        with Image.open(folder / files[w]) as im:
                            self.files[f"{name}_dull.png"] = (255 - (255 - np.asarray(im.convert("L"), float)) * .3).astype(np.uint8)
                        continue
                    self.files[f"{name}_{w}{Path(files[w]).suffix}"] = folder / files[w]        # its own name: s&box keeps the old picture when another takes its place
            at = lambda w, none: f"{self.base}/{name}_{w}{Path(files[w]).suffix}" if w in files else none
            said += [(f"TextureColor{letter}", at("color", "")), (f"TextureNormal{letter}", at("normal", "[0.500 0.500 1.000 1.000]")), (f"TextureRoughness{letter}", f"{self.base}/{name}_dull.png" if "rough" in files else "[0.900 0.900 0.900 1.000]"),
                     (f"TextureAmbientOcclusion{letter}", at("ao", "[1.000 1.000 1.000 1.000]")), (f"TextureMetalness{letter}", "[0.000 0.000 0.000 1.000]"),
                     (f"TextureBlendMask{letter}", at("height", "[0.500 0.500 0.500 1.000]"))]
            if tint:
                said.append((f"g_flTintColor{letter}", f"[{' '.join(f'{v:.3f}' for v in lin(tint))} 0.000]"))
            if letter != "A":
                said += [(f"g_flBlendSoftness{letter}", "0.250"), (f"g_vTexCoordScale{'ABCD'.index(letter) + 1}", f"[{first / wide:.3f} {first / wide:.3f}]")]
        self.fill("ground.vmat", (HERE / "templates" / "ground.vmat").read_text(encoding="utf-8"), more=len(order) - 1, layers="".join(f'\t"{k}"\t\t"{v}"\n' for k, v in said))
        del self.files["ground.obj"]
        self.mixed = order, dict(points=np.stack([x, y, z], 1) * INCH, normals=up, uv=np.stack([x, y], 1) / first, corners=faces)

    def mix(self):
        """How much of each layer at each point of the ground: what grows there decides."""
        order, mesh = self.mixed
        x, y = mesh["points"][:, 0] / INCH, mesh["points"][:, 1] / INCH
        rough = wild.noise(x, y, 2.2, 77) - .5
        country = self.wilds()
        shade = country.read(country.shade, x, y)
        how = {"shade": np.clip(shade * 1.5 - .15 + rough * .7, 0, 1),
               "path": wild.smooth(.35 - self.land.edge(x, y) / (self.land.path_wide * .45) + rough * .7) * np.clip(.92 + rough * .9, .45, 1),
               "rock": np.clip((country.read(country.steep, x, y) - .55) * 4 + rough * .6, 0, 1)}
        how["path"] = np.max([how["path"], .75 * self.land.lived(x, y, rough), self.trod(x, y, rough)], axis=0)
        blend = np.zeros((len(x), 4))
        for k, what in enumerate(order[1:]):
            blend[:, k] = how[what]
        dim = 1 - .28 * shade + .10 * (wild.noise(x, y, 11, 78) - .5)
        mesh["paint"] = [("VertexPaintBlendParams", blend), ("VertexPaintTintColor", np.stack([dim, dim, dim * .98, np.ones_like(dim)], 1))]
        return mesh

    # ---- what grows
    def wilds(self):
        """The fields of this country, worked out once the ground is known."""
        if not self.land:
            raise SceneError("a wood needs a ground: s.ground(...) first")
        if not self.country:
            land = self.land

            def free(x, y):
                out = np.full(np.shape(x), 1e9)
                for fx, fy, radius in land.flat:
                    out = np.minimum(out, np.hypot(x - fx, y - fy) - radius)
                for _, px, py in self.placed:
                    out = np.minimum(out, np.hypot(x - px, y - py) - .9)
                return out
            self.country = wild.Country(land.size, land.height, free, off=lambda x, y: land.edge(x, y))
        return self.country

    def planted(self, name, found, kinds, seed, solid, shadows, sink, lean):
        """What is found solid is one object each, under a single one that carries the name; the rest is sown."""
        country = self.wilds()
        for k in kinds:
            if len(k) > 2 and k[2] not in wild.PLACES:
                raise SceneError(f"{k[0]} lives where? {', '.join(wild.PLACES)}, not {k[2]}")
        likes = lambda place: country.read(country.likes(place), found[:, 0], found[:, 1])
        r, which, children = np.random.default_rng(seed + 50), wild.species(found[:, 0], found[:, 1], kinds, seed, likes=likes), []
        for (x, y, size), k in zip(found, which):
            key = self.project.prefix + kinds[k][0]
            path = kinds[k][0] if "/" in kinds[k][0] else f"{self.project.folder}/{key}/{key}.vmdl"
            if "/" not in kinds[k][0] and self.project.assets and not (self.project.assets / path).exists():
                self.missing.append(kinds[k][0])
            parts = [self.part("ModelRenderer", Model=path, **({} if shadows else {"RenderType": "Off"})), self.part("ModelCollider", Model=path, Static=True)]
            z, tilt, d = self.height(x, y), r.normal(0, 2.0, 2) if not lean else (0, 0), .3
            turn = r.uniform(0, 360)
            if lean:                                         # lies along the slope, whichever way it is turned
                gx, gy = (self.height(x + d, y) - self.height(x - d, y)) / (2 * d), (self.height(x, y + d) - self.height(x, y - d)) / (2 * d)
                c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
                tilt = -math.degrees(math.atan(gx * c + gy * s)), math.degrees(math.atan(gy * c - gx * s))
            if not solid:
                self.lots.setdefault(path, []).append((*(np.array([x, y, z - sink * size]) * INCH), *spin(turn, *tilt), size))
                continue
            self.add(kinds[k][0], (x, y, z - sink * size), *parts, turn=spin(turn, *tilt), scale=round(float(size), 3), tags="clutter")
            children.append(self.objects.pop())
        if solid:
            self.add(name, (0, 0, 0), children=children)
        return len(found)

    def wood(self, trees, gap=4.0, share=.6, patch=26, size=(.7, 1.2), crown=1.8, seed=1):
        """A wood, with its edge, its glades, and young trees in front of old ones. trees: [(model, how often)], or (model, how often, where) for one that asks for a place of `strew`; gap: metres from one trunk to the next;
        share: how much of the country it covers; patch: metres across its glades; size: the youngest and the oldest, 1 as made; crown: metres from the trunk to the end of its branches.
        It leaves alone the paths, what is flat and what is already put. Call it after those and before `strew`."""
        country = self.wilds()
        found = country.trees(gap, share, patch, size, seed)
        country.stands(found, .45)
        country.crowns(found, crown)
        return self.planted("Wood", found, trees, seed, True, True, .05, False)

    def strew(self, models, per_100m2, where="any", gap=.5, size=(.75, 1.25), clump=6, solid=False, shadows=True, sink=.01, lean=True, name=None, seed=1):
        """Smaller things where they live: ferns, nettles, rocks, dead wood. models: a name, or [(name, how often)]; where: any, shade (under the trees), edge (of the wood), open, damp (hollows), dry, path (on it), verge (beside it);
        a kind may ask for its own, (name, how often, "damp");
        gap: metres between two; clump: metres across their patches, 0 for none; solid: one bumps into it; sink: metres into the ground."""
        if where not in wild.PLACES:
            raise SceneError(f"strew where? {', '.join(wild.PLACES)}, not {where}")
        models = [(models, 1)] if isinstance(models, str) else list(models)
        country = self.wilds()
        found = country.strewn(per_100m2, where, gap, size, clump, seed + sum(map(ord, models[0][0])))
        if solid:
            country.stands(found, gap * .6)
        return self.planted(name or models[0][0], found, models, seed, solid, shadows, sink, lean)

    def tone_as(self, much):
        """The mean colour of the open ground, darker or lighter."""
        return "".join(f"{min(255, round(v * much)):02x}" for v in self.tone)

    def turfed(self, kinds, per_m2, seed):
        """The short grass of a whole country, where it grows: thin in the shade, short beside the paths and where one stays, next to none on them, none on rock nor under what is put."""
        c, r, land = self.wilds(), np.random.default_rng(seed + 9), self.land
        n = max(2, round(land.size * per_m2 ** .5))
        x, y = ((g + r.uniform(0, 1, g.shape)).ravel() / n * land.size - land.size / 2 for g in np.meshgrid(np.arange(n), np.arange(n), indexing="ij"))
        rough = wild.noise(x, y, 2.2, 77) - .5
        keep = r.uniform(size=len(x)) < np.clip(1.15 - 1.25 * c.read(c.shade, x, y) + rough * .5, .04, 1) * np.clip(2.2 - 3 * c.read(c.steep, x, y), 0, 1)
        side, lived = land.edge(x, y) - rough * .7 + .05, land.lived(x, y, rough)
        lot = np.clip(.5 + 1.4 * (wild.noise(x, y, 5, 79) - .5), 0, 1)                                              # in patches: thick and tall here, short and thin there
        keep &= r.uniform(size=len(x)) < .5 + .5 * lot
        keep &= r.uniform(size=len(x)) < np.where(side > 0, np.clip(.45 + side / .9, 0, 1), .05) * (1 - .2 * lived) * (1 - .93 * self.trod(x, y, rough))
        tall = np.clip(.7 + side / 2, .55, 1) * (1 - .25 * lived) * (.6 + .75 * lot)          # feet keep it short; and it is never mown level
        for px, py, turn, deep, wide in self.cleared:
            a, b = math.cos(math.radians(turn)), math.sin(math.radians(turn))
            keep &= (abs((x - px) * a + (y - py) * b) > deep / 2) | (abs((y - py) * a - (x - px) * b) > wide / 2)
        x, y, tall = x[keep], y[keep], tall[keep]
        turn, size, which = r.uniform(0, math.pi, len(x)), r.uniform(.7, 1.25, len(x)) * tall, r.integers(len(kinds), size=len(x))
        rows = np.stack([x * INCH, y * INCH, (land.height(x, y) - .02) * INCH, 0 * x, 0 * x, np.sin(turn), np.cos(turn), size], 1)
        for k, model in enumerate(kinds):
            self.lots[model] = rows[which == k]
        self.cleared = []

    def teeth(self):
        """Small steep ridges, 2 cm high, on the solid ground only: what is strewn stays off slopes, so nothing grows there."""
        out, first = [], self.files["ground_col.obj"].count("\nv ") + self.files["ground_col.obj"].startswith("v ") + 1
        for x, y, turn, deep, wide in self.cleared:
            n, c, s = max(1, round(deep / .04)) * 2, math.cos(math.radians(turn)), math.sin(math.radians(turn))
            u, v = (np.arange(n + 1) / n - .5).repeat(2) * deep, np.tile((-wide / 2, wide / 2), n + 1)
            a, b = x + u * c - v * s, y + u * s + v * c
            z = self.land.height(a, b) + .002 + .021 * (np.arange(n + 1) % 2).repeat(2)
            out += [f"v {q:.4f} {h:.4f} {p:.4f}\n" for p, q, h in zip(a, b, z)]
            for i in range(first, first + 2 * n, 2):
                out.append(f"f {i} {i + 2} {i + 3}\nf {i} {i + 3} {i + 1}\n")
            first += 2 * n + 2
        return "".join(out)

    def fill(self, name, text, **values):
        from string import Template
        self.files[name] = Template(text).substitute(folder=self.base, **values)

    def earth(self, grass, dirt, bare, seed):
        """The five pictures of a ground that repeats every eight metres."""
        n = 2048
        big, mid, fine = clouds(n, (3, 20), seed), clouds(n, (20, 200), seed + 1, 1.2), clouds(n, (200, 1000), seed + 2, .6)
        cover = np.clip((big * .7 + mid * .3 - .5) * 5 + (1 - 2 * bare) * 1.6 + .5 + (fine - .5) * 1.2, 0, 1)
        blades = np.maximum(np.roll(fine, 3, 0), fine)
        a, b = (np.array(lin(c)) ** 2.2 for c in (dirt, grass))
        tone = a * (.55 + .9 * mid * (.6 + .8 * fine))[..., None] * (1 - cover[..., None]) + b * (.45 + 1.1 * blades * (.5 + mid))[..., None] * cover[..., None]
        high = mid * .5 + fine * .35 * (1 + cover) + cover * .35
        slope = [(np.roll(high, 1, k) - np.roll(high, -1, k)) * 2 for k in (1, 0)]
        flat = np.stack([slope[0], -slope[1], np.ones_like(high)], -1)                       # green up, as the other maps of Forge
        flat /= np.linalg.norm(flat, axis=-1, keepdims=True)
        byte = lambda v: (np.clip(v, 0, 1) * 255).round().astype(np.uint8)
        wet = self.wet
        return {"ground_color.png": byte((tone * (1 - .35 * wet)) ** (1 / 2.2)), "ground_normal.png": byte(flat * .5 + .5),
                "ground_rough.png": byte(.80 + .18 * fine - wet * (.35 + .3 * (1 - cover))), "ground_ao.png": byte(.55 + .6 * high / high.max()),
                "ground_metal.png": np.zeros((8, 8), np.uint8)}

    def sky(self, kind="day", height=None, way=None, strength=None, far=None):
        """day, overcast, sunrise or night, or a photographed one (`fetch`): the sky, the sun and the haze that go together. height, way: degrees of the sun (the whole of a photographed sky turns with `way`; keep `height` near its own); far: metres one sees."""
        if kind in SKIES:
            colour, power, up, round_, clear, open_ = LIGHTS[kind]
            material = SKIES[kind]
        else:
            if not re.fullmatch(r"\w+", kind) or not (self.project.ref / kind / "source.json").exists():
                raise SceneError(f"sky {kind}: {', '.join(SKIES)}, or one that `fetch` brought")
            folder, source = self.photographed(kind)
            if source["kind"] != "sky":
                raise SceneError(f"{kind} is a {source['kind']}, not a sky")
            sun = wild.light(folder / "small.hdr")
            colour, power = "".join(f"{round(255 * c ** .5):02x}" for c in sun["colour"]), .25 + 1.45 * sun["clear"]
            up, round_, clear, open_, material = max(4, sun["up"]), sun["way"], 300, 0, f"{self.base}/sky.vmat"
            self.files[f"{kind}.exr"] = folder / f"{kind}.exr"
            self.fill("sky.vmat", (HERE / "templates" / "sky.vmat").read_text(encoding="utf-8"), source=kind, bias=f"{min(3, max(-3, math.log2(SKY / sun['blue']))):.3f}")
        drawn = round_                                       # where the sun is in the picture: the whole sky turns when it is asked elsewhere
        power, up, round_, clear = (d if v is None else v for v, d in ((strength, power), (height, up), (way, round_), (far, clear)))
        self.sky_said = dict(kind=kind, up=up, way=round_, open=open_)
        self.add("Sky", (0, 0, 20), self.part("SkyBox2D", SkyMaterial=material, SkyIndirectLighting=True, Tint="1,1,1,1"), turn=spin(0 if kind in SKIES else round_ - drawn))
        self.add("Sun", (0, 0, 20), self.part("DirectionalLight", LightColor=said([c * power * 2 for c in lin(colour)] + [1]), Shadows=True, SkyColor="0,0,0,0", FogMode="Enabled", FogStrength=1, ContactShadows=not self.land),
                 turn=spin(round_ + 180, up))
        self.add("Haze", (0, 0, 0), self.part("Fog", FogEnabled=True, DistanceEnabled=True, Mode="Exponential", StartDistance=round(clear * .04 * INCH), AttenuationDistance=round(clear * 1.04 * INCH),
                                             MaximumOpacity=.92, ColorSource="SceneSky", SunLightingEnabled=True, SkyAffect=0))
        half = 60 * INCH
        self.add("Reflections", (0, 0, 3), self.part("EnvmapProbe", __version=2, Mode="Realtime", Bounds={"Mins": said([-half] * 3), "Maxs": said([half] * 3)}, UpdateStrategy="OnEnabled", Projection="Box", MultiBounce=False,
                                                    TintColor="1,1,1,1", ZNear=16, ZFar=8192))

    def put(self, model, x, y, turn=0.0, up=0.0, scale=1.0, name=None, tilt=0.0, clear=None, on=None, worn=0.0):
        """A model of Forge by its name, or any .vmdl or .prefab by its path. turn: degrees to the left; up: metres above the ground. tilt: degrees nose down, or (nose down, to the right).
        clear: its size (deep, wide) in metres, where no grass grows: for a chest that opens, whose bottom the blades would come through.
        worn: metres from its middle where feet have left bare earth: round a fire, before a door, under a bench.
        on: the name of something already put, which it is laid on: it comes down until they touch, and up counts from there (-.03: driven in)."""
        if clear:
            self.cleared.append((x, y, turn, *(v + 2 * LEAN for v in clear)))
        if worn:
            self.trodden.append((x, y, worn))
        at = (x, y, (self.laid(model, (x, y), turn, tilt, scale, on) if on else self.height(x, y)) + up)
        folder = f"{self.project.folder}/{self.project.prefix}{model}"
        path = model if "/" in model else None
        found = self.project.assets and self.project.assets / (path or f"{folder}/{self.project.prefix}{model}.prefab")
        if (path or "").endswith(".prefab") or not path and found and found.exists():
            if not found or not found.exists():
                raise SceneError(f"no {path} in Assets")
            root = self.renewed(json.loads(found.read_text(encoding="utf-8"))["RootObject"])
            root.update(Name=name or root["Name"], Position=said(np.array(at) * INCH), Rotation=said(spin(turn, *np.atleast_1d(tilt))), Scale=said([scale] * 3), Tags="clutter")
            self.objects.append(root)
        else:
            path = path or f"{folder}/{self.project.prefix}{model}.vmdl"
            if self.project.assets and "/" not in model and not (self.project.assets / path).exists():
                self.missing.append(model)
            self.add(name or model, at, self.part("ModelRenderer", Model=path), self.part("ModelCollider", Model=path, Static=True), turn=spin(turn, *np.atleast_1d(tilt)), scale=scale, tags="clutter")            # so that no grass grows on it
        self.placed.append((name or model, x, y))
        self.stood[name or model] = model, at, turn, tilt, scale
        return self.objects[-1]

    def shape(self, model, at, turn, tilt, scale):
        """The triangles of a model of Forge where it is put, in metres."""
        path = self.project.assets and self.project.assets / f"{self.project.folder}/{self.project.prefix}{model}/{self.project.prefix}{model}.obj"
        if not path or not path.exists():
            raise SceneError(f"on=: the shape of {model} is not known, `make {model}` first, or give its height with up=")
        q = np.array(spin(turn, *np.atleast_1d(tilt)))
        p = audit.Mesh(path).p * scale
        return p + 2 * np.cross(q[:3], np.cross(q[:3], p) + q[3] * p) + at

    def laid(self, model, place, turn, tilt, scale, on):
        """The height at which a model touches what is under it."""
        if on not in self.stood:
            raise SceneError(f"{model}: on={on!r} is not put yet; there are {', '.join(self.stood) or 'none'}")
        mine, under, best = self.shape(model, (*place, 0), turn, tilt, scale).reshape(-1, 3), self.shape(*self.stood[on]), -math.inf
        # shortcut: only its corners come down, so a point of the support may enter the middle of a wide flat face; cast both ways if that shows
        for x, y, z in np.unique(mine.round(4), axis=0):
            a, b, c = under[:, 0, :2] - (x, y), under[:, 1, :2] - (x, y), under[:, 2, :2] - (x, y)
            w = np.stack([b[:, 0] * c[:, 1] - b[:, 1] * c[:, 0], c[:, 0] * a[:, 1] - c[:, 1] * a[:, 0], a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]], 1)
            whole = w.sum(1)
            hit = (np.abs(whole) > 1e-12) & ((w >= 0).all(1) | (w <= 0).all(1))
            if hit.any():
                best = max(best, ((w[hit] * under[hit, :, 2]).sum(1) / whole[hit]).max() - z)
        if best == -math.inf:
            raise SceneError(f"{model} is not above {on}: move it")
        return best

    def build(self, kit, plan, x=0.0, y=0.0, turn=0.0, name=None):
        """A building from the pieces of one recipe (recipes/cabin.py), drawn from above, the front (+x) at the top: a list of lines, one letter for each corner,
        each side and each square: ["+-+W+", "|. .|", "+-+D+"] is two squares side by side. Variants `wall_b`, `wall_c` take turns with the wall, `slope_b` with the slope.
        "+" a post; "-" or "|" a wall, "W" a window, "D" a door; "." a floor under a roof, "," a floor in the open; a space: nothing."""
        module = self.project.recipe(kit)[1]
        grid, pieces = getattr(module, "GRID", None), set(getattr(module, "VARIANTS", {}))
        if not grid:
            raise SceneError(f"{kit} has no GRID: the metres from one post to the next")
        wide = max(len(line) for line in plan)
        rows = [line.ljust(wide) for line in plan]
        if len(rows) % 2 == 0 or wide % 2 == 0:
            raise SceneError(f"the plan of {kit} has {len(rows)} lines of {wide} letters: both are odd, corner, side, corner")
        fits = {(0, 0): "+ ", (0, 1): "-WD ", (1, 0): "|WD ", (1, 1): "., "}
        for i, line in enumerate(rows):
            for j, c in enumerate(line):
                if c not in fits[i % 2, j % 2]:
                    raise SceneError(f"the plan of {kit}, line {i + 1}, letter {j + 1}: {c!r}, where one of {' '.join(fits[i % 2, j % 2])!r} goes")
        at = lambda i, j: rows[i][j] if 0 <= i < len(rows) and 0 <= j < wide else " "
        c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
        todo, squares = [], []                               # (piece, forward, left, turn)
        for i in range(len(rows)):
            for j in range(wide):
                a, b, what = (len(rows) - 1) / 4 * grid - i * grid / 2, (wide - 1) / 4 * grid - j * grid / 2, at(i, j)
                if i % 2 and j % 2:
                    if what != " ":
                        todo.append(("floor", a, b, 0))
                        squares.append((x + a * c - b * s, y + a * s + b * c))
                    if what == "." and "slope" not in pieces:
                        todo.append(("roof", a, b, 0))
                elif i % 2 == j % 2:
                    if what == "+":
                        inside = [(p, q) for p in (-1, 1) for q in (-1, 1) if at(i + p, j + q) in ".,"]
                        if "corner" in pieces and len(inside) == 1:             # its ends of logs stick out, away from the only square it has
                            todo.append(("corner", a, b, {(1, 1): 0, (1, -1): 270, (-1, -1): 180, (-1, 1): 90}[inside[0]]))
                        else:
                            todo.append(("post", a, b, 0))
                    if {at(i + p, j + q) for p in (-1, 1) for q in (-1, 1)} > {"."}:             # some of the squares round it have a roof, not all
                        todo.append(("cap", a, b, 0))
                else:
                    front, back = (at(i - 1, j), at(i + 1, j)) if j % 2 else (at(i, j - 1), at(i, j + 1))
                    side = 0 if j % 2 else 90                # the outside of a wall is where there is no floor
                    if what != " ":
                        todo.append(({"W": "window", "D": "door"}.get(what, "wall"), a, b, side + 180 * (front != " " and back == " ")))
                    if (front == ".") != (back == "."):
                        todo.append(("rim", a, b, side + 180 * (front == ".")))
        if "slope" in pieces:                                # a roof with two slopes, its ridge from left to right
            under = [(i, j) for i in range(1, len(rows), 2) for j in range(1, wide, 2) if at(i, j) == "."]
            top, left, right = min(i for i, _ in under), min(j for _, j in under), max(j for _, j in under)
            if sorted(under) != [(i, j) for i in (top, top + 2) for j in range(left, right + 1, 2)]:
                raise SceneError(f"the roof of {kit} has two slopes: it covers a rectangle of two rows of squares")
            for i, j in under:
                a, b, back = (len(rows) - 1) / 4 * grid - i * grid / 2, (wide - 1) / 4 * grid - j * grid / 2, i != top
                todo.append(("slope", a, b, 180 * back))
                for end, way in ((left, 1), (right, -1)):
                    if j == end:
                        todo.append((f"verge_{'lr'[(way < 0) != back]}", a, b, 180 * back))
                        todo.append((f"gable_{'lr'[(way < 0) != back]}", a, b + way * grid / 2, 90 * way))
        lows = [self.height(p + i * grid / 2, q + j * grid / 2) for p, q in squares for i in (-1, 1) for j in (-1, 1)] or [self.height(x, y)]
        if max(lows) - min(lows) > .06:
            raise SceneError(f"the ground is not level under {name or kit}: ground(flat=[({x:g}, {y:g}, {math.hypot(len(rows), wide) * grid / 4 + 1:.0f})])")
        self.cleared += [(p, q, turn, grid + 2 * LEAN, grid + 2 * LEAN) for p, q in squares]
        first, base = len(self.objects), max(lows)
        several = lambda what, one: itertools.cycle([one] + [f"{kit}_{p}" for p in sorted(pieces) if re.fullmatch(f"{what}_[a-z]", p)])      # a kit may have several, which take turns
        turns = {"wall": several("wall", kit), "slope": several("slope", f"{kit}_slope")}
        for piece, a, b, more in todo:
            if piece != "wall" and piece not in pieces:
                if piece in ("window", "door"):
                    raise SceneError(f"{kit} has no {piece}: {', '.join(sorted(pieces))}")
                continue
            made = self.put(next(turns[piece]) if piece in turns else f"{kit}_{piece}", x + a * c - b * s, y + a * s + b * c)
            made.update(Position=said((a * INCH, b * INCH, 0)), Rotation=said(spin(more)))
        inside = self.objects[first:]
        del self.objects[first:]
        return self.add(name or kit, (x, y, base), turn=spin(turn), children=inside)

    def renewed(self, root):
        """An object of a prefab, with identifiers of its own: two of them in one scene must not share any."""
        text = json.dumps(root)
        for old in dict.fromkeys(re.findall(r'"__guid": "([0-9a-f-]{36})"', text)):
            text = text.replace(old, self.id(old))
        return json.loads(text)

    def grass(self, per_m2=9, tall=.32, colour=None, tip=None, blades=16, far=30, seed=3):
        """Tufts everywhere on what is solid, near the camera only, moved by the wind. tall: metres; far: metres;
        colour, tip: those of the blades, taken from the photographed ground when there is one. On such a ground it grows everywhere, thin in the shade and not on the paths."""
        root = .38
        if self.photos:                                      # blades of the colour of their ground: no seam where they stop
            colour, tip, root = colour or self.tone_as(.80), tip or self.tone_as(1.45), .75
        colour, tip = colour or "66752f", tip or "a3a257"
        r = np.random.default_rng(seed)
        kinds = []
        for k in range(3):
            key = f"grass{k + 1}"
            points, uv, normals, colours, faces = [], [], [], [], []
            for _ in range(blades):
                a, off, lean = r.uniform(0, 2 * math.pi), r.uniform(0, .10) ** .8, r.uniform(.15, .75)
                high, wide, tone, phase = tall * r.uniform(.45, 1.1), r.uniform(.0022, .0048) if self.photos else r.uniform(.004, .008), r.uniform(.05, .95), r.uniform()
                foot = np.array([math.cos(a), math.sin(a), 0]) * off
                out, side = np.array([math.cos(a + .5), math.sin(a + .5), 0]), np.array([-math.sin(a + .5), math.cos(a + .5), 0])
                base = len(points)
                for j in range(4):
                    t = j / 3
                    middle = foot + out * lean * high * t ** 2 + np.array([0, 0, high * (t - .18 * lean * t * t)])
                    for s in (-1, 1) if j < 3 else (0,):
                        points.append(middle + side * s * wide * (1 - .55 * t))
                        uv.append((tone, .02 + .96 * t))
                        n = np.array([0, 0, 1.0]) + out * .35 + side * s * .25              # lit as the ground they grow on
                        normals.append(n / np.linalg.norm(n))
                        colours.append((t * t, t * t, phase, 1))
                faces += [[base + v for v in f] for f in ((0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4), (4, 5, 6))]
            dmx_bytes = dict(points=np.array(points) * INCH, normals=np.array(normals), uv=np.array(uv), corners=np.array(faces), colours=np.array(colours))
            self.files[f"{key}.dmx"] = dmx_bytes
            self.fill(f"{key}.vmdl", lod.fitted((HERE / "templates" / "grass.vmdl").read_text(encoding="utf-8").replace("${lods}", lod.auto(prune=False)), np.ptp(np.array(points), axis=0).tolist(), lod.GRASS), key=key)
            kinds.append(key)
        t, x = np.mgrid[255:-1:-1, :64] / 255.0                                          # the root at the bottom of the picture
        x *= 255 / 63
        low, up = (np.array(lin(c)) for c in (colour, tip))
        dry = np.clip((x - .78) * 6, 0, 1)[..., None]
        tone = (low * root + (low * (1 - t[..., None]) + up * t[..., None] - low * root) * np.clip(t * 2.2, 0, 1)[..., None]) * (.75 + .5 * x[..., None])
        tone = tone * (1 - dry * .6) + np.array(lin("b59d63")) * dry * .6 * (.4 + .6 * t[..., None])
        self.files["grass_color.png"] = (np.clip(tone, 0, 1) * 255).astype(np.uint8)
        self.fill("grass.vmat", (HERE / "templates" / "grass.vmat").read_text(encoding="utf-8"))
        if self.photos or self.land and self.land.paths:
            self.turf = [f"{self.base}/{k}.vmdl" for k in kinds], per_m2, seed
            return
        self.scatter("Grass", [(f"{self.base}/{k}.vmdl", 1) for k in kinds], per_m2, (.7, 1.25), far, solid=False, shadows=False, sink=.02, lean=False, seed=seed)

    def scatter(self, name, models, per_m2, size=(.8, 1.2), far=60, solid=True, shadows=True, sink=0.0, lean=True, seed=1):
        """Models strewn on the ground round the camera, by s&box itself (its Clutter). models: [(name or path, how often)]."""
        entries = [{"Prefab": None, "Model": m if "/" in m else f"{self.project.folder}/{self.project.prefix}{m}/{self.project.prefix}{m}.vmdl", "Weight": w, "LocalScale": 1,
                    "CastShadows": shadows, "EnablePhysics": solid} for m, w in models]
        for m, _ in models:                                  # said at the end, as for `put`
            key = self.project.prefix + m
            if "/" not in m and self.project.assets and not (self.project.assets / self.project.folder / key / f"{key}.vmdl").exists():
                self.missing.append(m)
        tile = next((t for t in (256, 512, 1024, 2048) if t * 4 >= far * INCH), 4096)
        # its Density is per ten square metres
        spread = {"Type": "SimpleScatterer", "Scale": f"{size[0]:g} {size[1]:g}", "Density": round(per_m2 * 10, 4), "PlaceOnGround": True, "HeightOffset": round(-sink * INCH, 3),
                  "AlignToNormal": lean}
        if len({w for _, w in models}) == 1:                      # s&box forgets the weights when it looks at slopes
            del spread["PlaceOnGround"]
            spread.update(Type="SlopeScatterer", UseFallback=False, Mappings=[{"MinAngle": 0, "MaxAngle": 40, "EntryIndex": i} for i in range(len(models))])
        file = f"{name.lower().replace(' ', '_')}.clutter"
        self.files[file] = json.dumps({"Entries": entries, "TileSizeEnum": f"Size{tile}", "TileRadius": max(1, min(10, math.ceil(far * INCH / tile))), "Scatterer": spread,
                                       "__references": [], "__version": 0}, indent=2) + "\n"
        self.add(name, (0, 0, 0), {**self.part("ModelRenderer"), "__type": "Sandbox.Clutter.ClutterComponent", "Clutter": f"{self.base}/{file}", "Seed": seed, "Mode": "Infinite"})

    def rain(self, amount=1.0, wind=(.8, .3)):
        """Falls round the player or the camera. amount: 1 is a good shower; wind: metres per second."""
        self.wet = max(self.wet, .8 * min(1, amount))
        self.weather("Rain", 2600 * amount, 1.1, (wind[0], wind[1], -11), "textures/particles/base_sprite.vtex", (.044, .044), dict(Alpha=.35),
                     dict(FaceVelocity=True, VelocityStretch=True, StretchTime=.03, MotionBlur=False, Lighting=False))

    def snow(self, amount=1.0, wind=(.5, .2)):
        self.weather("Snow", 900 * amount, 7, (wind[0], wind[1], -1.3), "textures/particles/base_sprite.vtex", (.5, 1.1), dict(Alpha=.85, Scale_=(.5, 1.1)), dict(Lighting=False))

    def weather(self, name, rate, life, fall, picture, scale, look, drawn):
        look = dict(look)
        look.pop("Scale_", None)
        effect = self.part("ParticleEffect", __version=2, MaxParticles=round(rate * life * 1.2), Lifetime=life, PreWarm=life, ApplyAlpha=True, ApplyShape=True, ApplyColor=True, Tint="1,1,1,1", Alpha=look["Alpha"],
                           Scale={"Type": "Range", "Evaluation": "Seed", "Constants": f"{scale[0] * 8:g},{scale[1] * 8:g},0,0"},
                           InitialVelocity={"X": round(fall[0] * INCH, 1), "Y": round(fall[1] * INCH, 1), "Z": round(fall[2] * INCH, 1)}, StartVelocity=0,
                           Collision=name == "Rain", CollisionRadius=1, DieOnCollisionChance=1, Space="World")
        draw = self.part("ParticleSpriteRenderer", Texture=picture, Scale=1, Alignment="LookAtCamera", SortMode="Unsorted", Additive=False, Shadows=False, Opaque=False, FogStrength=1, **drawn)
        box = self.part("ParticleBoxEmitter", Size=said(np.array([26, 26, 1]) * INCH), Loop=True, Duration=10, Rate=round(rate), Burst=0, OnEdge=False)
        self.falling = self.add(name, (0, 0, self.height(0, 0) + (9 if name == "Rain" else 7)), effect, draw, box)

    def lamp(self, x, y, up=2.0, colour="ffc27a", radius=6.0, strength=1.0):
        """A light at a place, in metres above the ground."""
        self.add("Lamp", (x, y, self.height(x, y) + up), self.part("PointLight", LightColor=said([c * strength * 1.4 for c in lin(colour)] + [1]), Radius=round(radius * INCH), Shadows=True, Attenuation=1, FogMode="Enabled",
                                                                 FogStrength=1))

    def camera(self, x, y, up=1.6, look=(0, 0, .5), fov=60):
        """Where the picture is taken from. look: a place, metres above the ground too. With a player, only the start of its view."""
        eye, to = np.array([x, y, self.height(x, y) + up]), np.array([look[0], look[1], self.height(look[0], look[1]) + look[2]])
        d = to - eye
        turn = spin(math.degrees(math.atan2(d[1], d[0])), -math.degrees(math.atan2(d[2], math.hypot(d[0], d[1]))))
        self.seen = x, y
        self.add("Main Camera", eye, self.part("CameraComponent", BackgroundColor="0.33,0.46,0.52,1", ClearFlags="All", EnablePostProcessing=True, FieldOfView=fov, FovAxis="Horizontal", IsMainCamera=True,
                                               Orthographic=False, Priority=1, RenderExcludeTags="", RenderTags="", TargetEye="None", Viewport="0,0,1,1", ZFar=20000, ZNear=4),
                 self.part("Tonemapping", ExposureCompensation=(self.sky_said or {}).get("open", 0), **({"Mode": "ACES"} if (self.sky_said or {}).get("kind", "day") not in SKIES else {})), turn=turn, tags="maincamera")

    def player(self, x, y, turn=0.0, third=True, wears=("shirt/tshirt/tshirt", "trousers/jeans/jeans", "shoes/boots/army_boots"), body=None, holds=()):
        """The s&box human with its own controller: walks, runs, jumps. wears: clothes that come with s&box, or the name of one made with Forge;
        nothing in it: what the player chose in their own s&box. body: the name of a creature made with Forge, to play as it instead. holds: what it carries, objects made with f.held: the keys 1, 2, 3 change them."""
        if body:
            return self.carries(self.played(body, x, y, turn, third), holds)
        root = self.renewed(json.loads((HERE / "templates" / "player.json").read_text(encoding="utf-8")))
        root.update(Name="Player", Tags="player", Position=said(np.array([x, y, self.height(x, y) + .05]) * INCH), Rotation=said(spin(turn)))
        root["Components"][0]["ThirdPerson"] = third
        dresser = next(c for c in root["Components"] if c["__type"] == "Sandbox.Dresser")
        if wears:
            dresser["Source"] = "Manual"
            for w in wears:
                own = f"{self.project.folder}/{self.project.prefix}{w}/{self.project.prefix}{w}.clothing"
                if "/" not in w and self.project.assets and not (self.project.assets / own).exists():
                    self.missing.append(w)
                if "/" not in w and self.project.assets and (self.project.assets / own).with_suffix(".ag").exists():      # it came with gestures
                    body = next(c for o in root["Children"] for c in o["Components"] if c["__type"] == "Sandbox.SkinnedModelRenderer")
                    body.pop("AnimationGraph", None)
                    body["Animation"] = {"Graph": own.replace(".clothing", ".ag")}
                dresser["Clothing"].append({"Clothing": own if "/" not in w else f"models/citizen_clothes/{w}.clothing", "Tint": .5})
        self.objects.append(root)
        self.walks = root
        return self.carries(root, holds)

    def carries(self, root, holds):
        """Gives a player the objects of its hands."""
        if holds:
            items = []
            for name in holds:
                key = self.project.prefix + name
                file = f"{self.project.folder}/{key}/{key}.prefab"
                if self.project.assets and not (self.project.assets / file).exists():
                    self.missing.append(name)
                items.append({"_type": "gameobject", "prefab": file})
            root["Components"].append({"__type": "Sandbox.BaseInventoryComponent", "__guid": self.id("inventory"), "__enabled": True, "UsesLoadout": True, "GiveOnStart": True,
                                       "Behaviour": "Hotbar", "MaxSlots": max(6, len(items)), "PickupMode": "Touch", "PickupRadius": 48, "StartingItems": items, "StartingAmmo": []})
        return root

    def played(self, body, x, y, turn, third):
        """The player as a creature: what `make` wrote for it."""
        key = self.project.prefix + body
        file = self.project.assets and self.project.assets / self.project.folder / key / f"{key}_player.prefab"
        if not file or not file.exists():
            raise SceneError(f"player: {body} is not made yet, or is not a creature: make {body} first")
        root = self.renewed(json.loads(file.read_text(encoding="utf-8"))["RootObject"])
        root.update(Name="Player", Tags="player", Position=said(np.array([x, y, self.height(x, y) + .05]) * INCH), Rotation=said(spin(turn)))
        root["Components"][0]["ThirdPerson"] = third
        self.objects.append(root)
        self.walks = root
        return root

    # ---- the end
    def text(self):
        if not self.seen:
            raise SceneError("a scene needs camera(x, y): where it is seen from")
        if getattr(self, "falling", None) and getattr(self, "walks", None):       # the weather goes where the player goes
            self.objects.remove(self.falling)
            self.falling["Position"] = said(np.array([0, 0, 9]) * INCH)
            self.walks["Children"].append(self.falling)
        elif getattr(self, "falling", None):                 # nobody walks: it falls round the camera
            x, y = self.seen
            self.falling["Position"] = said(np.array([x, y, self.height(x, y) + (9 if self.falling["Name"] == "Rain" else 7)]) * INCH)
        sown_ = {"GameObjectSystems": {"Sandbox.Clutter.ClutterGridSystem": {"Storage": {"$blob": sown(self.lots, self.name)[1], "$refs": list(self.lots)}}}} if self.lots else {}
        return json.dumps({"__guid": self.id("scene"), "GameObjects": self.objects,
                           "SceneProperties": {"NetworkInterpolation": True, "TimeScale": 1, "WantsSystemScene": True, "Metadata": {"Title": self.name}, **sown_,
                                               "NavMesh": {"Enabled": True, "IncludeStaticBodies": True, "IncludeKeyframedBodies": True, "EditorAutoUpdate": True, "AgentHeight": 64, "AgentRadius": 16,
                                                           "AgentStepSize": 18, "AgentMaxSlope": 40, "ExcludedBodies": "", "IncludedBodies": ""}},
                           "ResourceVersion": 3, "Title": self.name, "Description": None, "__references": [], "__version": 3}, indent=2) + "\n"

    def write(self, assets):
        if self.turf:
            self.turfed(*self.turf)
        text = self.text()
        if self.land:
            if self.photos:
                self.files["ground.dmx"] = self.mix()
            else:
                self.files.update(self.earth(*self.painted))
            self.files["ground_col.obj"] += self.teeth()
        making = tempfile.TemporaryDirectory()
        out = Path(making.name)
        for name, v in self.files.items():
            if isinstance(v, Path):                          # a picture of `fetch`, as it is
                shutil.copyfile(v, out / name)
            elif name.endswith(".png"):
                (out / name).write_bytes(hair.png(v))
            elif name.endswith(".dmx"):
                dmx.mesh(out / name, name[:-4], [], v["points"], v["normals"], v["uv"], v["corners"], None, name[:-4].rstrip("123"), v.get("colours"), v.get("paint", ()))
            else:
                (out / name).write_text(v, encoding="utf-8", newline="\n")
        common.settle(out, assets / self.base)
        making.cleanup()
        path = assets / "scenes" / f"{self.name}.scene"
        path.parent.mkdir(parents=True, exist_ok=True)
        last = self.project.work / "scenes" / path.name      # what Forge wrote last time: anything else is the work of a person
        last.parent.mkdir(parents=True, exist_ok=True)
        (self.project.work / ".gitignore").write_text("*\n", encoding="utf-8")
        ours = [text] + ([last.read_text(encoding="utf-8")] if last.exists() else [])
        if path.exists() and path.read_text(encoding="utf-8", errors="replace") not in ours:
            self.kept = last.with_name(f"{self.name}_{datetime.datetime.now():%Y%m%d_%H%M%S}.scene")
            self.kept.write_bytes(path.read_bytes())
        path.write_text(text, encoding="utf-8", newline="\n")
        last.write_text(text, encoding="utf-8", newline="\n")
        beside = path.with_suffix(".scene_d")
        if self.lots:
            beside.write_bytes(sown(self.lots, self.name)[0])
        elif beside.exists():
            beside.unlink()
        return path


def make(project, name, assets):
    found = {p.stem: p for folder in [HERE / "scenes"] + ([project.root / "forge" / "scenes"] if project.root else []) for p in sorted(folder.glob("*.py"))}
    if name not in found:
        raise SceneError(f"no scene {name}: {', '.join(found) or 'none'}")
    module = common.load(found[name])
    s = Scene(project, name)
    module.scene(s)
    return s, s.write(assets)
