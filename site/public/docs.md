# Forge sbox: guide for AI assistants

Forge sbox turns a short Python recipe into a prop for s&box: shape, five baked textures with wear, collision, distance versions, `.vmdl` and `.vmat`. It drives Blender without a window. MIT licence: the tool, its example recipes and the props it makes may be used in commercial games.

This page is enough for an object built from parts (crate, can, barrel, furniture, pump, sandbags). Read more only when the object needs it, with `python ../forge help WORD`:

| Word | When |
|---|---|
| `moving` | a lid, a door, a lever: parts that move, played by AnimGraph 2 |
| `scan` | a statue, a rock, a trophy: a finished model from elsewhere made into a prop, Tripo (optional, paid) to generate it, SkinTokens (optional, free) to find the joints of one that moves |
| `characters` | a robot or a creature with its own skeleton: any number of legs, arms, wheels; walks, runs, falls, playable |
| `clothes` | a garment or a gesture for the s&box human |
| `held` | a weapon, a tool, a flask: what a player holds, with both hands and its movements |
| `building` | walls, windows, doors, floors that fit together on a grid, and a building from its plan |
| `plants` | a tree, a fir, a bush, moved by the wind |
| `scenes` | a whole place to walk in |
| `animals` | a four-legged animal, only from generated pictures |
| `pictures` | a reference, an icon or a ground texture from an image generator: the request, and what to check |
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
| `look NAME` | shape, checks and picture, no textures, nothing written in `Assets`; under a minute |
| `make NAME` | everything, written in `Assets/models/props/NAME/` (or `--out FOLDER`); a few minutes |
| `NAME:VARIANT`, `NAME:all` | one variant; the recipe and all of them, with one picture of them together: open only that one |
| `--page` | with `look` or `make`: also `.forge/NAME.html`, the model to turn round in a browser, one file that works offline and can be sent |
| `--draw` | with `look` or `make`: also a dimensioned drawing, `.forge/NAME.svg` |
| `render NAME` | a picture to show, or a film with `--film turn` or `--film CLIP`, of any finished model; try `--quality draft` first |
| `check` | checks the models of the project, without Blender |
| `lod` | sets again the far versions of the models of the project (or of `NAME`), without making them again: for those made before 26/12/2026 |
| `rule "..."` | records a correction from the person; without text, prints them all; with `--here`, for this project only |

## How to work

1. Run `rule` without text and read what it prints: the corrections to respect, and the world of the game if it is known.
2. Ask what is missing, once (see below).
3. Write `SIZE` and the `PARTS` list first, then the shapes, in `forge/NAME.py` of the s&box project. Afterwards edit only the lines that change.
4. Run `look`. Correct every error, starting with the first, before opening any picture. Then **open `.forge/NAME.png` and look at it**: the checks do not judge beauty. Do not ask yourself whether it is good: name the worst defect, in one sentence that says where it is, correct that one, and look again. Usual suspects: proportions, a plain block where the real object has a mechanism, a part that hides a marking or holds on nothing, sharp edges without a bevel.
5. After three tries, show the person the picture (or the `--page`) and name the worst defect that is left, instead of going on.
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
- `f.scatter(small, on, count, gap=, sink=)`: copies strewn over a surface.
- `f.load("part.glb", scale=)`: a shape from `forge/ref/`. Check its licence.
- Flat sketches: `f.rect2d(w, h, r=)`, `circle2d(r)`, `ellipse2d`, `slot2d`, `regpoly2d(n, r)`, `poly2d(*points)`, with `.cut .add .intersect .fillet .chamfer .offset .move .rot`.

### Moves on a solid (they change it and return it)

`move(x, y, z)`, `rot(x, y, z)` in degrees, `scale`, `mirrored("y")`, `at((x, y, z, yaw), ...)` for copies, `bevel(width, segs, edges)`, `grid(step)` then `warp(fn)`, `dent(...)` or `noise(amount, scale)`, `shear(angle)`, `decimate(tris)`, `cut(others)`, `add(others)`, and `smooth_add / smooth_cut / smooth_intersect(other, r=.03)` for a rounded join. `copy()` first to keep the original. Give all the cuts together, `cut(list)`: much faster.

