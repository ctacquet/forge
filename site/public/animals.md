# Making an animal: pictures first

An animal sculpted from memory looks like nothing. Start from two model sheets drawn by an image model (Nano Banana 3): the shape is fitted to them, the skin is painted with them, and the bristles are cut-out strips.
Full example: `recipes/boar.py`, with its pictures in `recipes/ref/boar.*.jpg`. The same guide in French: `ANIMAUX.md`.

This suits anything sculpted: animal, monster, statue. An object made of parts (crate, pump) does not need it: a photo in `ref/` is enough.

## 1. Ask for the sheets

Two 16:9 pictures, in 4K if possible (2K is enough for a small animal), on a plain grey background, without shadows:

1. **the body**: side, front, back and top, the same animal at the same scale, and three close-ups of the coat;
2. **the head**: side, three-quarter, front and top, with the first sheet given as a reference so that it stays the same animal.

Any access to Nano Banana 3 will do (Gemini, an API, ElevenLabs...). A subscription that already includes it comes first: the Gemini app gives up to 2K, in 16:9, at no extra cost. For 4K, count 6 to 8 cents a picture on ElevenLabs in December 2026. **An AI that follows this guide asks the person before spending anything.**

The body (replace what is between brackets):

> A technical model sheet for a realistic 3D game animal: one [adult male European wild boar (Sus scrofa)], photorealistic, the same animal in four views on one plain neutral mid-grey background. From left to right, in one row, all at exactly the same scale and standing on the same ground line: 1) exact side view, facing left, orthographic, no perspective; 2) exact front view; 3) exact rear view; 4) exact top view seen from straight above, body horizontal, head to the left. The animal stands still in a neutral pose: four legs vertical and straight under the body, the near and far legs slightly offset so that all four can be seen, head carried naturally low and level, mouth closed, tail hanging. True anatomy: [massive high shoulders, short thick neck, long straight snout ending in a flat disc, slim lower legs, two toes and two dew claws]. Coat: [coarse dark grey-brown bristles with paler tips, a crest along the spine, almost black legs]. Under the row, three square close-ups of the coat: [shoulder bristles, flank bristles, lower leg with the hoof]. Flat, soft, even studio lighting from all sides, no cast shadows, no dark underside, natural colours, sharp focus everywhere, every hair clump readable. No text, no lines, no labels, no other object.

The head, with the body sheet as a reference:

> The attached reference is the model sheet of a [wild boar]: it gives the exact animal. Create a second technical sheet of the same animal, only its head and neck, large, on the same plain neutral mid-grey background. Four views in one row, all at exactly the same scale and height, evenly spaced, without touching: 1) exact side view facing left, orthographic; 2) three-quarter view facing left; 3) exact front view, perfectly symmetrical; 4) exact top view seen from straight above, snout pointing down. Keep the same head as in the reference. Neck cut cleanly behind the ears. Flat, soft, even studio lighting from all sides, no cast shadows, sharp focus everywhere. No text, no lines, no labels.

For an animal with a long mane or very long hair, also ask for a shorn version: it shows the anatomy, and the hairy one is used for the locks.

**Look at the sheets before modelling.** Ask again, three tries at most, if a view has perspective, a leg is hidden, two views differ in size, the ground shadow is strong or an ear is cut off. Correct in the same conversation: "same sheet, same animal, but ...".

## 2. Measure

Cut each view out into `ref/<recipe>.<view>.jpg` and choose the scale: one real measurement (the length of the animal) gives the pixels per metre.
Then note, in pixels, the ground, snout, eyes, ears, withers, back, rump and belly, and the front and rear of each leg at four heights. The front view gives the widths. Hair stands 1 to 3 cm out from the skin: sculpt the skin.
The head is larger on its own sheet: its scale is the ratio between two distances seen on both (eye and tip of the snout).

## 3. Sculpt

```python
b = f.quadruped(hips=..., chest=..., neck=..., head=..., nose=..., tail=..., hind=..., front=...)      # the joints
L = f.limb
skin = f.flesh(
    L((-.71, 0, .60, .10, .12, .12), ..., (.66, 0, .50, .05, .07, .06, 2.6), end=.03),                 # rump to snout
    L((.10, .09, .62, .10, .12, .13), ..., (.07, .108, .06, .035, .042, .038), toward=(1, 0, 0)),      # left front leg
    L((.48, .10, .70, .016, .016, .016), (.45, .11, .70, .016, .016, .016), round=.02, cut=True),      # eye socket, hollowed
    round=.06, voxel=.010, tris=9500, name="skin")
```

