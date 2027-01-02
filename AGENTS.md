# Forge sbox: guide for AI assistants

Forge sbox turns a short Python recipe into a prop for s&box: shape, five baked textures with wear, collision, distance versions, `.vmdl` and `.vmat`. It drives Blender without a window. MIT licence: the tool, its example recipes and the props it makes may be used in commercial games.

This page is enough for an object built from parts (crate, can, barrel, furniture, pump, sandbags). Read more only when the object needs it, with `python ../forge help WORD`:

| Word | When |
|---|---|
| `moving` | a lid, a door, a lever: parts that move, played by AnimGraph 2 |
| `falling` | things that pile up, spill or collapse: worked out by physics, still or played in the game |
| `sculpting` | a carved head, a rock, a mask, a root: strokes of a brush on a solid, as on clay |
| `hanging` | a real cloth over things, a curtain, a flag; a rope, a cable or a chain that hangs |
| `scan` | a statue, a rock, a trophy: a finished model from elsewhere made into a prop, Tripo (optional, paid) to generate it, SkinTokens (optional, free) to find the joints of one that moves |
| `characters` | a robot or a creature with its own skeleton: any number of legs, arms, wheels; walks, runs, falls, playable |
| `acting` | a blow, a gesture, a reaction: poses, timing, weight, the shapes of a hand. Read it before writing any `act` or `gesture` |
| `clothes` | a garment or a gesture for the s&box human |
| `held` | a weapon, a tool, a flask: what a player holds, with both hands and its movements |
| `building` | walls, windows, doors, floors, roofs that fit together on a grid, and a building from its plan |
| `plants` | a tree, a fir, a bush, a fern, grass, moved by the wind |
| `scenes` | a whole place to walk in: ground, woods, paths, light, a camp |
| `animals` | a four-legged animal, only from generated pictures |
| `pictures` | a picture on a part (poster, tiles) or cut by its transparency (fence, lace, leaves); a reference, an icon or a ground texture from an image generator: the request, and what to check |
| `render` | a fine picture or a film of a finished model, to show it: site, icon, trailer |
| `settings` | `forge.json`: folder, prefix, your own shader |
| `bevel`, `sweep`, `mark`... | one function: its arguments and what it does. Ask this rather than reading the code |

It does not make human bodies (only clothes and gestures for the one of s&box): say so rather than trying. `README.md` is the same in French, for people: no need to read it.

## Install

1. Blender (tried with 5.2) and Python 3.10 or newer. On Windows the newest Blender in `Program Files` is found by itself; elsewhere set the `BLENDER` variable to the program. Ask the person before installing Blender.
2. Download https://github.com/ctacquet/forge/releases/latest/download/forge.zip (about 3 MB) and unzip it in the folder that holds the s&box project, beside the project and not inside it: the zip holds one folder, so `../forge/AGENTS.md` must then exist. To update, unzip the newer one over it: `RULES.md`, the person's corrections, is not in the zip and stays.
3. `pip install -r ../forge/requirements.txt`, then try `python ../forge look weapon_crate`.

## Commands

`python ../forge ...`, from the s&box project (the folder that holds the `.sbproj`), or with `--project <folder>`. Exit code 1: a model has an error.

| Command | Does |
|---|---|
| `list` | the recipes and their variants |
| `look NAME` | shape, checks and picture, no textures, nothing written in `Assets`; under a minute. The second time, it says only what changed (`--fresh`: everything) |
| `make NAME` | everything, written in `Assets/models/props/NAME/` (or `--out FOLDER`); a few minutes |
| `NAME:VARIANT`, `NAME:all` | one variant; the recipe and all of them, with one picture of them together: open only that one |
| `--page` | with `look` or `make`: also `.forge/NAME.html`, the model to turn round in a browser, one file that works offline and can be sent |
| `--draw` | with `look` or `make`: also a dimensioned drawing, `.forge/NAME.svg` |
| `render NAME` | a picture to show, or a film with `--film turn` or `--film CLIP`, of any finished model; try `--quality draft` first |
| `back NAME` | with a flat picture of the real thing: puts back the recipe of the best try; `back NAME 3`, of try 3 |
| `fetch WORDS` | searches photographed models, surfaces and skies, free of any right (CC0); `fetch NAME` brings one into `forge/ref/` |
| `scene NAME` | a place to walk in, from `forge/scenes/NAME.py`: `help scenes` |
| `check` | checks the models of the project, without Blender |
| `lod` | sets again the far versions of the models of the project (or of `NAME`), without making them again: for those made before 26/12/2026 |
| `rule "..."` | records a correction from the person; without text, prints them all; with `--here`, for this project only |