### Parts, markings, collision

- `f.part(solids, look, colour, wear=.5, dirt=.5, rust=0, name=, on=)`: looks are `paint steel gunmetal rust wood plastic rubber cloth burlap concrete`, `glass` and `frosted` (seen through: a closed solid, not a hollow one) and `light` (shines). `on` names what holds it (a part, several, or `"ground"`); a gap over 1 mm is an error.
- `f.part(..., glow=1.5)`: any part shines (.5 a dial, 1.5 a screen, 4 a bulb). `f.light(at, colour, radius=)`: it also lights what is around, and the model then has a `NAME.prefab`: put that in the scene. To switch it off in the game: `renderer.MaterialGroup = "off"` and disable the light.
- `f.part(..., moss=.6, dust=.4)`: on what faces the sky only. Moss for what stays outside, dust for what nobody touches.
- `f.mark("TEXT", at, facing, height=)`: stencilled in the texture. `at` is its middle, on the surface; `facing` is `front back left right top`. A logo: `f.mark(image="logo.png", ...)`, the file in `forge/ref/`.
- `f.hull(...)`: the collision, one convex shape per solid. Keep to a few boxes.
- `assert f.clearance(a, b) > .002, "message"`; `f.swing_clear(a, b, origin, axis, deg)` and `f.slide_clear(a, b, way, dist)` give the smallest gap during a movement.

### What makes a prop look right

- Bevel nearly every edge (2 to 6 mm on metal, 4 mm on boards): light catches it and wear settles there.
- Real objects are made of parts: seams, rims, bolts, hinges, battens. Model those, and leave the grain and scratches to the textures.
- Boards and bags are never identical: use `f.random` for differences of a millimetre or two.
- Two surfaces in the same plane flicker: move one by a millimetre.
- Before starting, read the one example nearest to your object, not all of them, in `recipes/`: `weapon_crate.py` (boards and `PARTS`), `jerrycan.py` (sheet metal), `water_pump.py` (joined shapes, sketches), `barrel.py` (ready-made shapes), `sandbag_wall.py`, `chest.py` (opens), `lantern.py` (glass, light, moss), `robot.py` and `crawler.py` (characters).

## Errors

An error names the part or the line. What is not obvious: `touches nothing` is a piece in mid-air; `flickers`, two surfaces in the same place; `inside out`, a piece turned the wrong way; `meant`, a size other than `SIZE`; `the result leaks`, two shapes that share a face: move one by a millimetre. Warnings are worth reading, but do not stop anything.

Far versions start 40 m from the surface of the model, then 120 m. If one shows from nearer, `check` says so and `lod` corrects it; never leave `switch_threshold` at 0 in a `.vmdl` with several versions: s&box would simplify the model 1 to 5 m away, and the colours of small parts would go.

In s&box, look at the prop in a scene with a sky: without reflections, metal is black.

The topics that `help WORD` prints follow, one after the other; `animals` is at https://forge.ctacquet.com/animals.md.

<!-- help building -->
# Walls, corners, doors that fit together

A kit is one recipe: the wall is its plain model, the other pieces are its `VARIANTS`. Read `recipes/cabin.py` before writing one. `make cabin:all` makes the eight pieces.

```python
U = .0254                    # one unit of the s&box editor
GRID = 96 * U                # from one post to the next: the pieces fall on the grid of the editor
VARIANTS = {"door": dict(piece="door", SIZE=(...)), "post": dict(piece="post", SIZE=(...))}

f.joint("wall end", (0, LONG / 2, 0), (0, 1, 0))                    # in the wall: it stops here, on the left
f.joint("wall end", (0, POST / 2, 0), (0, 1, 0), wider=True)        # in the post: a wall comes against this face
```

