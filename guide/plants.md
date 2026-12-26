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