- **`limb`**: sections `(x, y, z, half width, front, back, squareness)`. "Front" is towards `toward`: up for a trunk, forward for a leg. Sections are joined smoothly. `end=` flattens the ends; otherwise they are round and stick out.
- Work on the left side or the middle only: the right is the mirror image.
- Muscles and bones are small `limb`s set in the mass; nostrils, mouth and sockets are hollowed with `cut=True`.
- Eyes, tusks, hooves, the disc of the nose and the ears are separate, finer parts.

Start with the outline: run `look`, put the side and front views beside the sheet, correct the largest error, repeat. Move on to the skin only when the bare grey shape is recognisable.

## 4. Paint with the sheets

```python
side = f.view("boar.left.jpg", "left", at=(900, 1170), place=(0, 0, 0), scale=1150, where=lambda x, y, z: ...)
f.part(skin, "picture", views=[side, head, face, back, top], wear=0, dirt=0, smooth=80, bone=b.bones, soft=b.soft)
```

`at` is the pixel where the point `place` of the model falls, `scale` the pixels per metre. Each view paints what faces it, and `where` says where to trust it: the head sheet for the head, the back for the rump, the top for the spine.
The grey background is replaced by the nearest colour. `clear=[(x0, y0, x1, y1)]` wipes what is not skin: a tusk, the iris. The lights and darks of the picture also give the relief.

A picture already holds its own light: lit a second time in the game, it turns pale. `shade=.8` darkens it and `rich=1.2` brings its colours back; these are the defaults.

The eye is not painted: it would be a dozen blurred pixels. Eyeball, iris, pupil and lids are shapes set in the socket.

## 5. Hair

```python
f.hair("skin", 640, long=.08, lie=(-1, 0, -.4), wide=.042, lift=.14, where=lambda x, y, z: ...)
```

Narrow cut-out strips laid on the skin, which take the colour of the place they grow from. `lie` is the way the hair runs, `lift` how far it stands off, `where` how dense it is. Length, width and direction can be functions of the place.

- The painted skin does most of the work: strips break the outline and give depth. Few on the face, none round the eyes.
- One set per job: flanks, crest, throat and belly, legs, tail, ear rims.
- Count 8 triangles per strip with `steps=2`: 1,500 strips make 12,000 triangles.
- From afar, Forge removes whole locks and widens those that stay. The automatic simplification of s&box would cut them to crumbs, so it is switched off for these models.
- No layered fur (`fur.shader`) for a bristly animal: close up, it looks like beads.

## 6. Movement

`b.idle()`, `b.walk(stride, seconds)`, `b.run(...)`, `b.attack(...)`, `b.death(...)`, then `b.play()` writes the AnimGraph 2 graph. In the game:

```csharp
Renderer.Animation.Parameters.Set( "move_groundspeed", speed );        // units per second: walk and run follow by themselves
Renderer.Animation.Parameters.Trigger( "b_attack" );                   // once; Set( ..., true ) would repeat without end
Renderer.Animation.Parameters.Set( "b_dead", true );               // shot where it stands; at a run: "b_dead_run" instead
```

Death is not drawn, it is worked out (`fall.py`): the weight of each bone, the stops of the joints, the muscles that let go one after the other, and the ground. Write `b.death()` after the skin (`f.part`), because the animal falls on it, and after `b.run(...)`, from which `death_run` starts. The body goes forward in the clip itself: when it dies, the game stops moving the animal. Keep `move_groundspeed` as it is for .3 s more: set to 0 at once, the animal straightens up for a moment before it falls. The ground is taken as flat.

## 7. Look before showing

- The model beside the sheet, from the side and the front, at the same size: someone who does not know the project must name the animal within a second.
- The face close up: the eye sits in its socket, the tusks come out of the lips, no grey patch from the background.
- The roots of the strips: no straight edge, which would look like feathers.
- One whole turn of the walk and the run: feet do not slide, the belly does not fold.
- Then in s&box, in a scene with a sky.

Record any correction at once with `rule "..."`.
