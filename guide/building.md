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
