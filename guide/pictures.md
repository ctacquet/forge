# Pictures: on a part, or from an image generator

## A picture that a part wears

The looks paint wood, metal and cloth by themselves. Use a picture (png or jpg, in `forge/ref/`) for what they cannot: a poster, a label, a tiled floor, a printed cloth, wire mesh, lace, leaves.

```python
f.part(f.plane(1.98, 1.69, at=(.015, 0, .95), repeat=(33, 28)), "steel", photo="chain_link.png", rust=.2)     # laid flat on a thin sheet
f.part(f.box(2, .1, 1), "concrete", photo="brick.jpg", tile=.6)                                               # repeated every 60 cm on each side
```

- Four photographed surfaces come with Forge: `photo="stone"`, `"wood"`, `"brushed"` (metal), `"leather"`. The colour of the part is then their mean; `tile` has a fitting value of its own. Others: `python ../forge fetch stone`.
- The look still decides how it shines, wears and rusts; only the colour comes from the picture. `wear=0, dirt=0` leaves it as it is; a colour given too tints it.
- **What is transparent in a png is a hole**, sharp, without half-tones: light and shadow pass through it. The model then has a second material, `NAME_cut`. When less than half of the picture is filled (wire, net), s&box blends it instead of cutting it: it stays see-through far away, but casts no shadow; add rails and posts as real parts, they do. The collision ignores holes: `f.hull` as usual.
- Without `tile`, the picture needs a shape that knows where it goes: `f.plane(w, h, at, facing, repeat=)`, `f.sheet(rows)` (a grid of points: a flag, a curtain, a leaf) or `f.mesh(points, faces, uvs)`. They have no thickness and are seen from both sides (`f.mesh`: with `both=True`), and cannot be cut or bevelled. `f.plane(..., step=.1).warp(fn)` bends one.
- A repeated picture must join at its edges.
- A word or a logo painted on a part is `f.mark`, not this. Check the licence of a downloaded picture.
- Full example: `recipes/wire_fence.py`.

## From a generator

For a reference when there is no photo, a logo, an icon, or a ground texture for a map. An animal has its own requests: `help animals`.

**Cost.** First what the person's subscription already includes, then a free tool. Ask before anything that spends credits: say the price of one picture and wait for a yes. An access that refuses or has reached its limit: stop and say so, do not try again in a loop.

### The request

In English, one object per picture, replacing what is between brackets:

> Photorealistic [object], [material and colour], [wear], game prop reference, three-quarter view, single object, whole object visible and centered, no text or logo, soft even studio lighting, no cast shadow, transparent background, square format.

- A series keeps exactly the same words: only the object, the material and the wear change.
- A game that is not photorealistic: replace the first word with its style, the same for all.
- A ground or wall texture: replace everything after the wear with `seamless tileable texture, flat orthographic top-down view, even lighting, no shadows, no perspective`. The props do not need one: Forge sbox paints theirs.
- To measure a shape, ask for flat views instead, one per picture: the request is in the main guide, under "No photo?".

Save it in `forge/ref/` as `NAME.photo.png`: it is shown beside the model, not measured. Only `front`, `back`, `left`, `right` and `top` are measured.

Several views must show the same object: a generator easily draws another handle on the second one, and no model can match both. Give it the first picture when you ask for the next, and compare them before use. In doubt, keep one good view: the others as `NAME.photo.png`.

### Before using it

1. Take the file the generator lets you download, not the preview on the page, which is often half the size. Check its size in pixels.
2. Open it: the whole object, no stray text, a shape that could exist. A handle that joins nothing or a hinge on the wrong side would be copied into the model.
3. A transparent background: look for a real alpha channel, some generators paint a grey checkerboard instead. Lay the picture on a bright colour to see halos and holes. An empty background may keep a trace of alpha: to crop, count only what is above 32 out of 255. The generator's own words about its background prove nothing: check the file.
4. A texture: lay it 2 × 2 and look for the seams.
5. Wrong? Correct the request and ask again, twice at most, then show the person what you have.