- **`f.joint(name, at, way)`** says where a piece stops. It must reach that plane to the millimetre and not pass it (error), and have there the same section as the pieces of the same name made before (warning, which says where). `wider=True`: anything smaller may come against it.
- Walls are centred on the lines of the grid, the outside towards +x, and go from the face of a post to the face of the next: one post then serves every corner, T and end. A floor or a roof is one whole square.
- When there is a step at the door, its opening goes up to 2.32 m at least: s&box lifts the player 46 cm to climb, and a lower lintel stops the head.
- The same heights everywhere: floor, top of the walls, bottom and top of the openings. The numbers go at the top of the recipe, once.
- A change to a joint means making every piece again: `look KIT:all` first.
- In the editor, set the grid to 32 or 16 units and drop the pieces: their origin is in the middle, on the ground. Put the `.prefab` of the door, not its `.vmdl`, or it does not open.

In a scene, a plan is enough:

```python
s.ground(size=60, flat=[(0, 0, 6)])
s.build("cabin", ["+-+W+",          # the front (+x) at the top, one letter for each corner, side and square
                  "W. .|",          # + post   - | wall   W window   D door
                  "+ + +",          # . floor under a roof   , floor in the open   space: nothing
                  "|. .|",
                  "+-+D+"], x=0, y=0, turn=20)
```

It turns the outside of each wall away from the floor, and adds the roof, its rim and its corners when the kit has pieces called `roof`, `rim`, `cap`.

<!-- help characters -->
# Characters of any skeleton

A robot, a drone on wheels, a machine with six legs: anything that is not the human of s&box (`help clothes`) nor a four-legged animal (`help animals`).
You say where its joints are and hang parts on them. Forge works out its walk, run, jump, blow and falls, and writes a player prefab.
Examples: `recipes/robot.py` (two legs, arms, pistons), `recipes/crawler.py` (six legs, one arm, an antenna). Read the nearer one.

```python
c = f.creature((0, 0, .98))                                  # the place of its body bone, metres, x ahead
c.bone("chest", (0, 0, 1.12), tip=(0, 0, 1.5))               # chest, neck and head are known by the ready-made movements
c.bone("head", (0, 0, 1.62), "chest", tip=(0, 0, 1.85))
c.leg("leg", [(0, .14, .95), (.05, .16, .52), (-.05, .16, .12), (0, .16, 0)], toe=.18, heel=.1)      # hip, knee, ankle, sole
c.arm("arm", [(0, .28, 1.45), (-.04, .36, 1.15), (.06, .38, .88), (.08, .38, .72)])                  # shoulder, elbow, wrist, fingers
c.part(c.hang(f.box(.12, .10, c.long("leg_1"), at=(0, 0, -c.long("leg_1"))).bevel(.01), "leg_1"), "paint", "c98a1b", bone="leg_1", name="thigh")
c.hull(f.box(.4, .5, .5, at=(0, 0, 1.1)), bone="chest")      # what shots hit
c.act("greet", 2, [(0, {}), (.5, dict(arm_r=(.15, -.45, 1.75), arm_r_point=(0, 0, 1))), (2, {})])
c.moves(walk=1.25, run=3.4)                                  # last: it falls on its parts
```

- **Left and right**: say the left only (y above 0); the right is its mirror. Parts on `leg_1` go on both. `both=True` for two parts on a single bone (ears), `pair=False` for one thing off the middle.
- **Limbs**: as many legs as you like, with as many joints. A leg must be a little bent at rest: that says which way it folds. `foot=False` for a leg that ends in a point.
- **Also**: `c.wheel(name, at, r)`, `c.tail(name, points)` (antenna, cable, tentacle), `c.piston(name, foot=(bone, place), head=(bone, place))`, whose bones are `name_a` and `name_b`.
- **`c.hang(solid, bone)`** lays a part drawn hanging down from (0, 0, 0) along its bone.
- **`c.act(name, seconds, keys)`**: a movement of its own. An arm takes the place of its wrist, a bone takes degrees, a leg takes metres. What a key does not say is at rest there. Call it "attack" to replace the ready-made blow.
- **`machine=False`** in `f.creature`: something alive, softer, which breathes.
- Not walking right? `c.walk(speed, reach=, lift=, lean=)`, `c.run`, `c.gait` one by one instead of `c.moves`; then `c.death()` and `c.play()`.
- A creature that is alive starts from pictures of it, as animals do: `help animals`. Never from memory.

