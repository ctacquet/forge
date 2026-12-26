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