## How to work

1. Run `rule` without text and read what it prints: the corrections to respect, and the world of the game if it is known.
2. Ask what is missing, once (see below).
3. Write `SIZE` and the `PARTS` list first, then the shapes, in `forge/NAME.py` of the s&box project. Afterwards edit only the lines that change.
4. Run `look`. Correct every error, starting with the first, before opening any picture. Then **open `.forge/NAME.png` and look at it**: the checks do not judge beauty. Do not ask yourself whether it is good: name the worst defect, in one sentence that says where it is, correct that one, and look again. Usual suspects: proportions, a plain block where the real object has a mechanism, a part that hides a marking or holds on nothing, sharp edges without a bevel.
5. Without a flat picture of the real thing: after three tries, show the person the picture (or the `--page`) and name the worst defect that is left, instead of going on.
   With one (`forge/ref/NAME.front.png`...), go on alone as long as `look` says `go on`, one correction at a time. It keeps the recipe of each try: when it says that an earlier one stays the best, run `back NAME` before the next correction. When it says `stop here`, go back to the best and show it. The lines marked `inside` are hints: open `.forge/NAME.compare.png` and check that they are not a reflection, a scratch or a word. With a coloured picture, once the shape is right and agreed, go on the same way for the colours with `make NAME --out .forge/colours`, which leaves `Assets` alone (`look` has no textures): each line marked `colours` gives a place, the model's colour there and the reference's. The one to write in the recipe is near the second, and wear, rust and shadows of the picture also count: change one part's colour, or its `wear`, `rust` or `dirt`, at a time. The measure knows nothing of beauty: still look at the picture each time, and never spoil a part to gain a few tenths.
6. `make` replaces the model of the same name in `Assets`, which may reach players at the next publication. Run it when the person agrees with the shape. Then open the picture again: it now shows the textures, so name the worst defect once more.
7. When the person corrects something, record it at once with `rule`, written as what to do next time: `rule "Handles are round, never square"`.

### Questions before the first shape

Ask only what the request does not say and you cannot look up. One message, five questions at most, each with the answer you would choose, so that "yes" is enough. If the person has already said everything, or tells you to go ahead, ask nothing: take your own answers and say which.

- **Size**: the real dimensions. Look them up and propose them.
- **Model**: a precise one, or a photo? A flat photo without perspective goes in `forge/ref/NAME.front.png` (or `back`, `left`, `right`, `top`): `look` then measures the difference and says where it is.
- **Period and style**, unless the world of the game says it.
- **Condition**: new, used or rusty, and where. What happened to this object? A dent or a missing latch says more than "realistic".
- **What makes it recognisable**: two or three details, and the exact words written on it.

**The world of the game** is asked once per project, with the first object, as one of the five questions: place, period, general condition, what to avoid. Record the answer with `rule --here "World: ..."`. After that you ask only about the object itself.

**No photo?** If the person has an image generator, offer them this request, once per view, changing the view and the name:

> The [object], seen exactly from the front, flat like a technical drawing, without perspective. The whole object, centred, on a plain white background. Even light, no cast shadow, nothing else in the picture.

One view per picture; for its look rather than its shape, and what to check before using it: `help pictures`. A generated picture gives a shape, not true dimensions: `SIZE` still comes from the real object.

