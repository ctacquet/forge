# Things that fall, pile up and collapse

`f.drop` lets solids fall with their real weight: they hit, bounce, stack and roll until nothing moves. Use it for what no one can place by hand: fruit in a bowl, rubble, a heap of crates, spilled cans.

```python
apples = [f.lathe(APPLE, 18, name="apple").move(x, y, .12 + .08 * i) for i, (x, y) in enumerate(places)]    # above the bowl, apart from each other
f.drop(apples, on=bowl, friction=.8, bounce=.05, density=800)        # each now lies where it ended
for a in apples:
    f.part(a, "plastic", "a3241e", name="apple")
```

- `on`: what stands still and holds them (a bowl, a shelf, a table), with its hollows. `floor` is the height of the ground, 0; `floor=None`: no ground.
- What falls counts as if wrapped tight: a hollow cup is closed, and a ring too. Up to 200 solids. They must not touch at the start: leave a millimetre, or they burst apart.
- One that differs: `ball.throw(speed=(4, 0, 1), spin=(0, 90, 0), mass=130)`, in metres and degrees per second, in kg. `apple.throw(carries=stem)`: the stem goes with its apple and hits nothing.
- A fall is worked out once and kept in `.forge/falls`: `make` shows what `look` showed. Another computer, or that folder deleted, may give a slightly different one, so give what has fallen a `SIZE` only when a bowl or a box holds it; else `SIZE = None`. To get another fall, move something a little.
- `seconds=` (12) is about how long it may last: rolling dies out towards its end, and fewer makes a shorter fall. `something still moves`: more `friction` or less speed.
- A bowl or a basket is slower to work out (10 to 30 s) than a bare floor. Round the edges of what falls after the drop, not before: a hundred plain boxes take a few seconds.

## Played in the game

With `clip=`, nothing has fallen yet: the model stands whole, and the game plays the fall.

```python
for brick, bone in f.drop(wall, ball, density=1900, clip="fall", seconds=4):      # [(solid, bone), ...], in the order given
    f.hull(brick.copy(), bone=bone)                      # its collision goes with it
    f.part(brick.bevel(.004, 1), "concrete", "8a4a36", name="brick", bone=bone)
```

- In the game: `Renderer.Animation.Parameters.Set( "b_fall", true );`, and `false` puts everything back at once. `clip="burst"` gives `b_burst`; `parameter=` another name.
- It is a recorded film, always the same: it does not react to the player. For pieces that the player pushes about, make each one a model of its own with a Rigidbody in the scene.
- Several collapses, or other clips beside this one: `help moving`. Each solid is a bone: keep to a hundred or so for a model seen many times.
- `SIZE` is that of the model standing whole. Look at `.forge/NAME_clips.png`.

Full examples: `recipes/apple_bowl.py` (still) and `recipes/brick_wall.py` (played; its variant `rubble` is already down).
