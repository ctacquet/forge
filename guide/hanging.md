# Cloth that falls, ropes and chains that hang

## A real cloth

```python
tarp = f.drape(1.9, 2.1, (0, .28, .84), on=crates, stiff=.7, thick=.004, tris=5000, name="tarp")       # its two sides, its middle before it falls
f.part(tarp, "cloth", "8a7c5e", smooth=60, name="tarp", on="crate")
curtain = f.drape(1.2, 2.0, (0, 0, 1.2), facing="front", pin="top", gather=.6, floor=None)
```

- It falls from flat (`facing="top"`) or from upright (`front back left right`), and the model keeps how it ends: it does not move in the game. Start it clear of everything, 3 cm above is enough.
- `on`: what it falls on, hollows included. It lies on them and on the ground (`floor`, 0; `None`: no ground).
- `pin`: what holds it: `"top"`, `"corners"`, or places. `gather=.6`: a curtain drawn to 60 % of its width, in pleats.
- `stiff`: 0 silk, .3 cotton, 1 canvas. `wind=(3, 0, 0)` for a flag: with `seconds=`, the moment that is kept.
- `step`: finer folds when smaller, and slower: 5 to 20 s as it is. The result is kept in `.forge/falls`, so `make` shows the folds of `look`. Another computer may fold it a little differently: `SIZE = None`.
- Give the things below it a small bevel (4 to 6 mm). Narrow points, spikes and thin bars may come through: put a simple solid in `on=` in their place.
- `tris`: 3000 by default; it has two sides. Under 1500 the folds become angular.
- `f.tarp` (held by four corners) and `f.cover` (over one box) are drawn, not worked out: instant, lighter, and enough from afar. In the game, a cloth that moves is the work of s&box.

## A rope, a cable, a chain

```python
path = f.hang((.25, 0, 1.236), (.69, 0, 1.236), .18)        # 18 % longer than the straight line
f.part(f.tube(path, .006, 8), "rubber", name="cable", on="arm")
f.part(f.chain(path, link=.04, wire=.0035), "gunmetal", rust=.5, name="chain", on="arm")
f.part(f.chain([(x, 0, 1.24), (x, 0, 1.01)], .05, .0045), "steel", name="chain", on="arm")        # straight down
```

- `hang` gives a path: for `tube`, `rope`, `sweep` or `chain`. `slack` .01 tight, .05 a power line, .2 a garland.
- `chain` makes about 120 triangles a link: 60 links are 7000. Seen from afar, a `tube` will do.
- Its first and last links go a little into what holds them.

Full examples: `recipes/covered_crates.py`, `recipes/hanging_sign.py`.