## Look

`look NAME` films each movement in `.forge/NAME_clips.png`. Look at the feet, at parts that go through each other, and at the end of both falls. The backward and sideways gaits are filmed by `make` only, the diagonal ones never.

## In the game

- `NAME_player.prefab` is a player: put it in the scene and press play. In a Forge scene: `s.player(0, 0, body="NAME")`.
- The PlayerController of s&box says by itself how it goes and where it looks. The rest is yours: `Renderer.Animation.Parameters.Trigger( "b_attack" );`, `b_greet` or any other `act`.
- `Set( "b_dead", true )` makes it fall where it stands, `b_dead_run` at a run. The ground is taken as flat. Cut the controls then (`UseInputControls = false`): the PlayerController would go on moving it. After a fall at a run the body lies up to 2 m ahead of its collider.
- For a creature that you move yourself, use `NAME.prefab` and set `move_x` (ahead) and `move_y` (to the right), in inches per second.

<!-- help clothes -->
# Clothes and gestures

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

<!-- help held -->
# Weapons, tools and what a hand holds

One recipe makes the object, both hands on it, its movements in the first person, and how others see it carried. The arms and the body stay s&box's: read in the installed game, never copied. s&box must be installed (`"game"` in `forge.json` when it is not found).

Draw the object **as it is held**: x forward (the barrel, the edge of an axe), z up (the handle), life size. Then, after all the parts:

```python
h = f.held("pistol", grip=(-.0395, 0, .0985), trigger=(.041, 0, .083), muzzle=(.16, 0, .122), eject=(.05, -.012, .127), sight=(-.036, 0, .140))
h.fire(slide="slide", back=.034, hammer=("hammer", -38), trigger=("trigger", 12))      # names of bones, metres, degrees
h.reload("magazine", way=(-.21, 0, -1), out=.13, seconds=1.8)
```

- Kinds: `pistol smg rifle shotgun melee melee_two_handed item`.
- `grip`: for a gun, the hollow between thumb and index, at the top of the back of the handle. For the others, the middle of the handle, in the fist.
- `trigger`: its front, for the index. `sight`: the top of the rear sight, brought before the eye by attack2. `muzzle`, `eject`: the flash and the cases.
- `left=(x, y, z)`: under the fore-end; needed by smg, rifle and shotgun. `left=False`: one hand.
- What moves by itself is a bone with `apart=True`: slide, hammer, trigger, magazine. The magazine's bone needs `tip=` at its foot: the left hand takes it there.
- The fingers close until they touch the object. Forge finds their angles: move the grip, not the fingers. On a sloping stock the hand leans by itself; its top must be 3 cm under the line of sight, or the hand hides it when aiming (a warning says so).

| Movement | Does |
|---|---|
| `h.fire(slide=, back=, hammer=, trigger=, pump=, seconds=)` | a shot, the same aimed, and the click of an empty gun; `pump=("pump", .08)`: the left hand works the fore-end |
| `h.reload("magazine", way=, out=, seconds=)` | the left hand takes it out and brings another |
| `h.swing(seconds=, hit=)` | a blow from the right, then one from the left; `hit`: when it lands |
| `h.use(mouth=, seconds=, tip=, moves=)` | brought to the mouth and tipped; `moves`: a cap that opens |
| `h.action("inspect", 2, [(0, {}), (.5, dict(rot=(0, 0, 40))), (2, {})])` | your own, played by `b_inspect` |

Idle, deploy, holster, sprint and aim are always there. A key of `action` may say `move`, `rot`, `left`, `left_rot`, `left_open`, `right`, `right_open`, `squeeze`, `parts={bone: (degrees, metres)}`.

