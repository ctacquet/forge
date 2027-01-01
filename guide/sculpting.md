# Sculpting: strokes on a solid, as on clay

For what no cut, lathe or outline gives: a carved face, a mask, a rock, a root, a gargoyle. For an animal: `help animals`; for a model made elsewhere: `help scan`.

```python
head = f.outline(f.rect2d(.40, .42, r=.13), .74, at=(0, 0, .48), plane="xy", name="head")
head.sculpt(
    ("dig", (.21, .085, .565), .085, .055),                                          # an eye socket: where, radius, depth
    ("draw", [(.20, .02, .635), (.20, .09, .665), (.16, .17, .64)], [.05, .06, .05], .045),      # a brow: along points, a radius at each
    ("pull", [(.20, 0, .60), (.21, 0, .47)], [.045, .07], (.075, 0, -.01)),          # a nose: drawn out by that much
    ("crease", [(.22, 0, .345), (.16, .125, .340)], .03, .024),                      # the mouth
    mirror="y", tris=7000)
```

| Brush | Does | Last value |
|---|---|---|
| `draw` `clay` | adds: round, or flat on top | metres; a quarter of the radius without it |
| `dig` | takes away, round | metres |
| `crease` `ridge` | a sharp fold in, or out: mouth, wrinkle, lip, vein | metres |
| `inflate` | swells each point its own way: a cheek, a lump | metres |
| `pull` | draws the matter out: horn, ear, nose, root, thorn | `(dx, dy, dz)`, metres |
| `pinch` | tightens towards the path: a sharper edge | 0 to 1 |
| `flatten` `fill` `smooth` | levels; raises only the hollows; softens | 0 to 1 |

- **Order**: the right outline first, with the usual shapes and `smooth_add`; then large strokes, then smaller and smaller ones. A stroke works on what those before it left. Look after each handful: `look` shows it in under a minute.
- **Places**: on the surface or near it. Each point goes to the nearest place on it; farther than its radius is an error that says by how much. After a `pull`, the surface has moved: aim at where it is now.
- **Radius**: the half width of the mark. About a third of it is as deep as looks natural; `pull` may go three times as far, and then ends thinner: give a smaller radius at the end for a horn.
- `mirror="y"`: the same on the other side. Write one side, and the strokes of the middle with y = 0.
- `tris`: what is left at the end, 4000 by default. 5000 to 8000 for the main piece of a prop, 1500 for a rock. Eyes, teeth and stones set in it are best solids of their own.
- `noise(amount, scale)` after it: rough stone. `chips=` on its `part`: broken edges.
- A rock: `f.box(.8, .6, .5).bevel(.15, 2).grid(.1).noise(.05, .4)` first, then a few `flatten` and `dig` strokes as wide as half of it, all round, and `crease` for its cracks.

Full example: `recipes/stone_guardian.py`.
