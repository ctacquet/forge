# Trees, firs, bushes, and small plants

```python
"""Young beech, moved by the wind."""
SIZE = (3.1, 3.1, 6.5)
TRIS = 16000
SURFACE = "wood"
DENSITY = 500


def make(f):
    f.plant(6.5, 3.1, "tree", leaf="beech", bark="85796a", trunk=.085, moss=.25, seed=4)
```

- One call makes the whole plant: trunk, branches, leaves, collision of the trunk. `f.plant(height, width, kind)`: `tree`, `fir` or `bush`.
- The leaves are photographs that come with Forge: `leaf="oak"`, `"elm"`, `"beech"`, `"maple"`, `"willow"`, `"fir"`, `"pine"`, or a picture of yours in `forge/ref/`: a png, a few leaves side by side, stems at the bottom, the rest transparent. Leave out `colour` and `tip` to keep their own; say them for autumn or a stylised game.
- The bark is a photograph too, dyed so that `bark=` is its mean colour: `rind="oak"` (deep cracks, the default), `"beech"` (smooth, the default under beech leaves), `"pine"` (plates, the default of a fir) or `"birch"` (white with dark dashes, with a pale `bark` such as `"c6c2b6"`).
- Another `seed` is another plant of the same kind. For a wood, make two or three trees of different sizes, which differ by `seed` and height, then `s.wood` of a scene: `help scenes`.
- **Ferns, grass, nettles, flowers**: do not model them, bring one that was photographed. `python ../forge fetch fern` searches, `fetch fern_02` brings it into `forge/ref/`, free of any right, and `f.grown` makes it light, moved by the wind:

```python
"""Male fern, knee high."""
TRIS = 6000
SURFACE = "wood"


def make(f, piece="fern_02_b", height=.55):
    f.grown("fern_02/fern_02.gltf", height, piece=piece)        # piece: when the file holds several side by side
```

  `count=3, wide=.4` mixes several in a tuft; `tris` lightens them: 400 to 3000 for what is strewn by the hundred.
- The wind is the engine's own setting, `r_world_wind_strength`, 40 by default: nothing to add in the scene. `wind=2` makes a plant move twice as much. Tuned for 40 to 150.
- One plant per model, without bones: it moves by the shader `foliage.shader` of s&box, with the wind of the scene. A mushroom or a stone beside it is another model.
- `size` and `count` set the sprigs: longer ones cost less and look coarser. A young tree is about 9000 triangles, a fir 16 000, a grown oak 23 000, and two lighter versions replace it from afar.
- One walks through the leaves: only the foot of the trunk is solid.
- Examples: `recipes/leafy_tree.py` (young, oak, beech, autumn), `fir.py`, `bush.py`.
