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

**Without Tripo nor payment**: `python ../forge fetch "wooden table"` searches photographed models free of any right (CC0) on Poly Haven, `fetch wooden_table_02` brings one into `forge/ref/`; then `f.scan("wooden_table_02/wooden_table_02.gltf", 1.14)`. Look there first for furniture, tools, rocks, stumps and plants. Their front looks to -y: `turn=90` brings it to +x. `piece=` takes one object out of a file that holds several.

The second argument is its longest side in metres (or three sizes, which stretch it). `calm=.007` is for sculpted hair, scales or bark (see step 7). `turn` brings its front to +x, `at` places it: do it there, because a scan moved afterwards loses its textures, and `make` says so. `wear`, `dirt` and `rust` do nothing on a scan; `f.mark` works, and other parts can stand beside it. The holes its pictures cut (leaves, wire, lace) and what shines in it (lamps, screens) are kept: `glow=2` makes it brighter, `glow=0` puts it out.

**What lies on the ground** (a ring of stones, a stump, a heap) is often scanned with a hollow under it: its edge hangs in the air, and it looks like a plate that floats. Look at it from low down, then bury it, `at=(0, 0, -.12)`, until its edge goes into the ground.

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
8. `tripo_get_model_task` until `success` (two or three minutes), `tripo_export_model` in glb, and `tripo_get_model_export` with the `export_id` for the link. Save the file at once in `forge/ref/NAME.glb`: the link expires. Tripo often refuses an ordinary download from a cloud server, but accepts HTTP/2: put `url = "THE LINK"` in a temporary file outside the project, run `curl --disable --http2 --fail -sS -o forge/ref/NAME.glb --config THAT_FILE`, then delete that file, for the link is private. Still refused: ask `tripo_get_model_export` for a fresh link and try once more, then have the person open it in their own browser.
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
