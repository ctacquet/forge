# Forge sbox: guide for AI assistants

Forge sbox turns a short Python recipe into a prop for s&box: shape, five baked textures with wear, collision, distance versions, `.vmdl` and `.vmat`. Parts can move: lids, doors, levers, played by AnimGraph 2. It drives Blender without a window. MIT licence: the tool, its example recipes and the props it makes may be used in commercial games.

It makes objects built from parts (crates, cans, barrels, furniture, pumps, sandbags, chests that open). It also makes four-legged animals, but only from generated pictures: read `ANIMALS.md` (https://forge.ctacquet.com/animals.md) first. It does not make human characters or held weapons: say so rather than trying. It does dress the s&box human and gives it gestures, and it writes whole scenes: see "Clothes and gestures" and "A place to walk in". For a fixed sculpted object (a statue, a rock, a trophy), a finished model from elsewhere can be turned into a prop: see "A finished model, and Tripo".

`README.md` (in French) holds every detail. This file is enough for most props.

## Install

1. Blender (tried with 5.2) and Python 3.10 or newer. On Windows the newest Blender in `Program Files` is found by itself; elsewhere set the `BLENDER` variable to the program. Ask the person before installing Blender.
2. `git clone https://github.com/ctacquet/forge ../forge` from the project's folder: beside the s&box project, not inside it.
3. `pip install -r ../forge/requirements.txt` (numpy, scipy, Pillow).
4. Try it from the project's folder: `python ../forge look weapon_crate`.

## Commands

Run them from the s&box project (the folder that holds the `.sbproj`), or add `--project <folder>`.

| Command | Does |
|---|---|
| `python ../forge list` | the recipes and their variants |
| `python ../forge look NAME` | shape, checks and picture, no textures, nothing written in `Assets`; under a minute |
| `python ../forge look NAME --draw` | also a dimensioned drawing, `.forge/NAME.svg` |
| `python ../forge make NAME` | everything, written in `Assets/models/props/NAME/`; a few minutes |
| `python ../forge make NAME:VARIANT` | one variant; `NAME:all` for the recipe and all of them |
| `python ../forge make NAME --out FOLDER` | the same, elsewhere |
| `python ../forge scene NAME` | a playable `.scene` from `forge/scenes/NAME.py`: ground, grass, light, weather, and the props already made |
| `python ../forge check` | checks the models of the project, without Blender |
| `python ../forge rule "..."` | records a correction from the person; without text, prints them all; with `--here`, for this project only |
| `python ../forge tripo` | whether this person uses Tripo (optional); `tripo yes`, `tripo no` or `tripo forget` saves it on their computer |

The exit code is 1 when a model has an error. The picture is `.forge/NAME.png` in the project.

## How to work

1. Run `rule` without text and read what it prints: the corrections to respect, and the world of the game if it is known.
2. Ask what is missing, once (see "Questions before the first shape").
3. Write `SIZE` and the `PARTS` list first, then the shapes, in `forge/NAME.py` of the s&box project.
4. Run `look`. Correct every error, starting with the first. Then **open the picture and look at it**: the checks do not judge beauty. Do not ask yourself whether it is good: name the worst defect, in one sentence that says where it is, correct that one, and look again. Usual suspects: proportions, a plain block where the real object has a mechanism, a part that hides a marking or holds on nothing, sharp edges without a bevel.
5. After three tries, show the person the picture and name the worst defect that is left, instead of going on.
6. `make` replaces the model of the same name in `Assets`, which may reach players at the next publication. Run it when the person agrees with the shape. Then open the picture again: it now shows the textures, so name the worst defect once more.
7. When the person corrects something, record it at once with `rule`, written as what to do next time: `rule "Handles are round, never square"`.

### Questions before the first shape

Ask only what the request does not say and you cannot look up. One message, five questions at most, each with the answer you would choose, so that "yes" is enough. If the person has already said everything, or tells you to go ahead, ask nothing: take your own answers and say which.

- **Size**: the real dimensions. Look them up and propose them.
- **Model**: a precise one, or a photo? A flat photo without perspective goes in `forge/ref/NAME.front.png` (or `back`, `left`, `right`, `top`): `look` then measures the difference and says where it is.
- **Period and style**, unless the world of the game says it.
- **Condition**: new, used or rusty, and where. What happened to this object? A dent or a missing latch says more than "realistic".
- **What makes it recognisable**: two or three details, and the exact words written on it.

**The world of the game** is asked once per project, with the first object, as one of the five questions: place, period, general condition, what to avoid. Record the answer with `rule --here "World: ..."`. After that a request of one line is enough, and you ask only about the object itself.

**No photo?** If the person has an image generator, offer them this request, once per view, changing the view and the name:

> The [object], seen exactly from the front, flat like a technical drawing, without perspective. The whole object, centred, on a plain white background. Even light, no cast shadow, nothing else in the picture.

One view per picture, never several on a sheet. A generated picture gives a shape, not true dimensions: `SIZE` still comes from the real object.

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
- `f.scatter(small, on, count, gap=, sink=)`: copies strewn over a surface.
- `f.load("part.glb", scale=)`: a shape from `forge/ref/`. Check its licence.
- Flat sketches: `f.rect2d(w, h, r=)`, `circle2d(r)`, `ellipse2d`, `slot2d`, `regpoly2d(n, r)`, `poly2d(*points)`, with `.cut .add .intersect .fillet .chamfer .offset .move .rot`.

### Moves on a solid (they change it and return it)

`move(x, y, z)`, `rot(x, y, z)` in degrees, `scale`, `mirrored("y")`, `at((x, y, z, yaw), ...)` for copies, `bevel(width, segs, edges)`, `grid(step)` then `warp(fn)`, `dent(...)` or `noise(amount, scale)`, `shear(angle)`, `decimate(tris)`, `cut(others)`, `add(others)`, and `smooth_add / smooth_cut / smooth_intersect(other, r=.03)` for a rounded join. `copy()` first to keep the original. Give all the cuts together, `cut(list)`: much faster.

### Parts, markings, collision

- `f.part(solids, look, colour, wear=.5, dirt=.5, rust=0, name=, on=)`: looks are `paint steel gunmetal rust wood plastic rubber cloth burlap concrete`. `on` names what holds it (a part, several, or `"ground"`); a gap over 1 mm is an error.
- `f.mark("TEXT", at, facing, height=)`: stencilled in the texture. `at` is its middle, on the surface; `facing` is `front back left right top`. A logo: `f.mark(image="logo.png", ...)`, the file in `forge/ref/`.
- `f.hull(...)`: the collision, one convex shape per solid. Keep to a few boxes.
- `assert f.clearance(a, b) > .002, "message"`; `f.swing_clear(a, b, origin, axis, deg)` and `f.slide_clear(a, b, way, dist)` give the smallest gap during a movement.

### Parts that move

```python
f.bone("lid", at=(-.286, 0, .36), apart=True)       # turns about this point; everything else follows "root", which stays still
f.part(stave, "wood", bone="lid")                    # the part follows the bone, and so does its collision: f.hull(shape, bone="lid")
f.clip("open", .9, {"lid": [(0, (0, 0, 0)), (.9, (0, -107, 0))]})      # seconds, then degrees about x, y, z
f.clip("close", .7, {"lid": [(0, (0, -107, 0)), (.7, (0, 0, 0))]})
f.toggle("b_open", on="open", off="close")           # or f.play("spin") for a clip that never stops
```

- `apart=True` for what uncovers an inside (lid, door, drawer): the faces hidden under it are kept, and painted as if it were open.
- To slide instead of turning: `{"drawer": dict(move=[(0, (0, 0, 0)), (1, (.3, 0, 0))])}`, in metres. `f.bone(name, at, parent="lid")` hangs a bone on another.
- `f.clip(..., loop=True)` must end where it starts: a jump is an error. A part that dips under the ground is a warning.
- Look at `.forge/NAME_clips.png` (six moments of each clip) and `.forge/NAME_CLIP.gif`.
- Put `NAME.prefab` in the scene. In the game: `Renderer.Animation.Parameters.Set( "b_open", true );`. The older `Renderer.Set( ... )` does nothing here.
- Full example: `recipes/chest.py`.

### Clothes and gestures

The body stays the s&box one, read from the installed game: Forge sbox only writes the garment and the gestures. Read `recipes/field_jacket.py` before starting.

```python
b = f.person()                                       # first
sleeves = [b.across(f"arm_lower_{s}", f"hand_{s}", .92) for s in "LR"]
jacket = f.cloth("torso", "arms", "legs", cuts=[((0, 0, .84), (0, 0, -1)), *sleeves], gap=.012, name="jacket")
f.part(jacket, "cloth", "50543f", bone=b.bones, soft=.02)
b.gesture("wave", 2.4, [(0, {}), (.5, dict(right=(.2, -.3, 1.64), right_fist=0)), (2.4, {})])
```

- `f.cloth` cuts a garment out of the skin of the named zones, `gap` metres away from it. Each cut, (place, direction), removes what lies beyond. Take the next zone too and cut it straight, or the hem follows the skin.
- A gesture is a list of poses in time: the hand goes to a place in metres and the elbow bends by itself. It plays on the upper body while the legs walk: `Parameters.Trigger( "b_wave" )` once, `Set( "b_wave", true )` again and again.
- It also writes a `.clothing` file and a `.prefab`, the dressed human.
- Never copy the body or any other file of the game into a repository or a site.

### A place to walk in

`make` the props first, then `python ../forge scene NAME`.

```python
"""A camp in the rain."""


def scene(s):
    s.ground(size=70, hills=1.1, flat=[(0, 0, 4.6)])     # metres; flat: places kept level
    s.sky("sunrise")                                     # day, overcast, sunrise, night
    s.put("chest", 1.9, -.4, turn=200, clear=(.60, .95))   # clear: no grass through the bottom of the open chest
    s.grass(per_m2=9)
    s.rain(.5)                                           # or s.snow()
    s.player(-4.5, -3, turn=35)
    s.camera(-6.9, -6.2, up=1.7, look=(-.8, 1.0, .8))
```

Heights are above the ground, so nothing floats on a slope. Full example: `scenes/clearing.py`. Only `sunrise` has been looked at in s&box so far.

### What makes a prop look right

- Bevel nearly every edge (2 to 6 mm on metal, 4 mm on boards): light catches it and wear settles there.
- Real objects are made of parts: seams, rims, bolts, hinges, battens. Model those, and leave the grain and scratches to the textures.
- Boards and bags are never identical: use `f.random` for differences of a millimetre or two.
- Two surfaces in the same plane flicker: move one by a millimetre.
- Good examples to read before starting: `recipes/weapon_crate.py` (boards and `PARTS`), `recipes/jerrycan.py` (sheet metal), `recipes/water_pump.py` (joined shapes, sketches), `recipes/barrel.py` (ready-made shapes), `recipes/sandbag_wall.py`.

## A finished model, and Tripo

`f.scan` turns a finished model with its textures (glb, gltf, fbx, obj) into a prop: fewer triangles, right size, its colours, shine and fine relief painted again on the light shape, then the same collision, distance versions and checks as any recipe. The file goes in `forge/ref/`.

```python
"""Stone lion."""
SIZE = (1.10, .52, 1.30)    # what `look` measures, once you agree with it
TRIS = 5000


def make(f):
    f.part(f.scan("stone_lion.glb", 1.30, tris=4500, turn=90), "scan", name="lion", on="ground")
    f.hull(f.box(1.05, .50, .30), f.box(.60, .45, 1.25, at=(.1, 0, 0)))
```

The second argument is its longest side in metres (or three sizes, which stretch it). `turn` brings its front to +x, `at` places it: do it there, because a scan moved afterwards loses its textures, and `make` says so. `wear`, `dirt` and `rust` do nothing on a scan; `f.mark` works, and other parts can stand beside it.

**Tripo is optional.** It is a paid service that makes such models from a picture or a sentence. Forge sbox works fully without it, and never calls it by itself: you do, through its connector.

1. Run `tripo`. "Not asked yet": the first time a shape would need it, ask the person once whether they have a subscription and want to use it, then save `tripo yes` or `tripo no`. "No": do not mention it again; build with shapes, or say it cannot be done.
2. "Yes": use it for what Forge sbox cannot build, or when the person asks. Crates, cans and furniture stay recipes: lighter, sharper, with exact sizes, and free.
3. You need the tools of Tripo's connector (`tripo_image_to_model`, `tripo_text_to_model`, `tripo_export_model`...). Missing? The person adds a custom connector with the address `https://msapi.tripo3d.ai/mcp` and signs in themselves; it uses their Studio credits, without a key. In Claude Code: `claude mcp add --transport http tripo https://msapi.tripo3d.ai/mcp`. Never ask for a password or a key. If they cannot now, go on without it and leave the saved answer as it is.
4. Say the cost in credits before each model and wait for a yes, unless they already gave one. The tools never show the price nor the balance: say it is an estimate (about 55 for HD v3.1 with 4K textures, December 2026) and that the Studio page shows the real one. Every try is paid at full price: never start again because an answer is late, look the task up first with its `idempotency_key`.
5. Pictures: `tripo_create_image_upload_grant` (type and exact size in bytes), then an HTTP PUT of the file with the headers it returns, then its `object_key` as `front`, `left`, `back` or `right` of `tripo_multiview_to_model` (no top view). One picture: `tripo_image_to_model`.
6. Ask for `texture` and `pbr`, one object, without a base or a ground. Then `tripo_get_model_task` until `success` (a minute or two), `tripo_export_model` in glb, and `tripo_get_model_export` with the `export_id` for the link. Save the file at once in `forge/ref/NAME.glb`: the link expires. Tripo refuses downloads from cloud servers: there, the person opens the link in their own browser. Never write the link in a file.
7. Leave the reduction of triangles to `scan`, it is free: a boar of 992,000 triangles still looked right at 19,500. Blender 5.2 opens Tripo's compressed glb as it is.
8. Then write the recipe above, and `look`. From front, left and back pictures, the front was already at +x (`turn=0`). Look closely at what is thin: ears and tufts of hair become jagged.

**A scan that moves.** A finished model of a four-legged animal can go on the bones of `f.quadruped`, with its walk, run, attack and death:

```python
b = f.quadruped(hips=..., chest=..., neck=..., head=..., nose=..., tail=..., hind=(left, right), front=...)
f.part(f.scan("boar.glb", 1.54, tris=19500), "scan", bone=[*b.bones, "tail"], soft=b.soft)
b.idle(); b.walk(.40); b.run(.55); b.attack(); b.death(); b.play()
```

Measure the joints on the scan itself, from the side and from the front: they must be inside the legs. `hind` and `front` take one leg, (top, middle, ankle, sole), mirrored for the other side, or both, (left, right), when the model stands with one foot ahead. It must stand on four separate legs, its tail away from the body. In the game `b_dead` is for one shot standing, `b_dead_run` for one shot at a run: stop moving it then, the clip carries it forward, and leave `move_groundspeed` as it is for .3 s. Look at the clips from the side: a joint in the wrong place shows at the knees. The mouth and the ears stay still. Its collision: a few `f.hull(..., bone=...)`, as in `recipes/boar.py`.

Before a model goes in a published game, the person checks that their Tripo plan allows commercial use. The same goes for the licence of any other downloaded model.

## Errors

| Message | Meaning |
|---|---|
| `touches nothing` | a piece in mid-air |
| `stands ... mm off` | a part does not reach the one that holds it |
| `flickers` | two surfaces in the same place |
| `inside out` | a piece turned the wrong way |
| `meant` | wrong size compared with `SIZE` |
| `PARTS: no ...` | a planned part is missing |
| `marking ... falls on the model` | a marking beside the object |
| `the cut by ... removes nothing` | the cutting shape misses |
| `moved or bent after f.scan` | place a scan with its own `turn=` and `at=` |
| `the result leaks` | two shapes share a face: move one by a millimetre |

Warnings (too many triangles, stretched texture, collision far from the drawing) are worth reading, but do not stop anything.

## Project settings

Optional `forge.json` beside the `.sbproj`: `folder` (where models go, `models/props` by default), `prefix` (start of the names), `material` (your own `.vmat` template), `metal` (`false` if your shader ignores metal), `recipes` (`forge` by default). See `examples/own_shader/`.

In s&box, look at the prop in a scene with a sky: without reflections, metal is black.