- Seen thirty centimetres from the eye: `DENSITY = 3200` to `5000`, `WEAR_WIDTH = .0015`, bevels of .5 to 2 mm, 5,000 to 10,000 triangles.
- **Open `.forge/NAME_held.png`**: in the first person, aimed or striking, both sides of the hand, and a body carrying it. Then `NAME_clips.png` and `NAME_CLIP.gif`. Usual suspects: a finger through the object, a hand too low, an object that fills the view (`view=(x, y, z)`, the grip from the eye; `tilt=`).
- Written: `NAME.vmdl` (on the ground, and in the hand of others), `NAME_v.*` (the first person), `NAME_vm.prefab`, `NAME_wm.prefab`, and `NAME.prefab`, the one to use. `Code/ForgeHeld.cs` is put once in the project: it is yours to change.
- To try it: `s.player(0, 0, third=False, holds=("service_pistol", "hatchet"))` in a scene (`help scenes`).
- In the game: `NAME.prefab` in `StartingItems` of a `BaseInventoryComponent` on the player. Damage, ammunition and rate are on the prefab; for a flask, `ForgeHeld.OnUsed` is called at the sip. The keys 1 to 9 change objects (`SlotKeys`). It drives `b_attack`, `b_reload`, `b_sprint` and `ironsights` by itself.
- Known limit: with a high sun behind the player, the shadow of the body falls on the hand and the object. No setting removes it and keeps the shadow on the ground.
- Sounds are not made: give `AttackSound` and the others on the prefab.
- Examples: `recipes/service_pistol.py`, `recipes/hatchet.py`, `recipes/canteen.py`.

<!-- help moving -->
# Parts that move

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

<!-- help pictures -->
# Pictures from an image generator

For a reference when there is no photo, a logo, an icon, or a ground texture for a map. An animal has its own requests: `help animals`.

**Cost.** First what the person's subscription already includes, then a free tool. Ask before anything that spends credits: say the price of one picture and wait for a yes. An access that refuses or has reached its limit: stop and say so, do not try again in a loop.

## The request

In English, one object per picture, replacing what is between brackets:

> Photorealistic [object], [material and colour], [wear], game prop reference, three-quarter view, single object, whole object visible and centered, no text or logo, soft even studio lighting, no cast shadow, transparent background, square format.

- A series keeps exactly the same words: only the object, the material and the wear change.
- A game that is not photorealistic: replace the first word with its style, the same for all.
- A ground or wall texture: replace everything after the wear with `seamless tileable texture, flat orthographic top-down view, even lighting, no shadows, no perspective`. The props do not need one: Forge sbox paints theirs.
- To measure a shape, ask for flat views instead, one per picture: the request is in the main guide, under "No photo?".

Save it in `forge/ref/` as `NAME.photo.png`: it is shown beside the model, not measured. Only `front`, `back`, `left`, `right` and `top` are measured.

## Before using it

1. Take the file the generator lets you download, not the preview on the page, which is often half the size. Check its size in pixels.
2. Open it: the whole object, no stray text, a shape that could exist. A handle that joins nothing or a hinge on the wrong side would be copied into the model.
3. A transparent background: look for a real alpha channel, some generators paint a grey checkerboard instead. Lay the picture on a bright colour to see halos and holes. An empty background may keep a trace of alpha: to crop, count only what is above 32 out of 255. The generator's own words about its background prove nothing: check the file.
4. A texture: lay it 2 × 2 and look for the seams.
5. Wrong? Correct the request and ask again, twice at most, then show the person what you have.

<!-- help plants -->
# Trees, firs, bushes

```python
"""Young birch, moved by the wind."""
SIZE = (3.1, 3.1, 6.5)
TRIS = 9000
SURFACE = "wood"


def make(f):
    f.plant(6.5, 3.1, "tree", colour="4f6b2c", tip="93a24a", bark="85796a", moss=.25, seed=4)
```