## Write a recipe

Metres. x forward, y left, z up, standing on z = 0. The first line says what the object is.

```python
"""Small ammo box."""
SIZE = (.30, .15, .19)      # checked: the model must measure this
TRIS = 1500                 # budget; over it is a warning
SURFACE = "metal"           # sound of steps and bullets: a surface s&box knows
DENSITY = 900               # texture pixels per metre (700 by default)
PARTS = [                   # name, how many, size of one, middle of them all, colour, look
    ("body", 1, (.30, .15, .17), (0, 0, .085), "4a5238", "paint"),
    ("lid", 1, (.30, .15, .03), (0, 0, .175), "4a5238", "paint"),
]
VARIANTS = {"sand": dict(colour="a8916c")}      # small letters go to make(), capitals replace a setting


def make(f, colour="4a5238"):
    body = f.box(.30, .15, .17).bevel(.006, 2)
    body.cut(f.box(.2, .02, .05, at=(0, .075, .06)))
    f.part(body, "paint", colour, wear=.6, rust=.3, name="body", on="ground")
    f.part(f.box(.30, .15, .03, at=(0, 0, .16)).bevel(.004), "paint", colour, wear=.8, name="lid", on="body")
    f.mark("CAL .50", (0, .075, .134), "left", height=.024)
    f.hull(f.box(.30, .15, .19))
```

### Shapes (they return a solid)

- `f.box(sx, sy, sz, at=)`: `at` is the middle of its foot. `f.cyl(r, h, at=, axis="z", r2=, segs=24)`: it stands on `at`, along the axis.
- `f.lathe([(radius, height), ...], segs)`: a profile turned round z.
- `f.outline(points or sketch, depth, at=, plane="xz")`: a flat outline given a thickness. `xz` seen from the side, `xy` from above, `yz` from the front.
- `f.tube(path, r, segs, bend=, cap="flat")`, `f.sweep(sketch, path, bend=, closed=)`: a round bar, or a profile, along points.
- Ready-made: `f.barrel`, `f.rope`, `f.basket` (each returns several lists of solids), `f.sack`, `f.tarp`, `f.cover`.
- `f.drape(w, h, at, on=crates)`: a cloth that really falls on things, or hangs by its `pin`. `f.hang(a, b, slack)`: the path of a rope or a chain between two points; `f.chain(path)`: its links. `help hanging`.
- `f.scatter(small, on, count, gap=, sink=)`: copies strewn over a surface.
- `f.drop(solids, on=bowl)`: they fall and lie where they end: `help falling`.
- `f.plane(w, h, at=, facing=)`: thin, seen from both sides, for a picture: `help pictures`.
- `f.load("part.glb", scale=)`: a shape from `forge/ref/`. Check its licence.
- Flat sketches: `f.rect2d(w, h, r=)`, `circle2d(r)`, `ellipse2d`, `slot2d`, `regpoly2d(n, r)`, `poly2d(*points)`, with `.cut .add .intersect .fillet .chamfer .offset .move .rot`.

### Moves on a solid (they change it and return it)

`move(x, y, z)`, `rot(x, y, z)` in degrees, `scale`, `mirrored("y")`, `at((x, y, z, yaw), ...)` for copies, `bevel(width, segs, edges)`, `grid(step)` then `warp(fn)`, `dent(...)` or `noise(amount, scale)`, `shear(angle)`, `decimate(tris)`, `cut(others)`, `add(others)`, and `smooth_add / smooth_cut / smooth_intersect(other, r=.03)` for a rounded join, `sculpt(strokes...)` for what has no flat face: `help sculpting`. `copy()` first to keep the original. Give all the cuts together, `cut(list)`: much faster.

### Parts, markings, collision

