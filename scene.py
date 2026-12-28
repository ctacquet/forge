"""Scenes: from a short recipe (scenes/*.py) to a .scene s&box opens and plays, with its ground, its grass and its weather. No Blender needed.

`scene(s)` gets a Scene: metres, x forward, y left, z up, degrees. Heights are above the ground, so nothing floats or sinks on a slope.
The models have to be made first (`make`): a scene only names them.
"""
import datetime
import json
import math
import re
import uuid

import numpy as np

import dmx
import hair
import lod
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

    def __init__(self, size, hills, rim, flat, seed):
        self.size, self.hills, self.rim, self.flat = size, hills, rim, list(flat)
        r = np.random.default_rng(seed)
        self.waves = [(r.uniform(.6, 1) / k, *(np.array([math.cos(a), math.sin(a)]) * 2 * math.pi * k / 26), r.uniform(0, 6.3))
                      for k in (1, 1.6, 2.7, 4.1) for a in r.uniform(0, 2 * math.pi, 2)]

    def rough(self, x, y):
        z = sum(a * np.sin(kx * x + ky * y + p) for a, kx, ky, p in self.waves)
        return self.hills * z / 2.4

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
        return z + self.rim * out * out * (3 - 2 * out)


class Scene:
    def __init__(self, project, name):
        self.project, self.name = project, name
        self.base = f"models/scenes/{name}"
        self.objects, self.files, self.count, self.land = [], {}, 0, None
        self.missing, self.sky_said, self.seen, self.wet = [], None, False, 0.0
        self.placed, self.cleared = [], []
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

    def height(self, x, y):
        return float(self.land.height(x, y)) if self.land else 0.0

    # ---- what a recipe says
    def ground(self, size=60, hills=.8, rim=5.0, flat=(), grass="575c36", dirt="5d4c37", bare=.35, seed=1):
        """A piece of country, `size` metres across. hills: how high; rim: how much it rises at the edge; flat: [(x, y, radius)] kept level;
        bare: how much of it is earth, from 0 to 1."""
        if self.land:
            raise SceneError("one ground per scene")
        self.land = Ground(size, hills, rim, flat, seed)
        n = max(24, min(180, round(size / .5)))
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
        self.painted = grass, dirt, bare, seed                    # at the end: rain may still come, and wet it
        # as any fixed model of Forge, but always whole: fewer triangles far away would leave things in the air
        model = (HERE / "templates" / "model.vmdl").read_text(encoding="utf-8")
        self.fill("ground.vmdl", model, key="ground", surface="grass", lods="")
        self.fill("ground.vmat", (HERE / "templates" / "complex.vmat").read_text(encoding="utf-8"), key="ground")
        model = f"{self.base}/ground.vmdl"
        self.add("Ground", (0, 0, 0), self.part("ModelRenderer", Model=model), self.part("ModelCollider", Model=model, Static=True), tags="solid")

    def teeth(self):
        """Small steep ridges, 2 cm high, on the solid ground only: what is strewn stays off slopes, so nothing grows there."""
        out, first = [], self.files["ground_col.obj"].count("\nv ") + self.files["ground_col.obj"].startswith("v ") + 1
        for x, y, turn, deep, wide in self.cleared:
            n, c, s = max(1, round(deep / .04)) * 2, math.cos(math.radians(turn)), math.sin(math.radians(turn))
            for i in range(n + 1):
                for v in (-wide / 2, wide / 2):
                    u = (i / n - .5) * deep
                    a, b = x + u * c - v * s, y + u * s + v * c
                    out.append(f"v {b:.4f} {float(self.land.height(a, b)) + .002 + .021 * (i % 2):.4f} {a:.4f}\n")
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
        """day, overcast, sunrise or night: the sky, the sun and the haze that go together. height, way: degrees of the sun; far: metres one sees."""
        if kind not in SKIES:
            raise SceneError(f"sky {kind}: {', '.join(SKIES)}")
        colour, power, up, round_, clear, open_ = LIGHTS[kind]
        power, up, round_, clear = (d if v is None else v for v, d in ((strength, power), (height, up), (way, round_), (far, clear)))
        self.sky_said = dict(kind=kind, up=up, way=round_, open=open_)
        self.add("Sky", (0, 0, 20), self.part("SkyBox2D", SkyMaterial=SKIES[kind], SkyIndirectLighting=True, Tint="1,1,1,1"))
        self.add("Sun", (0, 0, 20), self.part("DirectionalLight", LightColor=said([c * power * 2 for c in lin(colour)] + [1]), Shadows=True, SkyColor="0,0,0,0", FogMode="Enabled", FogStrength=1),
                 turn=spin(round_ + 180, up))
        self.add("Haze", (0, 0, 0), self.part("Fog", FogEnabled=True, DistanceEnabled=True, Mode="Exponential", StartDistance=round(clear * .04 * INCH), AttenuationDistance=round(clear * 1.04 * INCH),
                                             MaximumOpacity=.92, ColorSource="SceneSky", SunLightingEnabled=True, SkyAffect=0))
        half = 60 * INCH
        self.add("Reflections", (0, 0, 3), self.part("EnvmapProbe", __version=2, Mode="Realtime", Bounds={"Mins": said([-half] * 3), "Maxs": said([half] * 3)}, UpdateStrategy="OnEnabled", Projection="Box", MultiBounce=False,
                                                    TintColor="1,1,1,1", ZNear=16, ZFar=8192))

    def put(self, model, x, y, turn=0.0, up=0.0, scale=1.0, name=None, tilt=0.0, clear=None):
        """A model of Forge by its name, or any .vmdl or .prefab by its path. turn: degrees to the left; up: metres above the ground.
        clear: its size (deep, wide) in metres, where no grass grows: for a chest that opens, whose bottom the blades would come through."""
        if clear:
            self.cleared.append((x, y, turn, *(v + 2 * LEAN for v in clear)))
        at = (x, y, self.height(x, y) + up)
        folder = f"{self.project.folder}/{self.project.prefix}{model}"
        path = model if "/" in model else None
        found = self.project.assets and self.project.assets / (path or f"{folder}/{self.project.prefix}{model}.prefab")
        if (path or "").endswith(".prefab") or not path and found and found.exists():
            if not found or not found.exists():
                raise SceneError(f"no {path} in Assets")
            root = self.renewed(json.loads(found.read_text(encoding="utf-8"))["RootObject"])
            root.update(Name=name or root["Name"], Position=said(np.array(at) * INCH), Rotation=said(spin(turn, tilt)), Scale=said([scale] * 3), Tags="clutter")
            self.objects.append(root)
        else:
            path = path or f"{folder}/{self.project.prefix}{model}.vmdl"
            if self.project.assets and "/" not in model and not (self.project.assets / path).exists():
                self.missing.append(model)
            self.add(name or model, at, self.part("ModelRenderer", Model=path), self.part("ModelCollider", Model=path, Static=True), turn=spin(turn, tilt), scale=scale, tags="clutter")            # so that no grass grows on it
        self.placed.append((name or model, x, y))
        return self.objects[-1]

    def build(self, kit, plan, x=0.0, y=0.0, turn=0.0, name=None):
        """A building from the pieces of one recipe (recipes/cabin.py), drawn from above, the front (+x) at the top: a list of lines, one letter for each corner,
        each side and each square: ["+-+W+", "|. .|", "+-+D+"] is two squares side by side.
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
                    if what == ".":
                        todo.append(("roof", a, b, 0))
                elif i % 2 == j % 2:
                    if what == "+":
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
        lows = [self.height(p + i * grid / 2, q + j * grid / 2) for p, q in squares for i in (-1, 1) for j in (-1, 1)] or [self.height(x, y)]
        if max(lows) - min(lows) > .06:
            raise SceneError(f"the ground is not level under {name or kit}: ground(flat=[({x:g}, {y:g}, {math.hypot(len(rows), wide) * grid / 4 + 1:.0f})])")
        self.cleared += [(p, q, turn, grid + 2 * LEAN, grid + 2 * LEAN) for p, q in squares]
        first, base = len(self.objects), max(lows)
        for piece, a, b, more in todo:
            if piece != "wall" and piece not in pieces:
                if piece in ("window", "door"):
                    raise SceneError(f"{kit} has no {piece}: {', '.join(sorted(pieces))}")
                continue
            made = self.put(kit if piece == "wall" else f"{kit}_{piece}", x + a * c - b * s, y + a * s + b * c)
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

    def grass(self, per_m2=9, tall=.32, colour="66752f", tip="a3a257", blades=16, far=30, seed=3):
        """Tufts everywhere on what is solid, near the camera only, moved by the wind. tall: metres; far: metres."""
        r = np.random.default_rng(seed)
        kinds = []
        for k in range(3):
            key = f"grass{k + 1}"
            points, uv, normals, colours, faces = [], [], [], [], []
            for _ in range(blades):
                a, off, lean = r.uniform(0, 2 * math.pi), r.uniform(0, .10) ** .8, r.uniform(.15, .75)
                high, wide, tone, phase = tall * r.uniform(.45, 1.1), r.uniform(.004, .008), r.uniform(.05, .95), r.uniform()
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
        tone = (low * .38 + (low * (1 - t[..., None]) + up * t[..., None] - low * .38) * np.clip(t * 2.2, 0, 1)[..., None]) * (.75 + .5 * x[..., None])
        tone = tone * (1 - dry * .6) + np.array(lin("b59d63")) * dry * .6 * (.4 + .6 * t[..., None])
        self.files["grass_color.png"] = (np.clip(tone, 0, 1) * 255).astype(np.uint8)
        self.fill("grass.vmat", (HERE / "templates" / "grass.vmat").read_text(encoding="utf-8"))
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
                 self.part("Tonemapping", ExposureCompensation=(self.sky_said or {}).get("open", 0)), turn=turn, tags="maincamera")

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
        return json.dumps({"__guid": self.id("scene"), "GameObjects": self.objects,
                           "SceneProperties": {"NetworkInterpolation": True, "TimeScale": 1, "WantsSystemScene": True, "Metadata": {"Title": self.name},
                                               "NavMesh": {"Enabled": True, "IncludeStaticBodies": True, "IncludeKeyframedBodies": True, "EditorAutoUpdate": True, "AgentHeight": 64, "AgentRadius": 16,
                                                           "AgentStepSize": 18, "AgentMaxSlope": 40, "ExcludedBodies": "", "IncludedBodies": ""}},
                           "ResourceVersion": 3, "Title": self.name, "Description": None, "__references": [], "__version": 3}, indent=2) + "\n"

    def write(self, assets):
        text = self.text()
        if self.land:
            self.files.update(self.earth(*self.painted))
            self.files["ground_col.obj"] += self.teeth()
        out = assets / self.base
        out.mkdir(parents=True, exist_ok=True)
        for name, v in self.files.items():
            if name.endswith(".png"):
                (out / name).write_bytes(hair.png(v))
            elif name.endswith(".dmx"):
                dmx.mesh(out / name, name[:-4], [], v["points"], v["normals"], v["uv"], v["corners"], None, "grass", v["colours"])
            else:
                (out / name).write_text(v, encoding="utf-8", newline="\n")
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
        return path


def make(project, name, assets):
    import common
    found = {p.stem: p for folder in [HERE / "scenes"] + ([project.root / "forge" / "scenes"] if project.root else []) for p in sorted(folder.glob("*.py"))}
    if name not in found:
        raise SceneError(f"no scene {name}: {', '.join(found) or 'none'}")
    module = common.load(found[name])
    s = Scene(project, name)
    module.scene(s)
    return s, s.write(assets)