- One call makes the whole plant: trunk, branches, leaves, collision of the trunk. `f.plant(height, width, kind)`: `tree`, `fir` or `bush`; `leaf="broad"`, `"long"` (willow) or `"needle"`; `colour` the darkest leaves, `tip` the palest.
- Another `seed` is another plant of the same kind. For a wood, make three or four variants, which differ by `seed` and height, and strew them with the scatter of a scene.
- The wind is the engine's own setting, `r_world_wind_strength`, 40 by default: nothing to add in the scene. `wind=2` makes a plant move twice as much. Tuned for 40 to 150.
- One plant per model, without bones: it moves by the shader `foliage.shader` of s&box, with the wind of the scene. A mushroom or a stone beside it is another model.
- `size` and `count` set the sprigs: longer ones cost less and look coarser. A tree is about 5000 triangles, a fir 10 000, and two lighter versions replace it from afar.
- One walks through the leaves: only the foot of the trunk is solid.
- Examples: `recipes/leafy_tree.py`, `fir.py`, `bush.py`.

<!-- help render -->
# Pictures and films to show a model

For a site, a store page, an icon, a trailer. The pictures of `look` and `make` are for checking; these are for showing. They are drawn from the finished files, so the model needs no recipe: `make` it first, or name any model of the project.

```
python ../forge render chest                              1920x1080, light studio: .forge/renders/chest-studio.png
python ../forge render chest --set dark --quality draft   small and fast, to choose the view and the set
python ../forge render chest --film turn                  a full turn in 6 s that loops, .mp4
python ../forge render chest --film open,close            its movements, one after the other
python ../forge render lantern chest jerrycan:rusty       side by side, from left to right
python ../forge render chest --set clear --size 512x512   no background: an icon, .png (a film: .webm)
python ../forge render path/to/model.vmdl                 also .glb, .gltf, .fbx, .obj, which can only turn
```

| Option | Says |
|---|---|
| `--set` | `studio` (light grey), `dark` (black, lit from behind), `day`, `dusk` (outside, on bare ground), `clear` (transparent) |
| `--film` | `turn`, or movements of the model by name; a wrong name prints the list |
| `--quality` | `draft` (half the size, rough), `good`, `best` (four times slower: a printed or very large picture) |
| `--view` | `hero` (three quarters), `front`, `back`, `left`, `right`, `top`, or two angles in degrees, round and up: `--view=-38,14` |
| `--pose` | turns the model first, degrees about x, y and z: `--pose=0,90,0` stands up a weapon that lies flat |
| `--size`, `--zoom` | `1920x1080`, up to 8192; `--zoom 1.3` comes nearer and may cut the model |
| `--fps`, `--seconds` | 30 by default; the length of a turn, or about how long a movement that loops goes on |
| `--skin` | another set of materials of the `.vmdl` |
| `--out`, `--cpu` | another folder; not the graphics card |

- **Always start with `--quality draft`** and open the picture. Films last: a film is as many pictures as it has frames, 180 for a turn.
- **Time**: it uses the graphics card when Blender finds one, and says which. At 1920x1080, `good`: 5 s a picture and 2 s a frame on an RTX 4080 SUPER. On a processor alone a picture takes minutes and a film hours: warn the person first. A film that was stopped goes on from its last frame when the same command is given again.
- Light, shadows and camera follow the size of the model: a cup and a truck are lit alike. Films have motion blur.
- The lamp of a model with `f.light` lights the picture too.
- A material whose shader is not one of s&box is drawn from its colour, relief, roughness and metal pictures; its own effects are not. A picture that is missing is a warning.
- Far versions, and the wind in plants, are not drawn.

<!-- help scan -->
# A finished model, Tripo, and SkinTokens

`f.scan` turns a finished model with its textures (glb, gltf, fbx, obj) into a prop: fewer triangles, right size, its colours, shine and fine relief painted again on the light shape, then the same collision, distance versions and checks as any recipe. The file goes in `forge/ref/`.

```python
"""Stone lion."""
SIZE = (1.10, .52, 1.30)    # what `look` measures, once you agree with it
TRIS = 5000


def make(f):
    f.part(f.scan("stone_lion.glb", 1.30, tris=4500, turn=90), "scan", name="lion", on="ground")
    f.hull(f.box(1.05, .50, .30), f.box(.60, .45, 1.25, at=(.1, 0, 0)))
```

The second argument is its longest side in metres (or three sizes, which stretch it). `calm=.007` is for sculpted hair, scales or bark (see step 7). `turn` brings its front to +x, `at` places it: do it there, because a scan moved afterwards loses its textures, and `make` says so. `wear`, `dirt` and `rust` do nothing on a scan; `f.mark` works, and other parts can stand beside it.