- `f.part(solids, look, colour, wear=.5, dirt=.5, rust=0, name=, on=)`: looks are `paint steel gunmetal rust wood plastic rubber cloth burlap leather concrete`, `glass` and `frosted` (seen through: a closed solid, not a hollow one) and `light` (shines). `on` names what holds it (a part, several, or `"ground"`); a gap over 1 mm is an error.
- `f.part(..., glow=1.5)`: any part shines (.5 a dial, 1.5 a screen, 4 a bulb). `f.light(at, colour, radius=)`: it also lights what is around, and the model then has a `NAME.prefab`: put that in the scene. To switch it off in the game: `renderer.MaterialGroup = "off"` and disable the light.
- `f.part(..., moss=.6, dust=.4)`: on what faces the sky only. Moss for what stays outside, dust for what nobody touches.
- `f.part(..., chips=.5)`: edges really broken, seen in the outline, on `concrete` (stone and brick too) and `wood` (splinters). Off unless you ask: for what was hit, dropped or left to rot, not for every object. .25 a few knocks, .5 worn out, 1 a ruin. It takes 400 to 4000 triangles a solid: count them in `TRIS`, and spare it for the large pieces when there are many. `solid.chip(...)` does it on one shape, with its depth and its triangles.
- `f.part(..., photo="brick.jpg", tile=.6)`: a picture of `forge/ref/` gives the colour; what is transparent in a png is a hole.
- `f.part(..., photo="stone")`: a photographed surface that comes with Forge, dyed so that the colour is its mean: `"stone"`, `"wood"` (its grain follows each board), `"brushed"` (for bare steel), `"leather"` (the look leather wears it by itself). Use them on what is seen from near: they look truer than the painted looks.
- `f.mark("TEXT", at, facing, height=)`: stencilled in the texture. `at` is its middle, on the surface; `facing` is `front back left right top`. A logo: `f.mark(image="logo.png", ...)`, the file in `forge/ref/`.
- `f.hull(...)`: the collision, one convex shape per solid. Keep to a few boxes.
- `assert f.clearance(a, b) > .002, "message"`; `f.swing_clear(a, b, origin, axis, deg)` and `f.slide_clear(a, b, way, dist)` give the smallest gap during a movement.

### What makes a prop look right

- Bevel nearly every edge (2 to 6 mm on metal, 4 mm on boards): light catches it and wear settles there.
- Real objects are made of parts: seams, rims, bolts, hinges, battens. Model those, and leave the grain and scratches to the textures.
- Boards and bags are never identical: use `f.random` for differences of a millimetre or two.
- Two surfaces in the same plane flicker: move one by a millimetre.
- Before starting, read the one example nearest to your object, not all of them, in `recipes/`: `weapon_crate.py` (boards and `PARTS`), `jerrycan.py` (sheet metal), `water_pump.py` (joined shapes, sketches), `barrel.py` (ready-made shapes), `sandbag_wall.py`, `chest.py` (opens), `lantern.py` (glass, light, moss), `road_block.py` (broken edges), `robot.py` and `crawler.py` (characters), `wire_fence.py` (a picture with holes), `apple_bowl.py` and `brick_wall.py` (falling), `stone_guardian.py` (sculpted), `covered_crates.py` (cloth), `hanging_sign.py` (chains), `log_cabin.py` (a building), `firewood.py`.

## Errors

An error names the part or the line. What is not obvious: `touches nothing` is a piece in mid-air; `flickers`, two surfaces in the same place; `inside out`, a piece turned the wrong way; `meant`, a size other than `SIZE`; `the result leaks`, two shapes that share a face: move one by a millimetre. Warnings are worth reading, but do not stop anything.

Far versions start 40 m from the surface of the model, then 120 m. If one shows from nearer, `check` says so and `lod` corrects it; never leave `switch_threshold` at 0 in a `.vmdl` with several versions: s&box would simplify the model 1 to 5 m away, and the colours of small parts would go.

In s&box, look at the prop in a scene with a sky: without reflections, metal is black. An editor left open while `make` runs again may keep the old relief of a model in memory: open it again before judging a surface.