**Tripo is optional.** It is a paid service that makes such models from a picture or a sentence. Forge sbox works fully without it, and never calls it by itself: you do, through its connector.

1. Run `tripo`. "Not asked yet": the first time a shape would need it, ask the person once whether they have a subscription and want to use it, then save `tripo yes` or `tripo no`. "No": do not mention it again; build with shapes, or say it cannot be done.
2. "Yes": use it for what Forge sbox cannot build, or when the person asks. Crates, cans and furniture stay recipes: lighter, sharper, with exact sizes, and free.
3. You need the tools of Tripo's connector (`tripo_image_to_model`, `tripo_text_to_model`, `tripo_export_model`...). Missing? The person adds a custom connector with the address `https://msapi.tripo3d.ai/mcp` and signs in themselves; it uses their Studio credits, without a key. In Claude Code: `claude mcp add --transport http tripo https://msapi.tripo3d.ai/mcp`. Never ask for a password or a key. If they cannot now, go on without it and leave the saved answer as it is.
4. Say the cost in credits before each model and wait for a yes, unless they already gave one. Read on the Studio's usage page in December 2026, with 4K textures and PBR: 40 for H3.1, 55 for H3.5, the same from one picture or several; 2K textures save 10. The tools never show the price nor the balance: Studio, click the number of credits. Every try is paid at full price: never start again because an answer is late, look the task up first with its `idempotency_key`.
5. **The pictures decide the result.** Look at them before paying: a wrong view is a paid second try (`help pictures`).
   - Several views rather than one: from the front alone it invents the back (a second tail, a face behind the head). `tripo_multiview_to_model` takes `front` and at least one of `left`, `back`, `right`; no top view. One view per file, cut from the sheet, all at the same scale.
   - Each view in the slot of the side it shows: `left` is the left side of the subject. Leave a slot empty rather than send a mirrored view, which moves a strap or a pocket to the wrong side.
   - Plain light background, flat light, no shadow, no perspective, nothing cut off. Shadows end up painted in the texture; if the picture has some, add `delight`.
   - A character: arms away from the body, legs apart, hands empty and open, hair off the arms. What touches melts together and cannot be cut out again; what is held is a model of its own.
   - Thin wires, text and logos come out wrong: add them in the recipe (`f.tube`, `f.mark`).
6. Sending: `tripo_create_image_upload_grant` (type and exact size in bytes), then an HTTP PUT of the file with the headers it returns, then its `object_key` as the view. One picture: `tripo_image_to_model`.
7. Settings: `family` hd, `texture` and `pbr` true, `texture_quality` detailed (4K), one object, without a base or a ground. `model_version`: the one `tripo` prints, H3.5 unless the person chose otherwise with `tripo h3.1`; for a single object, what they ask for wins. H3.5 is the finest: hair, folds and scales are sculpted, not only painted. Reduced as it is, that hair becomes splinters and a blurred texture: give `calm=.005` to `.009` (metres) to `f.scan`, and it goes into the relief instead. H3.1 is smoother and 15 credits cheaper.
8. `tripo_get_model_task` until `success` (two or three minutes), `tripo_export_model` in glb, and `tripo_get_model_export` with the `export_id` for the link. Save the file at once in `forge/ref/NAME.glb`: the link expires. Tripo refuses downloads from cloud servers: there, the person opens the link in their own browser. Never write the link in a file.
9. Leave the reduction of triangles and the skeleton to Forge sbox: free, and Tripo's own cost credits (35 or 40, and 20). Blender 5.2 opens Tripo's compressed glb as it is; the `bpy` package of a cloud session does not (`Meshopt decoder library not found`): read it and write it again without `EXT_meshopt_compression`, with gltf-transform.
10. Then write the recipe above, and `look`. From front, left and back pictures, the front was already at +x (`turn=0`). Look closely at what is thin: ears and tufts of hair become jagged.

**Cutting a model into parts** (`tripo_segment_model`) gives one mesh per part, `tripo_part_0`... Tried on a chest: handles, latch and corner plates come off cleanly, but the lid was cut below its real seam and the iron straps ran through lid and body in one piece. Good for taking off a fitting, not for a lid that opens: build that in a recipe. Textures also drop to 1024 pixels per part or less. Tripo lists it at 40 credits; on a Max plan nothing was taken.

**A scan that moves.** A finished model of a four-legged animal can go on the bones of `f.quadruped`, with its walk, run, attack and death:

```python
b = f.quadruped(hips=..., chest=..., neck=..., head=..., nose=..., tail=..., hind=(left, right), front=...)
f.part(f.scan("boar.glb", 1.54, tris=19500), "scan", bone=[*b.bones, "tail"], soft=b.soft)
b.idle(); b.walk(.40); b.run(.55); b.attack(); b.death(); b.play()
```

Measure the joints on the scan itself (or let SkinTokens propose them, below), from the side and from the front: they must be inside the legs. `hind` and `front` take one leg, (top, middle, ankle, sole), mirrored for the other side, or both, (left, right), when the model stands with one foot ahead. It must stand on four separate legs, its tail away from the body. In the game `b_dead` is for one shot standing, `b_dead_run` for one shot at a run: stop moving it then, the clip carries it forward, and leave `move_groundspeed` as it is for .3 s. Look at the clips from the side: a joint in the wrong place shows at the knees. The mouth and the ears stay still. Its collision: a few `f.hull(..., bone=...)`, as in `recipes/boar.py`.

**Finding the joints: SkinTokens is optional.** It is a free program (MIT) that looks at a finished model and says where its joints are. It runs on the person's own computer, sends nothing, and only saves the measuring: the skeleton, the weights and the movements stay those of Forge sbox.

1. Run `skintokens`. "Not asked yet": the first time a finished model has to move, ask the person once, saying what it takes: an NVIDIA card (tried with 16 GB of memory, it uses about 5), 25 GB free to install, 10 GB kept, all in one folder that can be deleted. Then `skintokens install FOLDER` (outside the project; it needs `git` and `uv`, downloads several gigabytes, and goes on where it stopped if started again), or `skintokens no`: do not mention it again, and measure by hand.
2. `bones boar.glb 1.54 90`: the file in `forge/ref/`, its longest side and its turn, as in `f.scan`. It draws at random: four skeletons are made, and the best is kept. Five to ten minutes, with the card free: neither a game nor the s&box editor at the same time if it is short of memory.
3. It prints the lines of the recipe: `f.quadruped` for four legs and a head, else `f.creature` with its legs and arms (`help characters`). **Open the picture it names**: every joint must be inside its limb, the hips over the hind legs, the nose at the tip of the snout. It is a proposal: correct what is off.
4. `look`, and the clips from the side.

Tried on two boars (nearly every skeleton drawn is good), a giraffe (one in two: run it again if the picture is wrong), a six-legged machine and a robot. The head's joint may be a few centimetres too far back: compare it with the base of the ears. Good for animals; for a machine, the joints of a recipe built from parts are exact and better. It finds ears and jaws too, but Forge sbox does not move them. A model with a skeleton already, or that does not stand on separate legs, is not for it.

Before a model goes in a published game, the person checks that their Tripo plan allows commercial use. The same goes for the licence of any other downloaded model.

<!-- help scenes -->
# A place to walk in

`make` the props first, then `python ../forge scene NAME`: it writes a playable `.scene` from `forge/scenes/NAME.py`.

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

`s.build("cabin", plan, x, y)` puts up a building from its plan: `help building`.

Heights are above the ground, so nothing floats on a slope. Full example: `scenes/clearing.py`. Only `sunrise` has been looked at in s&box so far.

<!-- help settings -->
# Project settings

Optional `forge.json` beside the `.sbproj`: `folder` (where models go, `models/props` by default), `prefix` (start of the names), `material` (your own `.vmat` template), `metal` (`false` if your shader ignores metal), `recipes` (`forge` by default). See `examples/own_shader/`.
